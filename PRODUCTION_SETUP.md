# 🚀 PRODUCTION SETUP - Docker Hosting & Neon Configuration

## ✅ NAJLEPSZE OPCJE DOCKER HOSTING (jak Azure Foundry)

### 1. **Railway.app** ⭐ NAJLEPSZE
- **$5 credit free** (bez karty)
- Docker Compose support
- Auto-deploy z GitHub
- GPU instances dostępne
- PostgreSQL + Redis included
- WebSockets support
```bash
# Deploy jedną komendą
railway up
```

### 2. **Render.com** ⭐ POLECAM
- **Free tier** (750h/miesiąc)
- Docker native
- Auto-scaling
- PostgreSQL free
- Background workers
```yaml
# render.yaml
services:
  - type: web
    name: matrix-orchestrator
    env: docker
    dockerfilePath: ./Dockerfile
```

### 3. **Fly.io** 
- **$5 free credit**
- Global deployment
- GPU support ($$$)
- Persistent volumes
- Built-in Redis
```bash
fly launch
fly postgres create
fly deploy
```

### 4. **Google Cloud Run**
- **$300 free credit** (3 miesiące)
- Serverless containers
- Auto-scaling 0-1000
- GPU support (T4/V100)
```bash
gcloud run deploy matrix --source .
```

### 5. **DigitalOcean App Platform**
- **$200 credit** (60 dni)
- Managed Kubernetes
- App Platform (prostsze)
```bash
doctl apps create --spec app.yaml
```

## 📊 NEON DATABASE - Co dodać

### Rozszerzenia do włączenia:
```sql
-- Włącz w Neon SQL Editor
CREATE EXTENSION IF NOT EXISTS vector;        -- Wektory (już masz)
CREATE EXTENSION IF NOT EXISTS pg_trgm;       -- Fuzzy search
CREATE EXTENSION IF NOT EXISTS unaccent;      -- Polskie znaki
CREATE EXTENSION IF NOT EXISTS pg_stat_statements; -- Monitoring
CREATE EXTENSION IF NOT EXISTS btree_gin;     -- Faster indexes
CREATE EXTENSION IF NOT EXISTS pg_cron;       -- Scheduled jobs

-- Branching dla testów
-- Neon umożliwia tworzenie branchy bazy (jak git!)
```

### Neon Features:
- **Branching** - testuj bez ryzyka
- **Auto-suspend** - 0$ gdy nieaktywne  
- **Point-in-time recovery** - cofnij zmiany
- **Connection pooling** - wbudowane
- **Serverless driver** - dla edge functions

## 🔧 KOMPONENTY PRODUKCYJNE

### 1. Local Client Loop
```python
# local_client.py
import asyncio
from typing import Dict, Any

class LocalWorker:
    def __init__(self, worker_id: str, neon_url: str):
        self.worker_id = worker_id
        self.neon_url = neon_url
        self.running = True
    
    async def main_loop(self):
        """Główna pętla workera"""
        while self.running:
            # 1. Pobierz zadanie z Neon
            task = await self.fetch_task()
            
            # 2. Wykonaj lokalnie
            if task:
                result = await self.process_task(task)
                
                # 3. Wyślij wynik do Neon
                await self.upload_result(result)
            
            await asyncio.sleep(1)
    
    async def fetch_task(self):
        """Pobierz zadanie z kolejki Neon"""
        # SELECT * FROM task_queue 
        # WHERE status = 'pending' AND worker_id IS NULL
        # ORDER BY priority DESC, created_at ASC
        # LIMIT 1 FOR UPDATE SKIP LOCKED
        pass
    
    async def process_task(self, task: Dict[str, Any]):
        """Przetwórz zadanie lokalnie"""
        task_type = task['type']
        
        if task_type == 'ocr':
            return await self.run_ocr(task)
        elif task_type == 'llm':
            return await self.run_llm(task)
        elif task_type == 'analysis':
            return await self.run_analysis(task)
    
    async def upload_result(self, result: Dict[str, Any]):
        """Wyślij wynik do Neon"""
        # UPDATE task_queue SET 
        # result = %s, status = 'completed', completed_at = NOW()
        # WHERE task_id = %s
        pass
```

### 2. Multi-Agent System
```python
# agents_config.py
AGENT_SPECIALIZATIONS = {
    "ocr_specialist": {
        "tools": ["tesseract", "easyocr", "paddleocr"],
        "priority": "documents",
        "gpu": False
    },
    "code_optimizer": {
        "tools": ["blackbox", "codeium", "tabnine"],
        "priority": "code_analysis",
        "gpu": False
    },
    "llm_analyst": {
        "tools": ["ollama", "llama.cpp", "mistral"],
        "priority": "text_generation",
        "gpu": True
    },
    "vector_engineer": {
        "tools": ["sentence-transformers", "faiss", "qdrant"],
        "priority": "embeddings",
        "gpu": True
    },
    "data_processor": {
        "tools": ["pandas", "polars", "duckdb"],
        "priority": "etl",
        "gpu": False
    }
}

class AgentOrchestrator:
    def assign_task(self, task):
        """Przydziel zadanie najlepszemu agentowi"""
        best_agent = None
        best_score = 0
        
        for agent_id, spec in AGENT_SPECIALIZATIONS.items():
            score = self.calculate_match_score(task, spec)
            if score > best_score:
                best_score = score
                best_agent = agent_id
        
        return best_agent
```

### 3. Tesseract Server Edition
```dockerfile
# Dockerfile.tesseract-server
FROM ubuntu:22.04

# Tesseract 5.x z wszystkimi językami
RUN apt-get update && apt-get install -y \
    tesseract-ocr \
    tesseract-ocr-all \
    libtesseract-dev \
    libleptonica-dev \
    python3-pip

# Tesseract API server
RUN pip3 install tesseract-server pytesseract flask

# Custom training data
COPY ./tessdata /usr/share/tesseract-ocr/5/tessdata/

EXPOSE 5000
CMD ["python3", "-m", "tesseract_server"]
```

### 4. Production Config
```yaml
# production.yaml
version: '3.9'

services:
  # GŁÓWNY ORCHESTRATOR
  orchestrator:
    image: ghcr.io/yourusername/matrix-orchestrator:latest
    environment:
      DATABASE_URL: ${NEON_URL}
      REDIS_URL: redis://redis:6379
      MODE: production
    deploy:
      replicas: 2
      restart_policy:
        condition: any
        delay: 5s
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8001/health"]
      interval: 30s
  
  # OCR CLUSTER
  ocr-tesseract:
    image: tesseract-server:5.5
    deploy:
      replicas: 3
    volumes:
      - ./input:/input
      - ./output:/output
  
  # LLM CLUSTER  
  llm-mistral:
    image: ollama/ollama:latest
    command: ollama run mistral
    deploy:
      replicas: 2
      resources:
        reservations:
          devices:
            - capabilities: [gpu]
  
  # CACHE
  redis:
    image: redis:7-alpine
    command: redis-server --maxmemory 512mb --maxmemory-policy allkeys-lru
  
  # MONITORING
  prometheus:
    image: prom/prometheus
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml
```

## 🔥 INTEGRACJE DO TESTOWANIA

### 1. **Make.com (dawniej Integromat)**
- Darmowy tier
- Webhooks do Neon
- 1000 operations/month

### 2. **n8n** (self-hosted Zapier)
```bash
docker run -it --rm \
  --name n8n \
  -p 5678:5678 \
  -v ~/.n8n:/home/node/.n8n \
  n8nio/n8n
```

### 3. **Windmill** (open-source)
- Python/TypeScript scripts
- REST API
- Workflow automation

### 4. **Langflow** (LLM workflows)
```bash
pip install langflow
langflow run
```

## 📦 GOTOWE ROZWIĄZANIA NA JUŻ

### Docker Compose - COPY & PASTE
```bash
# 1. Clone
git clone https://github.com/workerJA/docker_ai.git

# 2. Env setup
cat > .env << EOF
NEON_DATABASE_URL=postgresql://neondb_owner:npg_Uy9Kwf7juJsi@ep-super-band-ada7zgr3-pooler.c-2.us-east-1.aws.neon.tech/neondb?sslmode=require
REDIS_URL=redis://localhost:6379
OCR_ENGINE=tesseract
LLM_MODEL=mistral
EOF

# 3. Deploy to Railway
railway login
railway init
railway up

# LUB Deploy to Render
render create
render deploy
```

### Quick Test Loop
```python
# test_loop.py - Uruchom lokalnie
import requests
import time

# Test OCR
with open('test.jpg', 'rb') as f:
    response = requests.post(
        'https://your-app.railway.app/ocr',
        files={'file': f}
    )
    print(response.json())

# Test LLM
response = requests.post(
    'https://your-app.railway.app/llm',
    json={'prompt': 'Test prompt', 'model': 'mistral'}
)
print(response.json())
```

## ⚡ KRYTYCZNE - CO MUSI DZIAŁAĆ

1. **Neon** - connection pooling ON
2. **Redis** - dla cache (lub KeyDB)
3. **Tesseract 5.x** - nie 4.x!
4. **Health checks** - każdy service
5. **Retry logic** - przy failover
6. **Monitoring** - Prometheus/Grafana

## 🎯 REKOMENDACJA

**Railway.app + Neon + Redis**
- Najłatwiejsze
- Najtańsze ($5-10/msc)
- GPU opcjonalnie
- Auto-deploy z GitHub
- WebSockets działają

Alternatywa: **Render.com** (free tier dłuższy)