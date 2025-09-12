#!/usr/bin/env python3
"""
Local Worker - Wykonuje zadania lokalnie i wysyła wyniki do Neon
Worker lokalny - każdy komputer może dołączyć do puli
"""
import os
import asyncio
import json
import hashlib
import platform
import subprocess
from datetime import datetime
from typing import Dict, Any, Optional, List
import psycopg2
from psycopg2.extras import RealDictCursor
import aiohttp
import numpy as np
from pathlib import Path

# Tesseract check
def check_tesseract():
    """Sprawdź wersję Tesseract"""
    try:
        result = subprocess.run(['tesseract', '--version'], 
                              capture_output=True, text=True)
        version = result.stdout.split('\n')[0]
        print(f"✅ Tesseract: {version}")
        return True
    except:
        print("❌ Tesseract not found! Install:")
        if platform.system() == "Windows":
            print("  Download: https://github.com/UB-Mannheim/tesseract/wiki")
        else:
            print("  sudo apt install tesseract-ocr tesseract-ocr-pol")
        return False

class LocalWorker:
    """Worker executing tasks locally"""
    
    def __init__(self, worker_name: str = None):
        # Worker identity
        self.worker_id = worker_name or f"{platform.node()}_{os.getpid()}"
        self.platform = platform.system()
        self.capabilities = self._detect_capabilities()
        
        # Neon connection
        self.db_url = os.getenv('DATABASE_URL', 
            'postgresql://neondb_owner:npg_Uy9Kwf7juJsi@ep-super-band-ada7zgr3-pooler.c-2.us-east-1.aws.neon.tech/neondb?sslmode=require')
        
        # Local paths
        self.workspace = Path("./workspace")
        self.workspace.mkdir(exist_ok=True)
        
        # Stats
        self.tasks_completed = 0
        self.running = True
        
        print(f"""
        🤖 Local Worker Started
        ID: {self.worker_id}
        Platform: {self.platform}
        Capabilities: {', '.join(self.capabilities)}
        """)
    
    def _detect_capabilities(self) -> List[str]:
        """Detect what this worker can do"""
        caps = []
        
        # OCR
        if check_tesseract():
            caps.append("ocr_tesseract")
        
        try:
            import easyocr
            caps.append("ocr_easyocr")
        except:
            pass
        
        try:
            import paddleocr
            caps.append("ocr_paddle")
        except:
            pass
        
        # LLM
        if subprocess.run(['which', 'ollama'], capture_output=True).returncode == 0:
            caps.append("llm_ollama")
        
        # GPU
        try:
            import torch
            if torch.cuda.is_available():
                caps.append("gpu")
        except:
            pass
        
        # Always available
        caps.extend(["text_processing", "file_operations", "web_scraping"])
        
        return caps
    
    async def register(self):
        """Register worker with Neon"""
        conn = psycopg2.connect(self.db_url)
        cur = conn.cursor()
        
        cur.execute("""
            INSERT INTO workers (
                worker_id, platform, capabilities, status, last_heartbeat
            ) VALUES (%s, %s, %s, 'online', NOW())
            ON CONFLICT (worker_id) DO UPDATE SET
                status = 'online',
                last_heartbeat = NOW(),
                capabilities = EXCLUDED.capabilities
        """, (self.worker_id, self.platform, json.dumps(self.capabilities)))
        
        conn.commit()
        cur.close()
        conn.close()
        
        print(f"✅ Registered with Neon")
    
    async def heartbeat(self):
        """Send heartbeat to Neon"""
        while self.running:
            try:
                conn = psycopg2.connect(self.db_url)
                cur = conn.cursor()
                
                cur.execute("""
                    UPDATE workers 
                    SET last_heartbeat = NOW(), 
                        tasks_completed = %s
                    WHERE worker_id = %s
                """, (self.tasks_completed, self.worker_id))
                
                conn.commit()
                cur.close()
                conn.close()
            except:
                pass
            
            await asyncio.sleep(30)
    
    async def fetch_task(self) -> Optional[Dict[str, Any]]:
        """Get next task from queue"""
        try:
            conn = psycopg2.connect(self.db_url)
            cur = conn.cursor(cursor_factory=RealDictCursor)
            
            # Get task matching capabilities
            caps_filter = " OR ".join([f"task_type = '{cap}'" for cap in self.capabilities])
            
            cur.execute(f"""
                UPDATE task_queue 
                SET status = 'processing',
                    worker_id = %s,
                    started_at = NOW()
                WHERE task_id = (
                    SELECT task_id FROM task_queue
                    WHERE status = 'pending'
                    AND ({caps_filter})
                    ORDER BY priority DESC, created_at ASC
                    LIMIT 1
                    FOR UPDATE SKIP LOCKED
                )
                RETURNING *
            """, (self.worker_id,))
            
            task = cur.fetchone()
            conn.commit()
            cur.close()
            conn.close()
            
            return dict(task) if task else None
            
        except Exception as e:
            print(f"Error fetching task: {e}")
            return None
    
    async def process_task(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """Process task based on type"""
        task_type = task['task_type']
        input_data = task['input_data']
        
        print(f"📋 Processing: {task_type} - {task['task_id']}")
        
        try:
            if task_type == 'ocr_tesseract':
                return await self.ocr_tesseract(input_data)
            elif task_type == 'ocr_easyocr':
                return await self.ocr_easyocr(input_data)
            elif task_type == 'llm_ollama':
                return await self.llm_ollama(input_data)
            elif task_type == 'text_processing':
                return await self.text_analysis(input_data)
            elif task_type == 'web_scraping':
                return await self.web_scrape(input_data)
            else:
                return {"error": f"Unknown task type: {task_type}"}
                
        except Exception as e:
            return {"error": str(e)}
    
    async def ocr_tesseract(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """OCR with Tesseract"""
        image_url = data.get('image_url')
        language = data.get('language', 'pol+eng')
        
        # Download image
        async with aiohttp.ClientSession() as session:
            async with session.get(image_url) as resp:
                image_data = await resp.read()
        
        # Save temp
        temp_path = self.workspace / f"temp_{datetime.now().timestamp()}.jpg"
        temp_path.write_bytes(image_data)
        
        # Run Tesseract
        result = subprocess.run(
            ['tesseract', str(temp_path), 'stdout', '-l', language],
            capture_output=True, text=True
        )
        
        # Cleanup
        temp_path.unlink()
        
        return {
            "text": result.stdout,
            "engine": "tesseract",
            "language": language,
            "confidence": 0.85  # Estimate
        }
    
    async def ocr_easyocr(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """OCR with EasyOCR"""
        try:
            import easyocr
            
            image_url = data.get('image_url')
            languages = data.get('languages', ['pl', 'en'])
            
            # Download image
            async with aiohttp.ClientSession() as session:
                async with session.get(image_url) as resp:
                    image_data = await resp.read()
            
            temp_path = self.workspace / f"temp_{datetime.now().timestamp()}.jpg"
            temp_path.write_bytes(image_data)
            
            # Run EasyOCR
            reader = easyocr.Reader(languages)
            results = reader.readtext(str(temp_path))
            
            # Extract text
            text_lines = []
            total_confidence = 0
            
            for bbox, text, confidence in results:
                text_lines.append(text)
                total_confidence += confidence
            
            temp_path.unlink()
            
            return {
                "text": "\n".join(text_lines),
                "engine": "easyocr",
                "languages": languages,
                "confidence": total_confidence / len(results) if results else 0
            }
        except Exception as e:
            return {"error": str(e), "engine": "easyocr"}
    
    async def llm_ollama(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Run LLM with Ollama"""
        prompt = data.get('prompt')
        model = data.get('model', 'mistral')
        
        result = subprocess.run(
            ['ollama', 'run', model, prompt],
            capture_output=True, text=True, timeout=60
        )
        
        return {
            "response": result.stdout,
            "model": model,
            "tokens": len(result.stdout.split())
        }
    
    async def text_analysis(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze text locally"""
        text = data.get('text', '')
        analysis_type = data.get('analysis_type', 'basic')
        
        results = {
            "length": len(text),
            "words": len(text.split()),
            "lines": len(text.split('\n')),
            "language": self._detect_language(text)
        }
        
        if analysis_type == 'advanced':
            # Add more analysis
            results["sentences"] = text.count('.') + text.count('!') + text.count('?')
            results["avg_word_length"] = np.mean([len(w) for w in text.split()]) if text else 0
            
            # Simple sentiment (Polish/English)
            positive_words = ['dobry', 'świetny', 'super', 'good', 'great', 'excellent']
            negative_words = ['zły', 'słaby', 'kiepski', 'bad', 'poor', 'terrible']
            
            text_lower = text.lower()
            positive_count = sum(1 for word in positive_words if word in text_lower)
            negative_count = sum(1 for word in negative_words if word in text_lower)
            
            if positive_count > negative_count:
                results["sentiment"] = "positive"
            elif negative_count > positive_count:
                results["sentiment"] = "negative"
            else:
                results["sentiment"] = "neutral"
        
        return results
    
    def _detect_language(self, text: str) -> str:
        """Simple language detection"""
        polish_chars = set('ąćęłńóśźżĄĆĘŁŃÓŚŹŻ')
        if any(char in polish_chars for char in text):
            return "pl"
        return "en"
    
    async def web_scrape(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Scrape webpage"""
        url = data.get('url')
        
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as resp:
                html = await resp.text()
        
        # Simple extraction (without BeautifulSoup for minimal deps)
        import re
        
        # Extract text between tags
        text = re.sub('<[^<]+?>', '', html)
        text = re.sub(r'\s+', ' ', text).strip()
        
        return {
            "url": url,
            "text": text[:5000],  # First 5000 chars
            "length": len(html),
            "title": re.findall(r'<title>(.*?)</title>', html)[0] if '<title>' in html else ""
        }
    
    async def upload_result(self, task_id: str, result: Dict[str, Any]):
        """Upload result to Neon"""
        conn = psycopg2.connect(self.db_url)
        cur = conn.cursor()
        
        cur.execute("""
            UPDATE task_queue 
            SET status = 'completed',
                result = %s,
                completed_at = NOW(),
                processing_time = EXTRACT(EPOCH FROM (NOW() - started_at))
            WHERE task_id = %s
        """, (json.dumps(result), task_id))
        
        conn.commit()
        cur.close()
        conn.close()
        
        self.tasks_completed += 1
        print(f"✅ Task completed: {task_id}")
    
    async def main_loop(self):
        """Main worker loop"""
        await self.register()
        
        # Start heartbeat
        asyncio.create_task(self.heartbeat())
        
        print("🔄 Starting main loop...")
        
        while self.running:
            # Fetch task
            task = await self.fetch_task()
            
            if task:
                # Process
                result = await self.process_task(task)
                
                # Upload result
                await self.upload_result(task['task_id'], result)
            else:
                # No tasks, wait
                await asyncio.sleep(5)
        
        print(f"🏁 Worker stopped. Completed tasks: {self.tasks_completed}")
    
    def stop(self):
        """Stop worker"""
        self.running = False

async def main():
    """Run local worker"""
    
    # Create tables if needed
    conn = psycopg2.connect(os.getenv('DATABASE_URL'))
    cur = conn.cursor()
    
    cur.execute("""
        CREATE TABLE IF NOT EXISTS workers (
            worker_id VARCHAR(100) PRIMARY KEY,
            platform VARCHAR(50),
            capabilities JSONB,
            status VARCHAR(20),
            last_heartbeat TIMESTAMP,
            tasks_completed INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT NOW()
        );
        
        CREATE TABLE IF NOT EXISTS task_queue (
            task_id VARCHAR(50) PRIMARY KEY,
            task_type VARCHAR(50),
            input_data JSONB,
            result JSONB,
            status VARCHAR(20) DEFAULT 'pending',
            priority INTEGER DEFAULT 5,
            worker_id VARCHAR(100),
            created_at TIMESTAMP DEFAULT NOW(),
            started_at TIMESTAMP,
            completed_at TIMESTAMP,
            processing_time FLOAT
        );
        
        CREATE INDEX IF NOT EXISTS idx_task_status ON task_queue(status);
        CREATE INDEX IF NOT EXISTS idx_task_priority ON task_queue(priority DESC);
    """)
    
    conn.commit()
    cur.close()
    conn.close()
    
    # Start worker
    worker = LocalWorker()
    
    try:
        await worker.main_loop()
    except KeyboardInterrupt:
        print("\n⏹️ Stopping worker...")
        worker.stop()

if __name__ == "__main__":
    print("""
    🚀 Local Worker - Connect to Production
    
    This worker will:
    1. Connect to Neon database
    2. Fetch tasks matching capabilities
    3. Process locally
    4. Upload results
    
    Requirements:
    - Tesseract 5.x (for OCR)
    - Ollama (for LLM) - optional
    - Python packages: psycopg2-binary, aiohttp
    
    Start with: python local_worker.py
    """)
    
    asyncio.run(main())