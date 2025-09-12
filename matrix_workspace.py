#!/usr/bin/env python3
"""
Matrix Workspace - Collaborative AI Processing Environment
Macierz robocza - środowisko współpracy dla przetwarzania AI
"""
import asyncio
import json
import os
from typing import Dict, List, Any, Optional
from dataclasses import dataclass
from datetime import datetime
import aiohttp
import redis.asyncio as redis
from fastapi import FastAPI, WebSocket, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uuid

# Stack Auth integration
from stack_auth import verify_token, get_user_id

class WorkspaceSession(BaseModel):
    """Workspace session for collaborative work"""
    session_id: str
    name: str
    participants: List[str]
    documents: List[str]
    tasks: List[Dict[str, Any]]
    created_at: datetime
    status: str = "active"

class MatrixTask(BaseModel):
    """Task in the matrix workspace"""
    task_id: str
    task_type: str  # ocr, llm, rag, analysis
    input_data: Dict[str, Any]
    assigned_to: Optional[str] = None
    priority: int = 5
    dependencies: List[str] = []
    results: Optional[Dict[str, Any]] = None
    status: str = "pending"

class CloudOCRProvider:
    """High-volume cloud OCR providers"""
    
    def __init__(self):
        self.providers = {
            "google_vision": {
                "endpoint": "https://vision.googleapis.com/v1/images:annotate",
                "key": os.getenv("GOOGLE_VISION_KEY"),
                "quota": 1000,  # per month free
                "batch_size": 16
            },
            "aws_textract": {
                "region": "us-east-1",
                "key": os.getenv("AWS_ACCESS_KEY"),
                "secret": os.getenv("AWS_SECRET_KEY"),
                "quota": 1000,  # per month free tier
                "batch_size": 10
            },
            "ocr_space": {
                "endpoint": "https://api.ocr.space/parse/image",
                "key": os.getenv("OCR_SPACE_KEY"),
                "quota": 25000,  # per month free
                "batch_size": 1
            },
            "cloudmersive": {
                "endpoint": "https://api.cloudmersive.com/ocr/image/toText",
                "key": os.getenv("CLOUDMERSIVE_KEY"),
                "quota": 800,  # per month free
                "batch_size": 1
            }
        }
        
        # Track usage
        self.usage_tracker = {}
    
    async def process_batch(self, images: List[str], provider: str = "auto") -> List[Dict[str, Any]]:
        """Process batch of images with automatic provider selection"""
        
        if provider == "auto":
            # Select provider with most remaining quota
            provider = self._select_best_provider()
        
        if provider == "google_vision":
            return await self._google_vision_batch(images)
        elif provider == "ocr_space":
            return await self._ocr_space_batch(images)
        elif provider == "aws_textract":
            return await self._aws_textract_batch(images)
        
        return []
    
    def _select_best_provider(self) -> str:
        """Select provider with best availability"""
        scores = {}
        
        for name, config in self.providers.items():
            if not config.get("key"):
                continue
            
            used = self.usage_tracker.get(name, 0)
            remaining = config["quota"] - used
            batch_capability = config["batch_size"]
            
            # Score based on remaining quota and batch size
            scores[name] = remaining * batch_capability
        
        if not scores:
            return "ocr_space"  # Default fallback
        
        return max(scores, key=scores.get)
    
    async def _google_vision_batch(self, images: List[str]) -> List[Dict[str, Any]]:
        """Google Vision API batch processing"""
        
        if not self.providers["google_vision"]["key"]:
            return []
        
        url = f"{self.providers['google_vision']['endpoint']}?key={self.providers['google_vision']['key']}"
        
        requests = []
        for image_path in images[:16]:  # Max 16 per batch
            with open(image_path, 'rb') as f:
                import base64
                content = base64.b64encode(f.read()).decode()
            
            requests.append({
                "image": {"content": content},
                "features": [
                    {"type": "TEXT_DETECTION", "maxResults": 1},
                    {"type": "DOCUMENT_TEXT_DETECTION", "maxResults": 1}
                ]
            })
        
        async with aiohttp.ClientSession() as session:
            async with session.post(url, json={"requests": requests}) as resp:
                data = await resp.json()
                
                results = []
                for response in data.get("responses", []):
                    text = ""
                    if "textAnnotations" in response:
                        text = response["textAnnotations"][0].get("description", "")
                    
                    results.append({
                        "text": text,
                        "provider": "google_vision",
                        "confidence": 0.95
                    })
                
                # Update usage
                self.usage_tracker["google_vision"] = self.usage_tracker.get("google_vision", 0) + len(images)
                
                return results
    
    async def _ocr_space_batch(self, images: List[str]) -> List[Dict[str, Any]]:
        """OCR.space API - high quota free tier"""
        
        if not self.providers["ocr_space"]["key"]:
            return []
        
        url = self.providers["ocr_space"]["endpoint"]
        headers = {"apikey": self.providers["ocr_space"]["key"]}
        
        results = []
        
        for image_path in images:
            with open(image_path, 'rb') as f:
                files = {"file": f}
                data = {
                    "language": "pol",
                    "isOverlayRequired": False,
                    "detectOrientation": True,
                    "scale": True,
                    "OCREngine": 2  # Better for photos
                }
                
                async with aiohttp.ClientSession() as session:
                    async with session.post(url, headers=headers, data=data) as resp:
                        result = await resp.json()
                        
                        if result.get("OCRExitCode") == 1:
                            text = result["ParsedResults"][0]["ParsedText"]
                            results.append({
                                "text": text,
                                "provider": "ocr_space",
                                "confidence": 0.9
                            })
        
        self.usage_tracker["ocr_space"] = self.usage_tracker.get("ocr_space", 0) + len(images)
        return results
    
    async def _aws_textract_batch(self, images: List[str]) -> List[Dict[str, Any]]:
        """AWS Textract - good for forms and tables"""
        
        if not self.providers["aws_textract"]["key"]:
            return []
        
        try:
            import boto3
            
            client = boto3.client(
                'textract',
                region_name=self.providers["aws_textract"]["region"],
                aws_access_key_id=self.providers["aws_textract"]["key"],
                aws_secret_access_key=self.providers["aws_textract"]["secret"]
            )
            
            results = []
            
            for image_path in images[:10]:  # Batch limit
                with open(image_path, 'rb') as f:
                    response = client.detect_document_text(
                        Document={'Bytes': f.read()}
                    )
                
                text_blocks = []
                for block in response['Blocks']:
                    if block['BlockType'] == 'LINE':
                        text_blocks.append(block['Text'])
                
                results.append({
                    "text": "\n".join(text_blocks),
                    "provider": "aws_textract",
                    "confidence": 0.95
                })
            
            self.usage_tracker["aws_textract"] = self.usage_tracker.get("aws_textract", 0) + len(images)
            return results
            
        except Exception as e:
            print(f"AWS Textract error: {e}")
            return []

class MatrixWorkspace:
    """Main workspace orchestrator"""
    
    def __init__(self):
        self.redis_client = None
        self.sessions: Dict[str, WorkspaceSession] = {}
        self.ocr_provider = CloudOCRProvider()
        self.task_queue: Dict[str, List[MatrixTask]] = {}
        
    async def initialize(self):
        """Initialize workspace connections"""
        self.redis_client = await redis.from_url(
            os.getenv("REDIS_URL", "redis://localhost:6379"),
            decode_responses=True
        )
    
    async def create_session(self, name: str, user_id: str) -> WorkspaceSession:
        """Create new collaborative session"""
        
        session_id = str(uuid.uuid4())
        session = WorkspaceSession(
            session_id=session_id,
            name=name,
            participants=[user_id],
            documents=[],
            tasks=[],
            created_at=datetime.now()
        )
        
        self.sessions[session_id] = session
        
        # Store in Redis
        await self.redis_client.hset(
            f"session:{session_id}",
            mapping={
                "name": name,
                "creator": user_id,
                "created_at": session.created_at.isoformat(),
                "status": "active"
            }
        )
        
        return session
    
    async def add_document_batch(self, session_id: str, documents: List[str]) -> List[str]:
        """Add batch of documents to session for processing"""
        
        if session_id not in self.sessions:
            raise ValueError(f"Session {session_id} not found")
        
        session = self.sessions[session_id]
        doc_ids = []
        
        for doc_path in documents:
            doc_id = str(uuid.uuid4())
            doc_ids.append(doc_id)
            
            # Store document reference
            await self.redis_client.hset(
                f"document:{doc_id}",
                mapping={
                    "path": doc_path,
                    "session_id": session_id,
                    "status": "pending",
                    "added_at": datetime.now().isoformat()
                }
            )
            
            session.documents.append(doc_id)
        
        return doc_ids
    
    async def create_matrix_task(self, 
                                session_id: str,
                                task_type: str,
                                input_data: Dict[str, Any],
                                dependencies: List[str] = None) -> MatrixTask:
        """Create task in the matrix"""
        
        task = MatrixTask(
            task_id=str(uuid.uuid4()),
            task_type=task_type,
            input_data=input_data,
            dependencies=dependencies or [],
            status="pending"
        )
        
        # Add to session
        if session_id in self.sessions:
            self.sessions[session_id].tasks.append(task.dict())
        
        # Queue for processing
        if session_id not in self.task_queue:
            self.task_queue[session_id] = []
        self.task_queue[session_id].append(task)
        
        # Publish to Redis for workers
        await self.redis_client.lpush(
            f"matrix:tasks:{task_type}",
            json.dumps(task.dict())
        )
        
        return task
    
    async def process_ocr_burst(self, session_id: str, image_paths: List[str]) -> Dict[str, Any]:
        """Process burst of OCR requests efficiently"""
        
        # Split into batches by provider capabilities
        batches = {
            "cloud": [],
            "local": []
        }
        
        # Prioritize based on image characteristics
        for path in image_paths:
            # Simple heuristic - use cloud for complex docs
            if "invoice" in path or "form" in path:
                batches["cloud"].append(path)
            else:
                batches["local"].append(path)
        
        results = {
            "cloud_results": [],
            "local_results": [],
            "total_processed": 0
        }
        
        # Process cloud batch
        if batches["cloud"]:
            cloud_results = await self.ocr_provider.process_batch(batches["cloud"])
            results["cloud_results"] = cloud_results
            results["total_processed"] += len(cloud_results)
        
        # Queue local processing
        for path in batches["local"]:
            task = await self.create_matrix_task(
                session_id=session_id,
                task_type="ocr",
                input_data={"image_path": path, "engine": "local"}
            )
            results["local_results"].append({"task_id": task.task_id, "status": "queued"})
        
        return results
    
    async def execute_brainstorm(self, 
                                 session_id: str,
                                 topic: str,
                                 participants: List[str]) -> Dict[str, Any]:
        """Execute collaborative brainstorming in matrix"""
        
        # Create parallel LLM tasks for different perspectives
        perspectives = [
            "technical", "creative", "critical", "practical", "innovative"
        ]
        
        tasks = []
        for perspective in perspectives:
            prompt = f"""
            Temat: {topic}
            Perspektywa: {perspective}
            
            Wygeneruj 5 pomysłów z tej perspektywy.
            """
            
            task = await self.create_matrix_task(
                session_id=session_id,
                task_type="llm",
                input_data={
                    "prompt": prompt,
                    "model": "llama2",
                    "perspective": perspective
                }
            )
            tasks.append(task)
        
        # Create aggregation task dependent on all perspectives
        aggregation_task = await self.create_matrix_task(
            session_id=session_id,
            task_type="llm",
            input_data={
                "prompt": f"Aggregate ideas for: {topic}",
                "model": "mistral",
                "action": "aggregate"
            },
            dependencies=[t.task_id for t in tasks]
        )
        
        return {
            "session_id": session_id,
            "perspective_tasks": [t.task_id for t in tasks],
            "aggregation_task": aggregation_task.task_id,
            "status": "processing"
        }
    
    async def get_session_status(self, session_id: str) -> Dict[str, Any]:
        """Get current status of session and all tasks"""
        
        if session_id not in self.sessions:
            return {"error": "Session not found"}
        
        session = self.sessions[session_id]
        
        # Get task statuses from Redis
        task_statuses = []
        for task_dict in session.tasks:
            task_id = task_dict.get("task_id")
            status = await self.redis_client.hget(f"task:{task_id}", "status")
            result = await self.redis_client.hget(f"task:{task_id}", "result")
            
            task_statuses.append({
                "task_id": task_id,
                "task_type": task_dict.get("task_type"),
                "status": status or "pending",
                "has_result": bool(result)
            })
        
        return {
            "session_id": session_id,
            "name": session.name,
            "participants": len(session.participants),
            "documents": len(session.documents),
            "tasks": {
                "total": len(session.tasks),
                "completed": sum(1 for t in task_statuses if t["status"] == "completed"),
                "in_progress": sum(1 for t in task_statuses if t["status"] == "processing"),
                "pending": sum(1 for t in task_statuses if t["status"] == "pending")
            },
            "task_details": task_statuses
        }

# FastAPI Application
app = FastAPI(title="Matrix Workspace API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

workspace = MatrixWorkspace()

@app.on_event("startup")
async def startup():
    await workspace.initialize()

@app.post("/session/create")
async def create_session(name: str, user_id: str = Depends(get_user_id)):
    session = await workspace.create_session(name, user_id)
    return {"session_id": session.session_id, "name": session.name}

@app.post("/session/{session_id}/documents")
async def add_documents(session_id: str, documents: List[str]):
    doc_ids = await workspace.add_document_batch(session_id, documents)
    return {"doc_ids": doc_ids, "count": len(doc_ids)}

@app.post("/session/{session_id}/ocr-burst")
async def ocr_burst(session_id: str, images: List[str]):
    results = await workspace.process_ocr_burst(session_id, images)
    return results

@app.post("/session/{session_id}/brainstorm")
async def brainstorm(session_id: str, topic: str, participants: List[str]):
    results = await workspace.execute_brainstorm(session_id, topic, participants)
    return results

@app.get("/session/{session_id}/status")
async def get_status(session_id: str):
    return await workspace.get_session_status(session_id)

@app.websocket("/ws/{session_id}")
async def websocket_endpoint(websocket: WebSocket, session_id: str):
    """WebSocket for real-time collaboration"""
    await websocket.accept()
    
    # Subscribe to session updates
    pubsub = workspace.redis_client.pubsub()
    await pubsub.subscribe(f"session:{session_id}:updates")
    
    try:
        while True:
            # Check for updates
            message = await pubsub.get_message(ignore_subscribe_messages=True)
            if message:
                await websocket.send_json(json.loads(message['data']))
            
            await asyncio.sleep(0.1)
    except:
        await websocket.close()

if __name__ == "__main__":
    print("""
    🔮 Matrix Workspace - Scalable Collaborative AI Environment
    
    Features:
    ✓ Docker-based scalability
    ✓ Cloud OCR (Google Vision, AWS Textract, OCR.space)
    ✓ Parallel task processing
    ✓ Collaborative brainstorming
    ✓ Stack Auth integration
    ✓ Real-time WebSocket updates
    
    Cloud OCR Quotas (Free):
    - OCR.space: 25,000/month
    - Google Vision: 1,000/month
    - AWS Textract: 1,000/month
    - Cloudmersive: 800/month
    
    Total: ~28,000 free OCR requests/month
    
    Start with: docker-compose -f docker-compose-matrix.yml up
    """)