#!/usr/bin/env python3
"""
Local Production Worker - Start processing legal documents
Connects to existing Neon tables with legal AI data
"""

import asyncio
import psycopg2
from psycopg2.extras import RealDictCursor
import json
import time
from datetime import datetime
import hashlib
import os
import sys

# Database connection
DATABASE_URL = 'postgresql://neondb_owner:npg_Uy9Kwf7juJsi@ep-super-band-ada7zgr3-pooler.c-2.us-east-1.aws.neon.tech/neondb?sslmode=require'

class LegalDocumentProcessor:
    """Process legal documents from existing Neon tables"""
    
    def __init__(self):
        self.worker_id = f"local_legal_{os.getpid()}"
        self.processed_count = 0
        
    def analyze_tables(self):
        """Analyze existing legal document tables"""
        print("📚 Analyzing Legal Document Tables...")
        print("="*60)
        
        conn = psycopg2.connect(DATABASE_URL)
        cur = conn.cursor(cursor_factory=RealDictCursor)
        
        # Analyze each legal table
        legal_tables = [
            'master_legal_documents',
            'master_legal_documents_v2',
            'master_legal_documents_ocr2',
            'master_legal_documents_ai',
            'legal_ai_data',
            'sqlite_legal_documents'
        ]
        
        for table in legal_tables:
            try:
                # Get row count
                cur.execute(f"SELECT COUNT(*) FROM {table}")
                count = cur.fetchone()['count']
                
                # Get columns
                cur.execute(f"""
                    SELECT column_name, data_type 
                    FROM information_schema.columns 
                    WHERE table_name = '{table}'
                    ORDER BY ordinal_position
                """)
                columns = cur.fetchall()
                
                print(f"\n📁 Table: {table}")
                print(f"   Records: {count:,}")
                print(f"   Columns ({len(columns)}):")
                for col in columns[:5]:  # Show first 5 columns
                    print(f"      • {col['column_name']}: {col['data_type']}")
                if len(columns) > 5:
                    print(f"      ... and {len(columns)-5} more columns")
                    
                # Get sample data
                cur.execute(f"""
                    SELECT * FROM {table} 
                    WHERE sygnatura IS NOT NULL 
                    LIMIT 1
                """)
                sample = cur.fetchone()
                if sample and 'sygnatura' in sample:
                    print(f"   Sample sygnatura: {sample['sygnatura']}")
                    
            except Exception as e:
                print(f"   ⚠️ Error reading {table}: {str(e)[:50]}")
        
        conn.close()
        
    async def process_documents(self):
        """Process unprocessed legal documents"""
        print("\n🚀 Starting Document Processing...")
        print("="*60)
        
        conn = psycopg2.connect(DATABASE_URL)
        cur = conn.cursor(cursor_factory=RealDictCursor)
        
        try:
            # Check for documents needing processing
            cur.execute("""
                SELECT sygnatura, tresc, id
                FROM master_legal_documents
                WHERE tresc IS NOT NULL
                AND LENGTH(tresc) > 100
                AND (ai_analyzed IS NULL OR ai_analyzed = false)
                LIMIT 10
            """)
            
            documents = cur.fetchall()
            
            if not documents:
                print("❌ No documents need processing")
                
                # Try alternative table
                cur.execute("""
                    SELECT COUNT(*) 
                    FROM master_legal_documents_v2
                    WHERE content IS NOT NULL
                """)
                alt_count = cur.fetchone()['count']
                print(f"\n🔄 Alternative: {alt_count:,} documents in v2 table")
                return
            
            print(f"\n📝 Found {len(documents)} documents to process")
            
            for doc in documents:
                print(f"\n🔍 Processing: {doc['sygnatura']}")
                print(f"   Content length: {len(doc['tresc'])} chars")
                
                # Simulate processing
                start_time = time.time()
                
                # Analysis tasks
                analysis = {
                    "word_count": len(doc['tresc'].split()),
                    "sentence_count": doc['tresc'].count('.'),
                    "has_dates": any(year in doc['tresc'] for year in ['2023', '2024', '2022']),
                    "processed_at": datetime.now().isoformat(),
                    "worker_id": self.worker_id
                }
                
                processing_time = time.time() - start_time
                
                # Update database
                cur.execute("""
                    UPDATE master_legal_documents
                    SET ai_analyzed = true,
                        ai_analysis_data = %s,
                        updated_at = NOW()
                    WHERE id = %s
                """, (json.dumps(analysis), doc['id']))
                
                conn.commit()
                self.processed_count += 1
                
                print(f"   ✅ Processed in {processing_time:.2f}s")
                print(f"   Stats: {analysis['word_count']} words, {analysis['sentence_count']} sentences")
                
                # Small delay to prevent overload
                await asyncio.sleep(0.5)
                
        except Exception as e:
            print(f"\n❌ Error: {e}")
            
        finally:
            conn.close()
            
        print(f"\n🏁 Completed! Processed {self.processed_count} documents")
        
    async def monitor_performance(self):
        """Monitor processing performance"""
        print("\n📊 Performance Metrics:")
        print("="*60)
        
        conn = psycopg2.connect(DATABASE_URL)
        cur = conn.cursor(cursor_factory=RealDictCursor)
        
        # Check test_results table
        try:
            cur.execute("""
                SELECT 
                    worker,
                    test_type,
                    COUNT(*) as tests,
                    AVG(CAST(result->>'ocr_time' AS FLOAT)) as avg_time
                FROM test_results
                WHERE created_at > NOW() - INTERVAL '7 days'
                GROUP BY worker, test_type
                ORDER BY avg_time
            """)
            
            results = cur.fetchall()
            
            if results:
                print("\n⚡ Recent Performance (last 7 days):")
                for r in results:
                    if r['avg_time']:
                        print(f"   {r['worker']}: {r['test_type']} - {r['avg_time']:.2f}s avg ({r['tests']} tests)")
            else:
                print("   No recent performance data")
                
        except Exception as e:
            print(f"   ⚠️ Could not read performance data: {str(e)[:50]}")
            
        conn.close()

async def main():
    """
    Main production runner
    """
    print("""
    🏭 Legal Document Processing System
    Connected to Production Neon Database
    ============================================
    """)
    
    processor = LegalDocumentProcessor()
    
    # Analyze existing tables
    processor.analyze_tables()
    
    # Monitor performance
    await processor.monitor_performance()
    
    # Process documents
    print("\n🔄 Starting document processing loop...")
    print("Press Ctrl+C to stop\n")
    
    try:
        while True:
            await processor.process_documents()
            print("\n⏳ Waiting 30 seconds before next batch...")
            await asyncio.sleep(30)
    except KeyboardInterrupt:
        print("\n✋ Stopping processor...")
        print(f"Total processed: {processor.processed_count} documents")

if __name__ == "__main__":
    asyncio.run(main())
