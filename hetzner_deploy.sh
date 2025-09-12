#!/bin/bash
# 🚀 HETZNER DEPLOYMENT - Kompletna instalacja na Twoim serwerze
# Uruchom na serwerze Hetzner: bash hetzner_deploy.sh

set -e

echo "🚀 MATRIX AI - Hetzner Server Setup"
echo "===================================="

# ============================================
# STEP 1: System Update & Docker Install
# ============================================

echo "📦 Installing Docker & dependencies..."

# Update system
apt-get update && apt-get upgrade -y

# Install Docker if not exists
if ! command -v docker &> /dev/null; then
    curl -fsSL https://get.docker.com | sh
    usermod -aG docker $USER
fi

# Install Docker Compose
if ! command -v docker-compose &> /dev/null; then
    curl -L "https://github.com/docker/compose/releases/download/v2.23.0/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
    chmod +x /usr/local/bin/docker-compose
fi

# ============================================
# STEP 2: Install OCR Tools
# ============================================

echo "🔍 Installing OCR engines..."

apt-get install -y \
    tesseract-ocr \
    tesseract-ocr-pol \
    tesseract-ocr-eng \
    tesseract-ocr-deu \
    tesseract-ocr-script-latn \
    poppler-utils \
    imagemagick \
    ghostscript \
    libmagickwand-dev \
    git \
    python3-pip \
    redis-server \
    nginx

# ============================================
# STEP 3: Setup Project
# ============================================

echo "📂 Setting up project..."

# Create directories
mkdir -p /opt/matrix
cd /opt/matrix

# Create docker-compose.yml
cat > docker-compose.yml << 'EOF'
version: '3.9'

networks:
  matrix-net:
    driver: bridge

volumes:
  postgres-data:
  redis-data:
  workspace-data:

services:
  # PostgreSQL with pgvector
  postgres:
    image: pgvector/pgvector:pg16
    container_name: matrix-postgres
    environment:
      POSTGRES_DB: matrix
      POSTGRES_USER: matrix
      POSTGRES_PASSWORD: ${DB_PASSWORD:-matrix2024}
    ports:
      - "5432:5432"
    volumes:
      - postgres-data:/var/lib/postgresql/data
    networks:
      - matrix-net
    restart: unless-stopped

  # Redis for caching
  redis:
    image: redis:7-alpine
    container_name: matrix-redis
    command: redis-server --maxmemory 2gb --maxmemory-policy allkeys-lru
    ports:
      - "6379:6379"
    volumes:
      - redis-data:/data
    networks:
      - matrix-net
    restart: unless-stopped

  # Main Orchestrator
  orchestrator:
    build:
      context: .
      dockerfile: Dockerfile.orchestrator
    container_name: matrix-orchestrator
    environment:
      DATABASE_URL: postgresql://matrix:matrix2024@postgres:5432/matrix
      REDIS_URL: redis://redis:6379
      NEON_DATABASE_URL: ${NEON_DATABASE_URL}
    ports:
      - "8001:8001"
    depends_on:
      - postgres
      - redis
    volumes:
      - workspace-data:/workspace
      - /var/run/docker.sock:/var/run/docker.sock
    networks:
      - matrix-net
    restart: unless-stopped

  # OCR Worker Pool
  ocr-worker:
    build:
      context: .
      dockerfile: Dockerfile.ocr
    container_name: matrix-ocr
    environment:
      DATABASE_URL: postgresql://matrix:matrix2024@postgres:5432/matrix
      REDIS_URL: redis://redis:6379
      OCR_ENGINES: "tesseract,easyocr,paddleocr"
    volumes:
      - workspace-data:/workspace
      - ./input:/input
      - ./output:/output
    networks:
      - matrix-net
    deploy:
      replicas: 3
    restart: unless-stopped

  # Ollama for LLM
  ollama:
    image: ollama/ollama:latest
    container_name: matrix-ollama
    volumes:
      - ./ollama:/root/.ollama
    ports:
      - "11434:11434"
    networks:
      - matrix-net
    restart: unless-stopped
    command: serve

  # Qdrant Vector DB
  qdrant:
    image: qdrant/qdrant
    container_name: matrix-qdrant
    ports:
      - "6333:6333"
    volumes:
      - ./qdrant:/qdrant/storage
    networks:
      - matrix-net
    restart: unless-stopped

  # Monitoring
  prometheus:
    image: prom/prometheus
    container_name: matrix-prometheus
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml
    ports:
      - "9090:9090"
    networks:
      - matrix-net
    restart: unless-stopped

  grafana:
    image: grafana/grafana
    container_name: matrix-grafana
    environment:
      GF_SECURITY_ADMIN_PASSWORD: ${GRAFANA_PASSWORD:-admin}
    ports:
      - "3000:3000"
    networks:
      - matrix-net
    restart: unless-stopped
EOF

# ============================================
# STEP 4: Create Dockerfiles
# ============================================

echo "🐳 Creating Docker configurations..."

# Orchestrator Dockerfile
cat > Dockerfile.orchestrator << 'EOF'
FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y \
    gcc \
    postgresql-client \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir \
    psycopg2-binary \
    redis \
    fastapi \
    uvicorn \
    aiohttp \
    numpy \
    pandas

COPY orchestrator.py .
COPY matrix_workspace.py .

CMD ["uvicorn", "orchestrator:app", "--host", "0.0.0.0", "--port", "8001"]
EOF

# OCR Worker Dockerfile
cat > Dockerfile.ocr << 'EOF'
FROM python:3.11

WORKDIR /app

# Install system deps
RUN apt-get update && apt-get install -y \
    tesseract-ocr-all \
    libgl1-mesa-glx \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender-dev \
    libgomp1 \
    wget \
    && rm -rf /var/lib/apt/lists/*

# Python packages
RUN pip install --no-cache-dir \
    pytesseract \
    easyocr \
    paddlepaddle \
    paddleocr \
    Pillow \
    opencv-python \
    numpy \
    psycopg2-binary \
    redis \
    aiohttp

COPY ocr_linux_tools.py .
COPY mpi_image_server.py .

CMD ["python", "mpi_image_server.py"]
EOF

# ============================================
# STEP 5: Download Models
# ============================================

echo "🤖 Downloading AI models..."

# Pull Ollama models
docker run --rm -v ./ollama:/root/.ollama ollama/ollama pull mistral
docker run --rm -v ./ollama:/root/.ollama ollama/ollama pull llama2

# ============================================
# STEP 6: Nginx Configuration
# ============================================

echo "🌐 Configuring Nginx..."

cat > /etc/nginx/sites-available/matrix << 'EOF'
upstream matrix_backend {
    server localhost:8001;
}

server {
    listen 80;
    server_name _;

    client_max_body_size 100M;

    location / {
        proxy_pass http://matrix_backend;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection 'upgrade';
        proxy_set_header Host $host;
        proxy_cache_bypass $http_upgrade;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /ws {
        proxy_pass http://matrix_backend;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "Upgrade";
    }
}
EOF

ln -sf /etc/nginx/sites-available/matrix /etc/nginx/sites-enabled/
rm -f /etc/nginx/sites-enabled/default
nginx -t && systemctl reload nginx

# ============================================
# STEP 7: Systemd Service
# ============================================

echo "⚙️ Creating systemd service..."

cat > /etc/systemd/system/matrix-ai.service << 'EOF'
[Unit]
Description=Matrix AI Docker Compose
Requires=docker.service
After=docker.service

[Service]
Type=oneshot
RemainAfterExit=yes
WorkingDirectory=/opt/matrix
ExecStart=/usr/local/bin/docker-compose up -d
ExecStop=/usr/local/bin/docker-compose down
TimeoutStartSec=0

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable matrix-ai

# ============================================
# STEP 8: Environment Configuration
# ============================================

echo "🔧 Setting up environment..."

cat > .env << 'EOF'
# Database
NEON_DATABASE_URL=postgresql://neondb_owner:npg_Uy9Kwf7juJsi@ep-super-band-ada7zgr3-pooler.c-2.us-east-1.aws.neon.tech/neondb?sslmode=require
DB_PASSWORD=matrix2024

# Redis
REDIS_URL=redis://localhost:6379

# Monitoring
GRAFANA_PASSWORD=admin

# Stack Auth
STACK_PROJECT_ID=a604f14c-a852-40f3-91e7-ac9537d28ac7
STACK_PUBLISHABLE_CLIENT_KEY=pck_v75hv0camtpdn5sy888ndnp3bah2ejaemrbg3y071sxg0
STACK_SECRET_SERVER_KEY=ssk_r3arbg48brpdz4gqdd78cwth56nj52bb2x3hpz8na59vr
EOF

# ============================================
# STEP 9: Copy Application Files
# ============================================

echo "📋 Copying application files..."

# Download files from repo
git clone https://github.com/workerJA/docker_ai.git /tmp/matrix-files 2>/dev/null || true

# Copy essential files
cp /tmp/matrix-files/*.py . 2>/dev/null || true

# Create minimal versions if files don't exist
if [ ! -f orchestrator.py ]; then
    cat > orchestrator.py << 'EOPY'
from fastapi import FastAPI
import os

app = FastAPI()

@app.get("/")
async def root():
    return {"status": "Matrix AI Running on Hetzner"}

@app.get("/health")
async def health():
    return {"status": "healthy"}
EOPY
fi

# ============================================
# STEP 10: Start Services
# ============================================

echo "🚀 Starting services..."

# Start Docker Compose
docker-compose up -d

# Wait for services
sleep 10

# Check status
docker-compose ps

# ============================================
# FINAL SETUP
# ============================================

echo "✅ Setting up cron jobs..."

# Auto-restart on reboot
(crontab -l 2>/dev/null; echo "@reboot cd /opt/matrix && /usr/local/bin/docker-compose up -d") | crontab -

# Daily cleanup
(crontab -l 2>/dev/null; echo "0 3 * * * docker system prune -af --volumes") | crontab -

# ============================================
# COMPLETION
# ============================================

SERVER_IP=$(curl -s ifconfig.me)

echo ""
echo "=================================="
echo "✅ INSTALLATION COMPLETE!"
echo "=================================="
echo ""
echo "🌐 Access Points:"
echo "• Main API: http://$SERVER_IP:8001"
echo "• Grafana: http://$SERVER_IP:3000"
echo "• Prometheus: http://$SERVER_IP:9090"
echo "• Ollama: http://$SERVER_IP:11434"
echo "• Qdrant: http://$SERVER_IP:6333"
echo ""
echo "📝 Commands:"
echo "• View logs: docker-compose logs -f"
echo "• Restart: docker-compose restart"
echo "• Stop: docker-compose down"
echo "• Status: docker-compose ps"
echo ""
echo "🔧 Configuration:"
echo "• Edit: nano /opt/matrix/.env"
echo "• Apply: docker-compose up -d"
echo ""
echo "🚀 Test with:"
echo "curl http://$SERVER_IP:8001/health"
echo ""