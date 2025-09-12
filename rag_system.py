#!/usr/bin/env python3
"""
RAG System - Retrieval Augmented Generation with Vector Database
System RAG - Generowanie wspomagane wyszukiwaniem z bazą wektorową
"""
import os
import asyncio
import json
from typing import List, Dict, Any, Optional
import numpy as np
from dataclasses import dataclass
import psycopg2
from datetime import datetime
import hashlib

@dataclass
class Document:
    """Document in knowledge base"""
    doc_id: str
    content: str
    embedding: List[float]
    metadata: Dict[str, Any]
    source: str
    timestamp: datetime

class VectorDatabase:
    """Multi-backend vector database interface"""
    
    def __init__(self, backend: str = "pgvector"):
        self.backend = backend
        self.db_url = os.getenv('DATABASE_URL')
        
        if backend == "pgvector":
            self._init_pgvector()
        elif backend == "qdrant":
            self._init_qdrant()
        elif backend == "chromadb":
            self._init_chromadb()
    
    def _init_pgvector(self):
        """Initialize PostgreSQL with pgvector extension"""
        conn = psycopg2.connect(self.db_url)
        cur = conn.cursor()
        
        # Enable pgvector extension
        cur.execute("CREATE EXTENSION IF NOT EXISTS vector;")
        
        # Create enhanced knowledge base table
        cur.execute("""
            CREATE TABLE IF NOT EXISTS knowledge_vectors (
                doc_id VARCHAR(50) PRIMARY KEY,
                content TEXT NOT NULL,
                embedding vector(384),  -- for all-MiniLM-L6-v2
                metadata JSONB,
                source VARCHAR(255),
                doc_type VARCHAR(50),
                language VARCHAR(10),
                confidence FLOAT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                access_count INTEGER DEFAULT 0,
                relevance_score FLOAT DEFAULT 0.5
            );
            
            CREATE INDEX IF NOT EXISTS idx_embedding ON knowledge_vectors 
            USING ivfflat (embedding vector_cosine_ops);
            
            CREATE INDEX IF NOT EXISTS idx_metadata ON knowledge_vectors 
            USING gin (metadata);
            
            CREATE INDEX IF NOT EXISTS idx_source ON knowledge_vectors (source);
        """)
        
        conn.commit()
        cur.close()
        conn.close()
    
    def _init_qdrant(self):
        """Initialize Qdrant vector database"""
        from qdrant_client import QdrantClient
        from qdrant_client.models import Distance, VectorParams
        
        self.qdrant_client = QdrantClient(
            host=os.getenv('QDRANT_HOST', 'localhost'),
            port=int(os.getenv('QDRANT_PORT', 6333))
        )
        
        # Create collection if not exists
        try:
            self.qdrant_client.create_collection(
                collection_name="knowledge_base",
                vectors_config=VectorParams(size=384, distance=Distance.COSINE)
            )
        except:
            pass  # Collection already exists
    
    def _init_chromadb(self):
        """Initialize ChromaDB"""
        import chromadb
        from chromadb.config import Settings
        
        self.chroma_client = chromadb.Client(Settings(
            chroma_db_impl="duckdb+parquet",
            persist_directory="./chroma_db"
        ))
        
        self.collection = self.chroma_client.get_or_create_collection(
            name="knowledge_base",
            metadata={"hnsw:space": "cosine"}
        )
    
    async def add_document(self, content: str, metadata: Dict[str, Any] = None) -> str:
        """Add document to vector database"""
        
        # Generate document ID
        doc_id = hashlib.md5(content.encode()).hexdigest()[:10]
        
        # Generate embedding
        embedding = await self._generate_embedding(content)
        
        if self.backend == "pgvector":
            conn = psycopg2.connect(self.db_url)
            cur = conn.cursor()
            
            cur.execute("""
                INSERT INTO knowledge_vectors 
                (doc_id, content, embedding, metadata, source, doc_type, language)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (doc_id) DO UPDATE SET
                    content = EXCLUDED.content,
                    embedding = EXCLUDED.embedding,
                    metadata = EXCLUDED.metadata,
                    updated_at = CURRENT_TIMESTAMP
            """, (
                doc_id,
                content,
                embedding,
                json.dumps(metadata or {}),
                metadata.get('source', 'manual') if metadata else 'manual',
                metadata.get('doc_type', 'text') if metadata else 'text',
                metadata.get('language', 'pl') if metadata else 'pl'
            ))
            
            conn.commit()
            cur.close()
            conn.close()
        
        elif self.backend == "qdrant":
            from qdrant_client.models import PointStruct
            
            self.qdrant_client.upsert(
                collection_name="knowledge_base",
                points=[PointStruct(
                    id=doc_id,
                    vector=embedding,
                    payload={"content": content, **(metadata or {})}
                )]
            )
        
        elif self.backend == "chromadb":
            self.collection.add(
                documents=[content],
                embeddings=[embedding],
                metadatas=[metadata or {}],
                ids=[doc_id]
            )
        
        return doc_id
    
    async def search(self, query: str, top_k: int = 5, filters: Dict[str, Any] = None) -> List[Document]:
        """Search for similar documents"""
        
        # Generate query embedding
        query_embedding = await self._generate_embedding(query)
        
        results = []
        
        if self.backend == "pgvector":
            conn = psycopg2.connect(self.db_url)
            cur = conn.cursor()
            
            # Build query with optional filters
            base_query = """
                SELECT doc_id, content, metadata, source, 
                       1 - (embedding <=> %s::vector) as similarity
                FROM knowledge_vectors
            """
            
            where_clauses = []
            params = [query_embedding]
            
            if filters:
                for key, value in filters.items():
                    if key in ['source', 'doc_type', 'language']:
                        where_clauses.append(f"{key} = %s")
                        params.append(value)
                    else:
                        where_clauses.append(f"metadata->>'{{key}}' = %s")
                        params.append(value)
            
            if where_clauses:
                base_query += " WHERE " + " AND ".join(where_clauses)
            
            base_query += " ORDER BY embedding <=> %s::vector LIMIT %s"
            params.extend([query_embedding, top_k])
            
            cur.execute(base_query, params)
            
            for row in cur.fetchall():
                results.append(Document(
                    doc_id=row[0],
                    content=row[1],
                    embedding=[],  # Not returning embedding to save memory
                    metadata=row[2],
                    source=row[3],
                    timestamp=datetime.now()
                ))
            
            # Update access count
            if results:
                doc_ids = [r.doc_id for r in results]
                cur.execute("""
                    UPDATE knowledge_vectors 
                    SET access_count = access_count + 1
                    WHERE doc_id = ANY(%s)
                """, (doc_ids,))
                conn.commit()
            
            cur.close()
            conn.close()
        
        elif self.backend == "qdrant":
            from qdrant_client.models import Filter, FieldCondition, MatchValue
            
            search_filter = None
            if filters:
                conditions = []
                for key, value in filters.items():
                    conditions.append(FieldCondition(
                        key=key,
                        match=MatchValue(value=value)
                    ))
                search_filter = Filter(must=conditions)
            
            search_result = self.qdrant_client.search(
                collection_name="knowledge_base",
                query_vector=query_embedding,
                limit=top_k,
                query_filter=search_filter
            )
            
            for hit in search_result:
                results.append(Document(
                    doc_id=hit.id,
                    content=hit.payload.get('content', ''),
                    embedding=[],
                    metadata=hit.payload,
                    source=hit.payload.get('source', 'unknown'),
                    timestamp=datetime.now()
                ))
        
        return results
    
    async def _generate_embedding(self, text: str) -> List[float]:
        """Generate embedding using local model"""
        try:
            from sentence_transformers import SentenceTransformer
            
            # Cache model
            if not hasattr(self, '_embedding_model'):
                self._embedding_model = SentenceTransformer('all-MiniLM-L6-v2')
            
            embedding = self._embedding_model.encode(text).tolist()
            return embedding
        except ImportError:
            # Fallback to OpenAI-compatible API
            import aiohttp
            
            url = os.getenv('EMBEDDING_API_URL', 'http://localhost:11434/api/embeddings')
            async with aiohttp.ClientSession() as session:
                async with session.post(url, json={"model": "nomic-embed-text", "prompt": text}) as resp:
                    data = await resp.json()
                    return data.get('embedding', [0.0] * 384)

class RAGPipeline:
    """Complete RAG pipeline with prompting strategies"""
    
    def __init__(self, vector_db: VectorDatabase, llm_provider: str = "local"):
        self.vector_db = vector_db
        self.llm_provider = llm_provider
        
        # Prompt templates
        self.prompt_templates = {
            "default": """Na podstawie podanego kontekstu odpowiedz na pytanie.

Kontekst:
{context}

Pytanie: {question}

Odpowiedź:""",
            
            "analytical": """Przeanalizuj poniższy kontekst i udziel szczegółowej odpowiedzi.

Kontekst:
{context}

Zadanie: {question}

Analiza:
1. Kluczowe informacje:
2. Wnioski:
3. Odpowiedź:""",
            
            "summary": """Podsumuj najważniejsze informacje z kontekstu związane z pytaniem.

Kontekst:
{context}

Pytanie: {question}

Podsumowanie:"""
        }
    
    async def query(self, 
                   question: str, 
                   template: str = "default",
                   top_k: int = 5,
                   filters: Dict[str, Any] = None,
                   include_sources: bool = True) -> Dict[str, Any]:
        """Execute RAG query"""
        
        # Step 1: Retrieve relevant documents
        documents = await self.vector_db.search(question, top_k=top_k, filters=filters)
        
        if not documents:
            return {
                "answer": "Nie znaleziono odpowiednich informacji w bazie wiedzy.",
                "sources": [],
                "confidence": 0.0
            }
        
        # Step 2: Build context from documents
        context_parts = []
        sources = []
        
        for i, doc in enumerate(documents, 1):
            context_parts.append(f"[{i}] {doc.content}")
            sources.append({
                "doc_id": doc.doc_id,
                "source": doc.source,
                "metadata": doc.metadata
            })
        
        context = "\n\n".join(context_parts)
        
        # Step 3: Generate prompt
        prompt = self.prompt_templates[template].format(
            context=context,
            question=question
        )
        
        # Step 4: Get LLM response
        answer = await self._generate_answer(prompt)
        
        # Step 5: Calculate confidence
        confidence = self._calculate_confidence(documents, answer)
        
        result = {
            "answer": answer,
            "confidence": confidence,
            "template_used": template,
            "documents_used": len(documents)
        }
        
        if include_sources:
            result["sources"] = sources
        
        return result
    
    async def _generate_answer(self, prompt: str) -> str:
        """Generate answer using LLM"""
        
        if self.llm_provider == "local":
            # Use Ollama
            import subprocess
            
            # Try different models in order of preference
            models = ["llama2", "mistral", "phi"]
            
            for model in models:
                try:
                    result = subprocess.run(
                        f"ollama run {model} \"{prompt}\"",
                        shell=True,
                        capture_output=True,
                        text=True,
                        timeout=30
                    )
                    if result.returncode == 0:
                        return result.stdout.strip()
                except:
                    continue
            
            return "Model lokalny niedostępny"
        
        elif self.llm_provider == "openai":
            import aiohttp
            
            url = "https://api.openai.com/v1/chat/completions"
            headers = {
                "Authorization": f"Bearer {os.getenv('OPENAI_API_KEY')}",
                "Content-Type": "application/json"
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.post(url, headers=headers, json={
                    "model": "gpt-3.5-turbo",
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.7
                }) as resp:
                    data = await resp.json()
                    return data['choices'][0]['message']['content']
        
        return "Brak dostępnego modelu LLM"
    
    def _calculate_confidence(self, documents: List[Document], answer: str) -> float:
        """Calculate confidence score for the answer"""
        
        if not documents or not answer:
            return 0.0
        
        # Simple confidence based on document relevance and answer length
        avg_relevance = sum(doc.metadata.get('relevance_score', 0.5) 
                          for doc in documents) / len(documents)
        
        answer_quality = min(len(answer) / 100, 1.0)  # Normalize by expected length
        
        confidence = (avg_relevance * 0.7 + answer_quality * 0.3)
        
        return round(confidence, 2)
    
    async def train_on_feedback(self, doc_id: str, feedback: str):
        """Update knowledge base based on user feedback"""
        
        if feedback == "helpful":
            # Increase relevance score
            conn = psycopg2.connect(self.vector_db.db_url)
            cur = conn.cursor()
            
            cur.execute("""
                UPDATE knowledge_vectors 
                SET relevance_score = LEAST(relevance_score + 0.1, 1.0)
                WHERE doc_id = %s
            """, (doc_id,))
            
            conn.commit()
            cur.close()
            conn.close()
        
        elif feedback == "not_helpful":
            # Decrease relevance score
            conn = psycopg2.connect(self.vector_db.db_url)
            cur = conn.cursor()
            
            cur.execute("""
                UPDATE knowledge_vectors 
                SET relevance_score = GREATEST(relevance_score - 0.1, 0.0)
                WHERE doc_id = %s
            """, (doc_id,))
            
            conn.commit()
            cur.close()
            conn.close()

class KnowledgeIngestion:
    """System for ingesting various document types into knowledge base"""
    
    def __init__(self, vector_db: VectorDatabase):
        self.vector_db = vector_db
    
    async def ingest_pdf(self, pdf_path: str) -> Dict[str, Any]:
        """Ingest PDF document"""
        from ocr_linux_tools import DocumentProcessor
        
        processor = DocumentProcessor()
        result = await processor.process_pdf(pdf_path)
        
        if result.get('status') == 'success':
            # Split into chunks
            text = result['text']
            chunks = self._split_text(text, chunk_size=500)
            
            doc_ids = []
            for chunk in chunks:
                doc_id = await self.vector_db.add_document(
                    content=chunk,
                    metadata={
                        'source': pdf_path,
                        'doc_type': 'pdf',
                        'method': result.get('method')
                    }
                )
                doc_ids.append(doc_id)
            
            return {
                'status': 'success',
                'documents_created': len(doc_ids),
                'doc_ids': doc_ids
            }
        
        return {'status': 'error', 'message': result.get('error')}
    
    async def ingest_text(self, text: str, metadata: Dict[str, Any] = None) -> str:
        """Ingest plain text"""
        return await self.vector_db.add_document(text, metadata)
    
    async def ingest_url(self, url: str) -> Dict[str, Any]:
        """Ingest content from URL"""
        import aiohttp
        from bs4 import BeautifulSoup
        
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as resp:
                html = await resp.text()
        
        soup = BeautifulSoup(html, 'html.parser')
        text = soup.get_text(strip=True)
        
        # Split and ingest
        chunks = self._split_text(text, chunk_size=500)
        doc_ids = []
        
        for chunk in chunks:
            doc_id = await self.vector_db.add_document(
                content=chunk,
                metadata={
                    'source': url,
                    'doc_type': 'web',
                    'title': soup.title.string if soup.title else ''
                }
            )
            doc_ids.append(doc_id)
        
        return {
            'status': 'success',
            'documents_created': len(doc_ids),
            'doc_ids': doc_ids
        }
    
    def _split_text(self, text: str, chunk_size: int = 500, overlap: int = 50) -> List[str]:
        """Split text into overlapping chunks"""
        words = text.split()
        chunks = []
        
        for i in range(0, len(words), chunk_size - overlap):
            chunk = ' '.join(words[i:i + chunk_size])
            if chunk:
                chunks.append(chunk)
        
        return chunks

if __name__ == "__main__":
    print("""
    🧠 RAG System - Retrieval Augmented Generation
    
    Components:
    1. Vector Database (pgvector/Qdrant/ChromaDB)
    2. Embedding Generation (Sentence Transformers)
    3. Document Ingestion (PDF, Text, Web)
    4. RAG Pipeline with Templates
    5. Feedback Learning
    
    Usage:
    - Initialize: vector_db = VectorDatabase('pgvector')
    - Add docs: await vector_db.add_document(content, metadata)
    - Search: await vector_db.search(query, top_k=5)
    - RAG: rag = RAGPipeline(vector_db)
           result = await rag.query("Your question")
    """)