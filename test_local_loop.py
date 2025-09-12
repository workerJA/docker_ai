#!/usr/bin/env python3
"""
Test Local Loop - Sprawdzenie wydajności na moim weteranie GTX 960
Pętle na arkuszu bez Hetznera (póki nie masz SSH)
"""
import asyncio
import time
import psycopg2
import json
import numpy as np
from datetime import datetime
import subprocess
import os
from pathlib import Path

class LocalTestLoop:
    """Test loop na lokalnym sprzęcie"""
    
    def __init__(self):
        # GTX 960 4GB - stary ale jary
        self.gpu_name = "GTX 960"
        self.gpu_memory = "4GB"
        
        # Neon connection
        self.db_url = 'postgresql://neondb_owner:npg_Uy9Kwf7juJsi@ep-super-band-ada7zgr3-pooler.c-2.us-east-1.aws.neon.tech/neondb?sslmode=require'
        
        # Test data
        self.test_results = []
        
        print(f"""
        🖥️ Local Test Environment
        GPU: {self.gpu_name} {self.gpu_memory}
        CPU: Tesseract OCR (server edition)
        Target: Direct to Neon (bypass Hetzner)
        """)
    
    async def test_ocr_cpu(self, image_path: str = None):
        """Test OCR na CPU - Tesseract server edition"""
        
        if not image_path:
            # Create test image with text
            from PIL import Image, ImageDraw, ImageFont
            
            img = Image.new('RGB', (800, 600), color='white')
            draw = ImageDraw.Draw(img)
            
            # Test text in Polish
            test_text = """
            Test arkusza lokalnego
            Weteran GTX 960 działa
            OCR na CPU jest szybszy
            Mistral czeka na drugą kartę
            """
            
            try:
                font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 24)
            except:
                font = ImageFont.load_default()
            
            draw.text((50, 50), test_text, fill='black', font=font)
            image_path = "/tmp/test_ocr.png"
            img.save(image_path)
        
        # Run Tesseract
        start = time.time()
        
        try:
            result = subprocess.run(
                ['tesseract', image_path, 'stdout', '-l', 'pol+eng', '--oem', '1'],
                capture_output=True, text=True, timeout=10
            )
            
            ocr_time = time.time() - start
            
            return {
                "engine": "tesseract_cpu",
                "time": ocr_time,
                "text": result.stdout[:500],
                "status": "success"
            }
        except Exception as e:
            return {"engine": "tesseract_cpu", "error": str(e)}
    
    async def test_mistral_light(self):
        """Test lekki model - Mistral/Phi na CPU"""
        
        # Sprawdź czy jest ollama
        if subprocess.run(['which', 'ollama'], capture_output=True).returncode != 0:
            print("⚠️ Ollama not installed - skipping LLM test")
            return {"engine": "mistral", "status": "skipped"}
        
        start = time.time()
        
        try:
            # Pull light model
            subprocess.run(['ollama', 'pull', 'phi'], capture_output=True)
            
            # Test inference
            result = subprocess.run(
                ['ollama', 'run', 'phi', 'Napisz krótko: czym jest OCR?'],
                capture_output=True, text=True, timeout=30
            )
            
            llm_time = time.time() - start
            
            return {
                "engine": "phi_cpu",
                "time": llm_time,
                "response": result.stdout[:500],
                "status": "success"
            }
        except Exception as e:
            return {"engine": "phi", "error": str(e)}
    
    async def test_vector_search(self):
        """Test wektorów na GPU (jeśli torch ma CUDA)"""
        
        try:
            import torch
            
            if torch.cuda.is_available():
                device = "cuda"
                gpu_name = torch.cuda.get_device_name(0)
                print(f"✅ CUDA available: {gpu_name}")
            else:
                device = "cpu"
                print("⚠️ Running on CPU")
            
            # Test vector operations
            start = time.time()
            
            # Create random vectors
            vectors = torch.randn(1000, 768).to(device)  # 1000 embeddings
            query = torch.randn(1, 768).to(device)
            
            # Cosine similarity
            similarities = torch.nn.functional.cosine_similarity(
                query, vectors, dim=1
            )
            
            # Find top-k
            top_k = torch.topk(similarities, k=10)
            
            vector_time = time.time() - start
            
            return {
                "engine": f"torch_{device}",
                "time": vector_time,
                "vectors_processed": 1000,
                "device": device,
                "status": "success"
            }
            
        except Exception as e:
            return {"engine": "torch", "error": str(e)}
    
    async def run_spreadsheet_loop(self, iterations: int = 5):
        """Główna pętla testowa - symulacja arkusza"""
        
        print(f"\n📊 Starting {iterations} iterations on spreadsheet...")
        
        all_results = []
        
        for i in range(iterations):
            print(f"\n--- Iteration {i+1}/{iterations} ---")
            
            iteration_start = time.time()
            
            # 1. OCR test
            ocr_result = await self.test_ocr_cpu()
            print(f"OCR: {ocr_result.get('time', 'N/A'):.2f}s")
            
            # 2. Vector test  
            vector_result = await self.test_vector_search()
            print(f"Vectors: {vector_result.get('time', 'N/A'):.2f}s")
            
            # 3. LLM test (optional)
            # llm_result = await self.test_mistral_light()
            
            iteration_time = time.time() - iteration_start
            
            result = {
                "iteration": i + 1,
                "timestamp": datetime.now().isoformat(),
                "total_time": iteration_time,
                "ocr": ocr_result,
                "vectors": vector_result,
                # "llm": llm_result
            }
            
            all_results.append(result)
            
            # Save to Neon
            await self.save_to_neon(result)
            
            # Small delay between iterations
            await asyncio.sleep(1)
        
        # Summary
        self.print_summary(all_results)
        
        return all_results
    
    async def save_to_neon(self, result: dict):
        """Save test results to Neon"""
        
        try:
            conn = psycopg2.connect(self.db_url)
            cur = conn.cursor()
            
            # Create table if not exists
            cur.execute("""
                CREATE TABLE IF NOT EXISTS benchmark_results (
                    id SERIAL PRIMARY KEY,
                    worker_id VARCHAR(100),
                    gpu_name VARCHAR(100),
                    iteration INTEGER,
                    total_time FLOAT,
                    ocr_time FLOAT,
                    vector_time FLOAT,
                    result_data JSONB,
                    created_at TIMESTAMP DEFAULT NOW()
                )
            """)
            
            # Insert result
            cur.execute("""
                INSERT INTO benchmark_results 
                (worker_id, gpu_name, iteration, total_time, ocr_time, vector_time, result_data)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, (
                "local_gtx960",
                self.gpu_name,
                result['iteration'],
                result['total_time'],
                result['ocr'].get('time', 0),
                result['vectors'].get('time', 0),
                json.dumps(result)
            ))
            
            conn.commit()
            cur.close()
            conn.close()
            
            print(f"✅ Saved to Neon")
            
        except Exception as e:
            print(f"⚠️ Neon save error: {e}")
    
    def print_summary(self, results: list):
        """Print performance summary"""
        
        print("\n" + "="*50)
        print("📊 PERFORMANCE SUMMARY")
        print("="*50)
        
        # Calculate averages
        ocr_times = [r['ocr'].get('time', 0) for r in results if 'time' in r.get('ocr', {})]
        vector_times = [r['vectors'].get('time', 0) for r in results if 'time' in r.get('vectors', {})]
        total_times = [r['total_time'] for r in results]
        
        if ocr_times:
            print(f"OCR Average: {np.mean(ocr_times):.3f}s (CPU)")
        
        if vector_times:
            device = results[0]['vectors'].get('device', 'unknown')
            print(f"Vector Average: {np.mean(vector_times):.3f}s ({device.upper()})")
        
        print(f"Total Average: {np.mean(total_times):.3f}s per iteration")
        print(f"Throughput: {len(results) / sum(total_times):.2f} iterations/second")
        
        print("\n🖥️ System Info:")
        print(f"GPU: {self.gpu_name} {self.gpu_memory}")
        print(f"OCR: Tesseract (CPU optimized)")
        print(f"Storage: Direct to Neon (no cache)")
        
        print("\n💡 Recommendations:")
        if np.mean(ocr_times) < 1.0:
            print("✅ OCR performance is good on CPU")
        else:
            print("⚠️ Consider batch processing for OCR")
        
        if 'cuda' in str(results[0].get('vectors', {}).get('device', '')):
            print("✅ GPU acceleration working for vectors")
        else:
            print("⚠️ GPU not used for vectors - check CUDA")
        
        print("\n🎮 Next steps:")
        print("1. Add second GPU (GT 730) for Mistral")
        print("2. Fix Hetzner SSH connection")
        print("3. Enable distributed processing")

async def main():
    """Run benchmark"""
    
    print("""
    🔬 LOCAL BENCHMARK TEST
    Testing OCR + Vectors on GTX 960
    Results will be saved to Neon
    """)
    
    # Create test instance
    tester = LocalTestLoop()
    
    # Run tests
    results = await tester.run_spreadsheet_loop(iterations=3)
    
    print("\n✅ Test complete! Check Neon for results.")

if __name__ == "__main__":
    asyncio.run(main())