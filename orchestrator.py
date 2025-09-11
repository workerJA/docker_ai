#!/usr/bin/env python3
"""
Model Orchestrator - Central system for managing distributed AI models
Orkiestrator modeli - zarządzanie rozproszonymi modelami AI
"""
import asyncio
import json
import os
from typing import Dict, List, Any, Optional
from dataclasses import dataclass
from enum import Enum
import aiohttp
from datetime import datetime
import psycopg2
from psycopg2.extras import RealDictCursor
import redis
import hashlib
from pathlib import Path

class NodeType(Enum):
    LINUX_LOCAL = "linux_local"
    WINDOWS_LOCAL = "windows_local" 
    LINUX_SERVER = "linux_server"
    CLOUD = "cloud"

@dataclass
class ComputeNode:
    """Representation of a compute node"""
    node_id: str
    node_type: NodeType
    host: str
    port: int
    capabilities: List[str]  # ["gpu", "ocr", "llm", "vector"]
    status: str = "offline"
    last_heartbeat: datetime = None
    current_load: float = 0.0
    models: List[str] = None

class ModelOrchestrator:
    """Central orchestrator for distributed model execution"""
    
    def __init__(self):
        # Database connection (Neon)
        self.db_url = os.getenv('DATABASE_URL')
        
        # Redis for task queue and caching
        self.redis_client = redis.Redis(
            host=os.getenv('REDIS_HOST', 'localhost'),
            port=int(os.getenv('REDIS_PORT', 6379)),
            decode_responses=True
        )
        
        # Compute nodes registry
        self.nodes: Dict[str, ComputeNode] = {}
        
        # Vector DB config
        self.vector_db_config = {
            "type": "qdrant",  # or "weaviate", "pinecone"
            "host": os.getenv('VECTOR_DB_HOST', 'localhost'),
            "port": int(os.getenv('VECTOR_DB_PORT', 6333))
        }
        
        # Model configurations
        self.model_configs = {
            "local_llm": {
                "ollama": ["llama2", "mistral", "codellama"],
                "llama_cpp": ["llama-2-7b", "mistral-7b"],
                "training_enabled": True
            },
            "large_models": {
                "gpt4": {"provider": "azure", "endpoint": os.getenv('AZURE_AI_ENDPOINT')},
                "claude": {"provider": "anthropic", "endpoint": "https://api.anthropic.com"},
                "gemini": {"provider": "google", "endpoint": "https://generativelanguage.googleapis.com"}
            }
        }
        
    async def initialize_database(self):
        """Initialize database schema for orchestration"""
        conn = psycopg2.connect(self.db_url)
        cur = conn.cursor()
        
        # Create tables
        cur.execute("""
            CREATE TABLE IF NOT EXISTS compute_nodes (
                node_id VARCHAR(50) PRIMARY KEY,
                node_type VARCHAR(20),
                host VARCHAR(255),
                port INTEGER,
                capabilities JSONB,
                status VARCHAR(20),
                last_heartbeat TIMESTAMP,
                current_load FLOAT,
                models JSONB,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            
            CREATE TABLE IF NOT EXISTS model_tasks (
                task_id VARCHAR(50) PRIMARY KEY,
                task_type VARCHAR(50),
                model_name VARCHAR(100),
                input_data JSONB,
                output_data JSONB,
                status VARCHAR(20),
                assigned_node VARCHAR(50),
                priority INTEGER DEFAULT 5,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                started_at TIMESTAMP,
                completed_at TIMESTAMP,
                error_message TEXT
            );
            
            CREATE TABLE IF NOT EXISTS training_jobs (
                job_id VARCHAR(50) PRIMARY KEY,
                model_name VARCHAR(100),
                dataset_path TEXT,
                hyperparameters JSONB,
                metrics JSONB,
                status VARCHAR(20),
                node_id VARCHAR(50),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP
            );
            
            CREATE TABLE IF NOT EXISTS knowledge_base (
                kb_id VARCHAR(50) PRIMARY KEY,
                content TEXT,
                embedding VECTOR(1536),  -- for pgvector
                metadata JSONB,
                source VARCHAR(255),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        
        conn.commit()
        cur.close()
        conn.close()
    
    async def register_node(self, node: ComputeNode) -> bool:
        """Register a new compute node"""
        self.nodes[node.node_id] = node
        
        # Save to database
        conn = psycopg2.connect(self.db_url)
        cur = conn.cursor()
        
        cur.execute("""
            INSERT INTO compute_nodes 
            (node_id, node_type, host, port, capabilities, status, models)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (node_id) 
            DO UPDATE SET 
                status = EXCLUDED.status,
                last_heartbeat = CURRENT_TIMESTAMP,
                capabilities = EXCLUDED.capabilities,
                models = EXCLUDED.models
        """, (
            node.node_id,
            node.node_type.value,
            node.host,
            node.port,
            json.dumps(node.capabilities),
            node.status,
            json.dumps(node.models or [])
        ))
        
        conn.commit()
        cur.close()
        conn.close()
        
        print(f"✅ Node registered: {node.node_id} ({node.node_type.value})")
        return True
    
    async def distribute_task(self, task_type: str, model: str, input_data: Any) -> Dict[str, Any]:
        """Distribute task to appropriate node based on load and capabilities"""
        
        # Generate task ID
        task_id = hashlib.md5(f"{task_type}{model}{datetime.now()}".encode()).hexdigest()[:10]
        
        # Find best node for task
        best_node = await self._select_best_node(task_type, model)
        
        if not best_node:
            return {"error": "No available node for task"}
        
        # Queue task
        task = {
            "task_id": task_id,
            "task_type": task_type,
            "model": model,
            "input_data": input_data,
            "assigned_node": best_node.node_id,
            "status": "queued"
        }
        
        # Save to database
        conn = psycopg2.connect(self.db_url)
        cur = conn.cursor()
        
        cur.execute("""
            INSERT INTO model_tasks 
            (task_id, task_type, model_name, input_data, status, assigned_node)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (
            task_id,
            task_type,
            model,
            json.dumps(input_data),
            "queued",
            best_node.node_id
        ))
        
        conn.commit()
        cur.close()
        conn.close()
        
        # Send to node via Redis queue
        self.redis_client.lpush(f"tasks:{best_node.node_id}", json.dumps(task))
        
        return {
            "task_id": task_id,
            "assigned_node": best_node.node_id,
            "status": "queued"
        }
    
    async def _select_best_node(self, task_type: str, model: str) -> Optional[ComputeNode]:
        """Select best node based on task requirements and node capabilities"""
        
        suitable_nodes = []
        
        for node_id, node in self.nodes.items():
            # Check if node is online
            if node.status != "online":
                continue
            
            # Check capabilities
            if task_type == "ocr" and "ocr" not in node.capabilities:
                continue
            
            if task_type == "llm" and "llm" not in node.capabilities:
                continue
            
            # Check if node has the model
            if model in (node.models or []):
                suitable_nodes.append((node, 0))  # Priority 0 for nodes with model
            else:
                suitable_nodes.append((node, 1))  # Priority 1 for nodes without
        
        if not suitable_nodes:
            return None
        
        # Sort by priority and load
        suitable_nodes.sort(key=lambda x: (x[1], x[0].current_load))
        
        return suitable_nodes[0][0]
    
    async def start_training_cycle(self, model_name: str, dataset_path: str, nodes: List[str] = None):
        """Start distributed training cycle across multiple nodes"""
        
        job_id = hashlib.md5(f"{model_name}{datetime.now()}".encode()).hexdigest()[:10]
        
        # Default to all available nodes
        if nodes is None:
            nodes = [n for n, node in self.nodes.items() 
                    if node.status == "online" and "training" in node.capabilities]
        
        training_config = {
            "job_id": job_id,
            "model_name": model_name,
            "dataset_path": dataset_path,
            "nodes": nodes,
            "strategy": "data_parallel",  # or "model_parallel"
            "hyperparameters": {
                "learning_rate": 0.001,
                "batch_size": 32,
                "epochs": 10
            }
        }
        
        # Save training job
        conn = psycopg2.connect(self.db_url)
        cur = conn.cursor()
        
        cur.execute("""
            INSERT INTO training_jobs 
            (job_id, model_name, dataset_path, hyperparameters, status)
            VALUES (%s, %s, %s, %s, %s)
        """, (
            job_id,
            model_name,
            dataset_path,
            json.dumps(training_config["hyperparameters"]),
            "initializing"
        ))
        
        conn.commit()
        cur.close()
        conn.close()
        
        # Distribute training tasks
        for node_id in nodes:
            task = {
                "type": "training",
                "job_id": job_id,
                "config": training_config
            }
            self.redis_client.lpush(f"training:{node_id}", json.dumps(task))
        
        return {"job_id": job_id, "nodes": nodes, "status": "started"}
    
    async def update_vector_db(self, content: str, metadata: Dict[str, Any]):
        """Update vector database with new knowledge"""
        
        # Generate embedding
        embedding = await self._generate_embedding(content)
        
        # Store in vector DB (example with Qdrant)
        if self.vector_db_config["type"] == "qdrant":
            from qdrant_client import QdrantClient
            from qdrant_client.models import PointStruct
            
            client = QdrantClient(
                host=self.vector_db_config["host"],
                port=self.vector_db_config["port"]
            )
            
            point_id = hashlib.md5(content.encode()).hexdigest()
            
            client.upsert(
                collection_name="knowledge_base",
                points=[
                    PointStruct(
                        id=point_id,
                        vector=embedding,
                        payload={"content": content, **metadata}
                    )
                ]
            )
        
        # Also store in PostgreSQL with pgvector
        conn = psycopg2.connect(self.db_url)
        cur = conn.cursor()
        
        cur.execute("""
            INSERT INTO knowledge_base (kb_id, content, embedding, metadata, source)
            VALUES (%s, %s, %s, %s, %s)
        """, (
            hashlib.md5(content.encode()).hexdigest()[:10],
            content,
            embedding,
            json.dumps(metadata),
            metadata.get("source", "unknown")
        ))
        
        conn.commit()
        cur.close()
        conn.close()
        
        return {"status": "success", "content_length": len(content)}
    
    async def _generate_embedding(self, text: str) -> List[float]:
        """Generate embedding for text"""
        # Use local model or API
        # Example with sentence-transformers
        try:
            from sentence_transformers import SentenceTransformer
            model = SentenceTransformer('all-MiniLM-L6-v2')
            embedding = model.encode(text).tolist()
            return embedding
        except:
            # Fallback to random for demo
            import random
            return [random.random() for _ in range(384)]
    
    async def get_node_status(self) -> Dict[str, Any]:
        """Get status of all nodes"""
        status = {
            "total_nodes": len(self.nodes),
            "online_nodes": sum(1 for n in self.nodes.values() if n.status == "online"),
            "nodes": []
        }
        
        for node_id, node in self.nodes.items():
            status["nodes"].append({
                "node_id": node_id,
                "type": node.node_type.value,
                "status": node.status,
                "load": node.current_load,
                "capabilities": node.capabilities,
                "models": node.models
            })
        
        return status

class NodeAgent:
    """Agent running on each compute node"""
    
    def __init__(self, node_id: str, node_type: NodeType, orchestrator_url: str):
        self.node_id = node_id
        self.node_type = node_type
        self.orchestrator_url = orchestrator_url
        self.models = []
        self.capabilities = []
        
        # Detect capabilities
        self._detect_capabilities()
    
    def _detect_capabilities(self):
        """Auto-detect node capabilities"""
        import subprocess
        
        # Check for GPU
        if subprocess.run("nvidia-smi", shell=True, capture_output=True).returncode == 0:
            self.capabilities.append("gpu")
        
        # Check for OCR tools
        if subprocess.run("which tesseract", shell=True, capture_output=True).returncode == 0:
            self.capabilities.append("ocr")
        
        # Check for Ollama
        if subprocess.run("which ollama", shell=True, capture_output=True).returncode == 0:
            self.capabilities.append("llm")
            self.capabilities.append("training")
        
        self.capabilities.append("vector")  # All nodes can handle vector ops
    
    async def start(self):
        """Start node agent"""
        # Register with orchestrator
        await self._register()
        
        # Start heartbeat
        asyncio.create_task(self._heartbeat_loop())
        
        # Start task processor
        asyncio.create_task(self._process_tasks())
    
    async def _register(self):
        """Register node with orchestrator"""
        async with aiohttp.ClientSession() as session:
            await session.post(
                f"{self.orchestrator_url}/register_node",
                json={
                    "node_id": self.node_id,
                    "node_type": self.node_type.value,
                    "capabilities": self.capabilities,
                    "models": self.models
                }
            )
    
    async def _heartbeat_loop(self):
        """Send heartbeat to orchestrator"""
        while True:
            try:
                async with aiohttp.ClientSession() as session:
                    await session.post(
                        f"{self.orchestrator_url}/heartbeat",
                        json={
                            "node_id": self.node_id,
                            "load": self._get_current_load()
                        }
                    )
            except:
                pass
            
            await asyncio.sleep(30)  # Every 30 seconds
    
    def _get_current_load(self) -> float:
        """Get current system load"""
        import psutil
        return psutil.cpu_percent() / 100.0
    
    async def _process_tasks(self):
        """Process tasks from queue"""
        redis_client = redis.Redis(decode_responses=True)
        
        while True:
            # Check for tasks
            task_data = redis_client.rpop(f"tasks:{self.node_id}")
            
            if task_data:
                task = json.loads(task_data)
                await self._execute_task(task)
            
            await asyncio.sleep(1)
    
    async def _execute_task(self, task: Dict[str, Any]):
        """Execute a single task"""
        task_type = task["task_type"]
        
        if task_type == "ocr":
            from ocr_linux_tools import LinuxOCREngines
            ocr = LinuxOCREngines()
            result = await ocr.multi_engine_ocr(task["input_data"]["image_path"])
        
        elif task_type == "llm":
            # Process with local LLM
            import subprocess
            cmd = f"ollama run {task['model']} \"{task['input_data']['prompt']}\""
            result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
            result = {"output": result.stdout}
        
        # Report result back
        async with aiohttp.ClientSession() as session:
            await session.post(
                f"{self.orchestrator_url}/task_complete",
                json={
                    "task_id": task["task_id"],
                    "result": result
                }
            )

if __name__ == "__main__":
    print("""
    🎭 Model Orchestrator - Distributed AI System
    
    Components:
    1. Orchestrator - Central control
    2. Node Agents - Run on each computer
    3. Vector DB - Knowledge base
    4. Task Queue - Redis-based
    5. Training Pipeline - Distributed training
    
    Supported Nodes:
    - Linux Local (this machine)
    - Windows Local 
    - Linux Server
    - Cloud instances
    
    Start orchestrator: python orchestrator.py --mode orchestrator
    Start node agent: python orchestrator.py --mode agent --node-id linux1
    """)