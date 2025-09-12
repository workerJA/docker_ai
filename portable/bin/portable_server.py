#!/usr/bin/env python3
"""
PORTABLE AI SERVER - Działa offline na nowym komputerze
Wszystkie zależności są lokalne
"""

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse, HTMLResponse
import sqlite3
import json
import os
import re
from datetime import datetime
from typing import Dict, List, Any, Optional
import hashlib
import time

# Paths
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, 'data')
RESULTS_DIR = os.path.join(BASE_DIR, 'results')
LOGS_DIR = os.path.join(BASE_DIR, 'logs')

# Create directories
for dir_path in [DATA_DIR, RESULTS_DIR, LOGS_DIR]:
    os.makedirs(dir_path, exist_ok=True)

# Database path
DB_PATH = os.path.join(DATA_DIR, 'local_legal.db')

# FastAPI app
app = FastAPI(
    title="Portable Legal AI System",
    description="Offline AI processing for legal documents",
    version="1.0.0-portable"
)

class DocumentProcessor:
    """Process documents offline"""
    
    @staticmethod
    def improve_ocr(text: str) -> str:
        """Improve OCR quality"""
        if not text:
            return ""
        
        # Remove repetitive patterns
        text = re.sub(r'\[2/3\]\s*(?:\[2/3\]\s*)+', '', text)
        
        # Fix common OCR errors
        replacements = {
            r'\b0\b': 'o',
            r'\b1\b(?=[a-z])': 'i',
            r'PROTOK[ÓO][ŁL]': 'PROTOKÓŁ',
            r'[ŚS]WIADKA': 'ŚWIADKA',
        }
        
        for pattern, replacement in replacements.items():
            text = re.sub(pattern, replacement, text)
        
        return text.strip()
    
    @staticmethod
    def extract_entities(text: str) -> Dict[str, List[str]]:
        """Extract legal entities"""
        entities = {
            "dates": [],
            "case_numbers": [],
            "persons": [],
            "articles": []
        }
        
        # Dates
        date_patterns = [
            r'\d{1,2}[\s\.]\d{1,2}[\s\.]\d{4}',
            r'\d{4}-\d{2}-\d{2}'
        ]
        for pattern in date_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            entities["dates"].extend(matches)
        
        # Case numbers
        sygnatura_pattern = r'\b[IVX]+\s*[A-Z]{1,3}\s*\d+/\d{2,4}\b'
        entities["case_numbers"] = re.findall(sygnatura_pattern, text)
        
        # Legal articles
        article_pattern = r'art\.\s*\d+[a-z]?'
        entities["articles"] = re.findall(article_pattern, text, re.IGNORECASE)
        
        return entities

class DatabaseManager:
    """Manage local SQLite database"""
    
    @staticmethod
    def get_connection():
        return sqlite3.connect(DB_PATH)
    
    @staticmethod
    def init_database():
        """Initialize database schema"""
        conn = DatabaseManager.get_connection()
        cur = conn.cursor()
        
        cur.execute('''
            CREATE TABLE IF NOT EXISTS documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                bates_nr INTEGER,
                tom INTEGER,
                strona INTEGER,
                sygnatura TEXT,
                tresc TEXT,
                tresc_improved TEXT,
                ocr_quality TEXT,
                processed BOOLEAN DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        cur.execute('''
            CREATE TABLE IF NOT EXISTS processing_results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                document_id INTEGER,
                model_name TEXT,
                entities JSON,
                metrics JSON,
                processing_time REAL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (document_id) REFERENCES documents(id)
            )
        ''')
        
        cur.execute('''
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id TEXT UNIQUE,
                task_type TEXT,
                status TEXT DEFAULT 'pending',
                input_data JSON,
                result JSON,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                completed_at TIMESTAMP
            )
        ''')
        
        conn.commit()
        conn.close()

# Initialize database on startup
DatabaseManager.init_database()

@app.get("/")
async def root():
    """Main page with system status"""
    html_content = """
    <!DOCTYPE html>
    <html>
    <head>
        <title>Portable Legal AI</title>
        <style>
            body { 
                font-family: Arial, sans-serif; 
                max-width: 1200px; 
                margin: 0 auto; 
                padding: 20px;
                background: #f5f5f5;
            }
            .header {
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
                padding: 30px;
                border-radius: 10px;
                margin-bottom: 30px;
            }
            .stats {
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
                gap: 20px;
                margin-bottom: 30px;
            }
            .stat-card {
                background: white;
                padding: 20px;
                border-radius: 10px;
                box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            }
            .stat-number {
                font-size: 2em;
                font-weight: bold;
                color: #667eea;
            }
            .endpoints {
                background: white;
                padding: 20px;
                border-radius: 10px;
                box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            }
            .endpoint {
                padding: 10px;
                margin: 5px 0;
                background: #f8f9fa;
                border-left: 3px solid #667eea;
                font-family: monospace;
            }
            .offline-badge {
                background: #28a745;
                color: white;
                padding: 5px 10px;
                border-radius: 20px;
                display: inline-block;
                margin-top: 10px;
            }
        </style>
    </head>
    <body>
        <div class="header">
            <h1>🚀 Portable Legal AI System</h1>
            <p>Przetwarzanie dokumentów prawnych offline</p>
            <span class="offline-badge">✅ TRYB OFFLINE</span>
        </div>
        
        <div class="stats">
            <div class="stat-card">
                <div class="stat-number" id="doc-count">0</div>
                <div>Dokumentów w bazie</div>
            </div>
            <div class="stat-card">
                <div class="stat-number" id="processed-count">0</div>
                <div>Przetworzonych</div>
            </div>
            <div class="stat-card">
                <div class="stat-number" id="task-count">0</div>
                <div>Zadań w kolejce</div>
            </div>
            <div class="stat-card">
                <div class="stat-number">✅</div>
                <div>System Online</div>
            </div>
        </div>
        
        <div class="endpoints">
            <h2>📚 API Endpoints</h2>
            <div class="endpoint">GET /docs - Dokumentacja interaktywna</div>
            <div class="endpoint">GET /stats - Statystyki systemu</div>
            <div class="endpoint">POST /documents/add - Dodaj dokument</div>
            <div class="endpoint">POST /documents/process - Przetwarzaj dokument</div>
            <div class="endpoint">GET /documents/search - Szukaj dokumentów</div>
            <div class="endpoint">GET /results/latest - Ostatnie wyniki</div>
            <div class="endpoint">POST /tasks/create - Utwórz zadanie</div>
        </div>
        
        <script>
            // Update stats
            fetch('/stats')
                .then(r => r.json())
                .then(data => {
                    document.getElementById('doc-count').textContent = data.total_documents;
                    document.getElementById('processed-count').textContent = data.processed_documents;
                    document.getElementById('task-count').textContent = data.pending_tasks;
                });
        </script>
    </body>
    </html>
    """
    return HTMLResponse(content=html_content)

@app.get("/stats")
async def get_stats():
    """Get system statistics"""
    conn = DatabaseManager.get_connection()
    cur = conn.cursor()
    
    stats = {}
    
    # Total documents
    cur.execute("SELECT COUNT(*) FROM documents")
    stats["total_documents"] = cur.fetchone()[0]
    
    # Processed documents
    cur.execute("SELECT COUNT(*) FROM documents WHERE processed = 1")
    stats["processed_documents"] = cur.fetchone()[0]
    
    # Pending tasks
    cur.execute("SELECT COUNT(*) FROM tasks WHERE status = 'pending'")
    stats["pending_tasks"] = cur.fetchone()[0]
    
    # Processing results
    cur.execute("SELECT COUNT(*) FROM processing_results")
    stats["total_results"] = cur.fetchone()[0]
    
    conn.close()
    return stats

@app.post("/documents/add")
async def add_document(
    bates_nr: int,
    tom: int,
    strona: int,
    sygnatura: Optional[str] = None,
    tresc: str = ""
):
    """Add document to local database"""
    conn = DatabaseManager.get_connection()
    cur = conn.cursor()
    
    # Improve OCR
    improved_text = DocumentProcessor.improve_ocr(tresc)
    
    # Calculate quality
    quality = "high" if len(improved_text) > 500 else "low"
    
    cur.execute("""
        INSERT INTO documents (bates_nr, tom, strona, sygnatura, tresc, tresc_improved, ocr_quality)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (bates_nr, tom, strona, sygnatura, tresc, improved_text, quality))
    
    document_id = cur.lastrowid
    conn.commit()
    conn.close()
    
    return {
        "document_id": document_id,
        "status": "added",
        "improved_length": len(improved_text),
        "quality": quality
    }

@app.post("/documents/process/{document_id}")
async def process_document(document_id: int, background_tasks: BackgroundTasks):
    """Process document with AI models"""
    conn = DatabaseManager.get_connection()
    cur = conn.cursor()
    
    # Get document
    cur.execute("SELECT * FROM documents WHERE id = ?", (document_id,))
    doc = cur.fetchone()
    
    if not doc:
        conn.close()
        raise HTTPException(status_code=404, detail="Document not found")
    
    # Extract text
    text = doc[6] if doc[6] else doc[5]  # Use improved text if available
    
    # Process with AI
    start_time = time.time()
    entities = DocumentProcessor.extract_entities(text)
    processing_time = time.time() - start_time
    
    # Calculate metrics
    metrics = {
        "word_count": len(text.split()),
        "sentence_count": text.count('.'),
        "entity_count": sum(len(v) for v in entities.values())
    }
    
    # Save results
    cur.execute("""
        INSERT INTO processing_results (document_id, model_name, entities, metrics, processing_time)
        VALUES (?, ?, ?, ?, ?)
    """, (document_id, "entity_extractor", json.dumps(entities), json.dumps(metrics), processing_time))
    
    # Mark as processed
    cur.execute("UPDATE documents SET processed = 1 WHERE id = ?", (document_id,))
    
    conn.commit()
    conn.close()
    
    return {
        "document_id": document_id,
        "status": "processed",
        "entities": entities,
        "metrics": metrics,
        "processing_time": f"{processing_time:.3f}s"
    }

@app.get("/documents/search")
async def search_documents(query: str, limit: int = 10):
    """Search documents"""
    conn = DatabaseManager.get_connection()
    cur = conn.cursor()
    
    cur.execute("""
        SELECT id, bates_nr, tom, strona, sygnatura, 
               substr(tresc_improved, 1, 200) as preview
        FROM documents
        WHERE tresc_improved LIKE ?
        LIMIT ?
    """, (f'%{query}%', limit))
    
    results = []
    for row in cur.fetchall():
        results.append({
            "id": row[0],
            "bates_nr": row[1],
            "tom": row[2],
            "strona": row[3],
            "sygnatura": row[4],
            "preview": row[5]
        })
    
    conn.close()
    return {"query": query, "count": len(results), "results": results}

@app.get("/results/latest")
async def get_latest_results(limit: int = 10):
    """Get latest processing results"""
    conn = DatabaseManager.get_connection()
    cur = conn.cursor()
    
    cur.execute("""
        SELECT r.*, d.bates_nr, d.sygnatura
        FROM processing_results r
        JOIN documents d ON r.document_id = d.id
        ORDER BY r.created_at DESC
        LIMIT ?
    """, (limit,))
    
    results = []
    for row in cur.fetchall():
        results.append({
            "result_id": row[0],
            "document_id": row[1],
            "bates_nr": row[7],
            "sygnatura": row[8],
            "entities": json.loads(row[3]) if row[3] else {},
            "metrics": json.loads(row[4]) if row[4] else {},
            "processing_time": row[5],
            "created_at": row[6]
        })
    
    conn.close()
    return results

@app.post("/tasks/create")
async def create_task(task_type: str, input_data: Dict[str, Any]):
    """Create processing task"""
    task_id = hashlib.md5(f"{task_type}{datetime.now()}".encode()).hexdigest()[:10]
    
    conn = DatabaseManager.get_connection()
    cur = conn.cursor()
    
    cur.execute("""
        INSERT INTO tasks (task_id, task_type, input_data)
        VALUES (?, ?, ?)
    """, (task_id, task_type, json.dumps(input_data)))
    
    conn.commit()
    conn.close()
    
    return {"task_id": task_id, "status": "created"}

@app.on_event("startup")
async def startup_event():
    """Initialize on startup"""
    print("""
    ╔══════════════════════════════════════════════════════╗
    ║           PORTABLE LEGAL AI SYSTEM                  ║
    ║              Tryb: OFFLINE                          ║
    ║         Baza: SQLite (lokalnie)                     ║
    ╚══════════════════════════════════════════════════════╝
    """)
    
    # Log startup
    log_file = os.path.join(LOGS_DIR, 'portable.log')
    with open(log_file, 'a') as f:
        f.write(f"\n[{datetime.now()}] System started\n")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8001, log_level="info")