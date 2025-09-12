#!/usr/bin/env python3
"""
Production Server - Ready for immediate deployment
Connects to Neon with 721,487 legal documents
"""

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
import psycopg2
from psycopg2.extras import RealDictCursor
import uvicorn
import asyncio
from datetime import datetime
import json
from typing import Optional, Dict, Any, List
import hashlib

# Database connection
DATABASE_URL = 'postgresql://neondb_owner:npg_Uy9Kwf7juJsi@ep-super-band-ada7zgr3-pooler.c-2.us-east-1.aws.neon.tech/neondb?sslmode=require'

# FastAPI app
app = FastAPI(
    title="Legal AI Production System",
    description="Processing 721k legal documents with AI",
    version="1.0.0"
)

class DatabaseManager:
    """Manage Neon database connections"""
    
    @staticmethod
    def get_connection():
        return psycopg2.connect(DATABASE_URL)
    
    @staticmethod
    def execute_query(query: str, params: tuple = None):
        conn = DatabaseManager.get_connection()
        cur = conn.cursor(cursor_factory=RealDictCursor)
        try:
            cur.execute(query, params)
            if query.strip().upper().startswith('SELECT'):
                result = cur.fetchall()
            else:
                conn.commit()
                result = {"affected_rows": cur.rowcount}
            return result
        finally:
            cur.close()
            conn.close()

@app.get("/")
async def root():
    """Main endpoint with system status"""
    return {
        "system": "Legal AI Production",
        "status": "online",
        "documents": "721,487 legal documents",
        "endpoints": [
            "/docs - API documentation",
            "/stats - Database statistics",
            "/documents/search - Search documents",
            "/documents/analyze - Analyze document",
            "/tasks/create - Create processing task",
            "/workers/status - Worker status"
        ]
    }

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    try:
        # Test database connection
        conn = DatabaseManager.get_connection()
        conn.close()
        return {"status": "healthy", "database": "connected"}
    except Exception as e:
        return JSONResponse(
            status_code=503,
            content={"status": "unhealthy", "error": str(e)}
        )

@app.get("/stats")
async def get_statistics():
    """Get database statistics"""
    stats = {}
    
    # Document count
    result = DatabaseManager.execute_query(
        "SELECT COUNT(*) as total FROM master_legal_documents"
    )
    stats["total_documents"] = result[0]['total']
    
    # Documents with content
    result = DatabaseManager.execute_query("""
        SELECT COUNT(*) as with_content 
        FROM master_legal_documents 
        WHERE tresc_strony IS NOT NULL
    """)
    stats["documents_with_content"] = result[0]['with_content']
    
    # Document types
    result = DatabaseManager.execute_query("""
        SELECT typ_dokumentu, COUNT(*) as count
        FROM master_legal_documents
        WHERE typ_dokumentu IS NOT NULL
        GROUP BY typ_dokumentu
        ORDER BY count DESC
        LIMIT 10
    """)
    stats["document_types"] = {r['typ_dokumentu']: r['count'] for r in result}
    
    # Recent activity
    result = DatabaseManager.execute_query("""
        SELECT DATE(created_at) as date, COUNT(*) as count
        FROM master_legal_documents
        WHERE created_at IS NOT NULL
        GROUP BY DATE(created_at)
        ORDER BY date DESC
        LIMIT 7
    """)
    stats["recent_activity"] = [{"date": str(r['date']), "count": r['count']} for r in result]
    
    return stats

@app.get("/documents/search")
async def search_documents(
    query: str,
    limit: int = 10,
    offset: int = 0
):
    """Search legal documents"""
    if not query:
        raise HTTPException(status_code=400, detail="Query parameter required")
    
    # Search in document content
    results = DatabaseManager.execute_query("""
        SELECT 
            sygnatura_sprawy,
            typ_dokumentu,
            data_dokumentu,
            osoby,
            substring(tresc_strony, 1, 500) as preview
        FROM master_legal_documents
        WHERE tresc_strony ILIKE %s
        ORDER BY data_dokumentu DESC
        LIMIT %s OFFSET %s
    """, (f'%{query}%', limit, offset))
    
    return {
        "query": query,
        "count": len(results),
        "results": results
    }

@app.post("/documents/analyze")
async def analyze_document(sygnatura: str):
    """Analyze a specific document"""
    # Get document
    result = DatabaseManager.execute_query("""
        SELECT * FROM master_legal_documents
        WHERE sygnatura_sprawy = %s
        LIMIT 1
    """, (sygnatura,))
    
    if not result:
        raise HTTPException(status_code=404, detail="Document not found")
    
    doc = result[0]
    
    # Perform analysis
    analysis = {
        "sygnatura": doc['sygnatura_sprawy'],
        "type": doc['typ_dokumentu'],
        "date": str(doc['data_dokumentu']) if doc['data_dokumentu'] else None,
        "content_length": len(doc['tresc_strony']) if doc['tresc_strony'] else 0,
        "word_count": len(doc['tresc_strony'].split()) if doc['tresc_strony'] else 0,
        "has_persons": bool(doc['osoby']),
        "has_company": bool(doc['firma_instytucja']),
        "ocr_quality": doc['jakosc_ocr'],
        "analyzed_at": datetime.now().isoformat()
    }
    
    # Extract key phrases
    if doc['tresc_strony']:
        text = doc['tresc_strony'].lower()
        analysis["keywords"] = {
            "has_verdict": "wyrok" in text,
            "has_testimony": "zeznania" in text or "przesluchanie" in text,
            "has_evidence": "dowod" in text or "dowody" in text,
            "has_appeal": "apelacja" in text or "odwolanie" in text
        }
    
    return analysis

@app.post("/tasks/create")
async def create_task(
    task_type: str,
    document_ids: Optional[List[str]] = None,
    parameters: Optional[Dict[str, Any]] = None
):
    """Create a new processing task"""
    task_id = hashlib.md5(f"{task_type}{datetime.now()}".encode()).hexdigest()[:10]
    
    # Create task in database
    DatabaseManager.execute_query("""
        INSERT INTO task_queue (task_id, task_type, input_data, status, created_at)
        VALUES (%s, %s, %s, 'pending', NOW())
    """, (task_id, task_type, json.dumps({
        "document_ids": document_ids,
        "parameters": parameters
    })))
    
    return {
        "task_id": task_id,
        "status": "created",
        "task_type": task_type,
        "documents": len(document_ids) if document_ids else 0
    }

@app.get("/workers/status")
async def get_workers_status():
    """Get status of all workers"""
    workers = DatabaseManager.execute_query("""
        SELECT 
            worker_id,
            platform,
            status,
            last_heartbeat,
            tasks_completed,
            capabilities
        FROM workers
        WHERE last_heartbeat > NOW() - INTERVAL '5 minutes'
        ORDER BY last_heartbeat DESC
    """)
    
    return {
        "online_workers": len(workers),
        "workers": workers
    }

@app.get("/documents/random")
async def get_random_document():
    """Get a random document for testing"""
    result = DatabaseManager.execute_query("""
        SELECT 
            sygnatura_sprawy,
            typ_dokumentu,
            substring(tresc_strony, 1, 1000) as preview
        FROM master_legal_documents
        WHERE tresc_strony IS NOT NULL
        ORDER BY RANDOM()
        LIMIT 1
    """)
    
    return result[0] if result else {"error": "No documents found"}

@app.on_event("startup")
async def startup_event():
    """Initialize on startup"""
    print("""
    🏭 LEGAL AI PRODUCTION SYSTEM
    =====================================
    Database: Neon (721,487 documents)
    API: FastAPI + Uvicorn
    Ready for production deployment
    """)
    
    # Ensure tables exist
    try:
        DatabaseManager.execute_query("""
            CREATE TABLE IF NOT EXISTS task_queue (
                task_id VARCHAR(50) PRIMARY KEY,
                task_type VARCHAR(50),
                input_data JSONB,
                result JSONB,
                status VARCHAR(20) DEFAULT 'pending',
                worker_id VARCHAR(100),
                created_at TIMESTAMP DEFAULT NOW(),
                started_at TIMESTAMP,
                completed_at TIMESTAMP
            )
        """)
        
        DatabaseManager.execute_query("""
            CREATE TABLE IF NOT EXISTS workers (
                worker_id VARCHAR(100) PRIMARY KEY,
                platform VARCHAR(50),
                capabilities JSONB,
                status VARCHAR(20),
                last_heartbeat TIMESTAMP,
                tasks_completed INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT NOW()
            )
        """)
        
        print("✅ Database tables verified")
    except Exception as e:
        print(f"⚠️ Database setup warning: {e}")

if __name__ == "__main__":
    print("""
    🚀 Starting Production Server
    Visit http://localhost:8000/docs for API documentation
    Press Ctrl+C to stop
    """)
    
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000,
        log_level="info"
    )
