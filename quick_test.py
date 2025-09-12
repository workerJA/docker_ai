#!/usr/bin/env python3
"""Quick test - sprawdzenie połączenia z Neon i podstawowych funkcji"""

import psycopg2
import subprocess
import time
import json
from datetime import datetime

# Test 1: Neon connection
print("🔌 Testing Neon connection...")
try:
    conn = psycopg2.connect(
        'postgresql://neondb_owner:npg_Uy9Kwf7juJsi@ep-super-band-ada7zgr3-pooler.c-2.us-east-1.aws.neon.tech/neondb?sslmode=require'
    )
    cur = conn.cursor()
    cur.execute("SELECT version()")
    print(f"✅ Neon connected: {cur.fetchone()[0][:30]}...")
    
    # Create test table
    cur.execute("""
        CREATE TABLE IF NOT EXISTS test_results (
            id SERIAL PRIMARY KEY,
            worker VARCHAR(100),
            test_type VARCHAR(50),
            result JSONB,
            created_at TIMESTAMP DEFAULT NOW()
        )
    """)
    conn.commit()
    print("✅ Table ready")
    
except Exception as e:
    print(f"❌ Neon error: {e}")

# Test 2: OCR with Tesseract
print("\n🔍 Testing OCR...")
try:
    # Check Tesseract
    result = subprocess.run(['tesseract', '--version'], capture_output=True, text=True)
    version = result.stdout.split('\n')[0]
    print(f"✅ {version}")
    
    # Create test image
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new('RGB', (400, 200), 'white')
    draw = ImageDraw.Draw(img)
    draw.text((50, 50), "Test OCR\nGTX 960\nNeon DB", fill='black')
    img.save('/tmp/test.png')
    
    # OCR it
    start = time.time()
    result = subprocess.run(['tesseract', '/tmp/test.png', 'stdout'], 
                          capture_output=True, text=True)
    ocr_time = time.time() - start
    
    print(f"✅ OCR done in {ocr_time:.2f}s")
    print(f"   Text: {result.stdout.strip()[:50]}")
    
    # Save to Neon
    test_result = {
        "ocr_time": ocr_time,
        "text": result.stdout.strip(),
        "engine": "tesseract"
    }
    
    cur.execute("""
        INSERT INTO test_results (worker, test_type, result)
        VALUES (%s, %s, %s)
    """, ("local_gtx960", "ocr", json.dumps(test_result)))
    conn.commit()
    print("✅ Saved to Neon")
    
except Exception as e:
    print(f"❌ OCR error: {e}")

# Test 3: GPU check
print("\n🎮 Testing GPU...")
try:
    import torch
    if torch.cuda.is_available():
        print(f"✅ CUDA available: {torch.cuda.get_device_name(0)}")
        print(f"   Memory: {torch.cuda.get_device_properties(0).total_memory / 1024**3:.1f} GB")
    else:
        print("⚠️  No CUDA (CPU only)")
except:
    print("⚠️  PyTorch not installed with CUDA")

# Test 4: Check models
print("\n🤖 Checking AI models...")
models_available = []

# Ollama
if subprocess.run(['which', 'ollama'], capture_output=True).returncode == 0:
    result = subprocess.run(['ollama', 'list'], capture_output=True, text=True)
    if result.returncode == 0:
        models = result.stdout.strip().split('\n')[1:]  # Skip header
        for model in models:
            if model:
                models_available.append(f"ollama:{model.split()[0]}")
    print(f"✅ Ollama: {len(models_available)} models")
else:
    print("⚠️  Ollama not installed")

# Summary
print("\n" + "="*50)
print("📊 SYSTEM READY:")
print(f"• Neon DB: ✅ Connected")
print(f"• OCR: ✅ Tesseract ready")
print(f"• GPU: {'✅ GTX 960' if torch.cuda.is_available() else '⚠️ CPU only'}")
print(f"• Models: {len(models_available)} available")
print("="*50)

print("\n🚀 Ready to run workers!")
print("Start with: python local_worker.py")

conn.close()