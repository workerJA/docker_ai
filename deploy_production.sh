#!/bin/bash
# 🚀 PRODUCTION DEPLOYMENT - Full Stack Setup
# Automatyczne wdrożenie na najlepsze platformy

set -e

echo "🚀 MATRIX AI - Production Deployment"
echo "===================================="

# Colors
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
NC='\033[0m'

# Configuration
PROJECT_NAME="matrix-ai-prod"
REGION="us-central1"
CLUSTER_NAME="matrix-cluster"

# ============================================
# GOOGLE CLOUD SETUP (Main Infrastructure)
# ============================================

setup_gcp() {
    echo -e "${BLUE}Setting up Google Cloud Platform...${NC}"
    
    # Create project
    gcloud projects create ${PROJECT_NAME} --set-as-default 2>/dev/null || true
    
    # Enable APIs
    gcloud services enable \
        run.googleapis.com \
        cloudbuild.googleapis.com \
        container.googleapis.com \
        documentai.googleapis.com \
        vision.googleapis.com \
        translate.googleapis.com \
        storage.googleapis.com
    
    # Build and deploy main orchestrator
    cat > Dockerfile.gcp << 'EOF'
FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    tesseract-ocr \
    tesseract-ocr-pol \
    tesseract-ocr-eng \
    libgl1-mesa-glx \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender-dev \
    libgomp1 \
    wget \
    && rm -rf /var/lib/apt/lists/*

# Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Application code
COPY . .

EXPOSE 8080
CMD ["python", "app.py"]
EOF

    # Deploy to Cloud Run
    gcloud run deploy matrix-orchestrator \
        --source . \
        --platform managed \
        --region ${REGION} \
        --memory 2Gi \
        --cpu 2 \
        --timeout 300 \
        --max-instances 10 \
        --allow-unauthenticated \
        --set-env-vars "DATABASE_URL=${DATABASE_URL}"
    
    echo -e "${GREEN}✓ GCP Cloud Run deployed${NC}"
}

# ============================================
# HETZNER SETUP (Heavy Processing)
# ============================================

setup_hetzner() {
    echo -e "${BLUE}Setting up Hetzner Cloud Server...${NC}"
    
    # Create server with Docker
    cat > hetzner-setup.sh << 'EOF'
#!/bin/bash
# Run on Hetzner server

# Update system
apt-get update && apt-get upgrade -y

# Install Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sh get-docker.sh

# Install Docker Compose
curl -L "https://github.com/docker/compose/releases/download/v2.23.0/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
chmod +x /usr/local/bin/docker-compose

# Install NVIDIA Docker (if GPU server)
distribution=$(. /etc/os-release;echo $ID$VERSION_ID)
curl -s -L https://nvidia.github.io/nvidia-docker/gpgkey | apt-key add -
curl -s -L https://nvidia.github.io/nvidia-docker/$distribution/nvidia-docker.list | tee /etc/apt/sources.list.d/nvidia-docker.list
apt-get update && apt-get install -y nvidia-docker2
systemctl restart docker

# Setup OCR engines
apt-get install -y \
    tesseract-ocr-all \
    poppler-utils \
    imagemagick

# Clone repository
git clone https://github.com/workerJA/docker_ai.git /opt/matrix
cd /opt/matrix

# Start services
docker-compose -f docker-compose-heavy.yml up -d
EOF

    echo -e "${GREEN}✓ Hetzner setup script created${NC}"
}

# ============================================
# KUBERNETES SETUP (Optional - for scale)
# ============================================

setup_kubernetes() {
    echo -e "${BLUE}Setting up Kubernetes cluster...${NC}"
    
    # Create GKE cluster
    gcloud container clusters create ${CLUSTER_NAME} \
        --zone ${REGION}-a \
        --num-nodes 3 \
        --machine-type n2-standard-4 \
        --enable-autoscaling \
        --min-nodes 2 \
        --max-nodes 10 \
        --enable-autorepair \
        --enable-autoupgrade
    
    # Get credentials
    gcloud container clusters get-credentials ${CLUSTER_NAME} --zone ${REGION}-a
    
    # Deploy application
    cat > k8s-deployment.yaml << 'EOF'
apiVersion: apps/v1
kind: Deployment
metadata:
  name: matrix-orchestrator
spec:
  replicas: 3
  selector:
    matchLabels:
      app: matrix
  template:
    metadata:
      labels:
        app: matrix
    spec:
      containers:
      - name: orchestrator
        image: gcr.io/PROJECT_ID/matrix-orchestrator:latest
        ports:
        - containerPort: 8080
        env:
        - name: DATABASE_URL
          valueFrom:
            secretKeyRef:
              name: matrix-secrets
              key: database-url
        resources:
          requests:
            memory: "1Gi"
            cpu: "500m"
          limits:
            memory: "2Gi"
            cpu: "1000m"
---
apiVersion: v1
kind: Service
metadata:
  name: matrix-service
spec:
  type: LoadBalancer
  selector:
    app: matrix
  ports:
  - port: 80
    targetPort: 8080
---
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: matrix-hpa
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: matrix-orchestrator
  minReplicas: 2
  maxReplicas: 10
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 70
EOF

    # Apply configuration
    kubectl apply -f k8s-deployment.yaml
    
    echo -e "${GREEN}✓ Kubernetes cluster deployed${NC}"
}

# ============================================
# CLOUDFLARE SETUP (CDN & Protection)
# ============================================

setup_cloudflare() {
    echo -e "${BLUE}Setting up Cloudflare...${NC}"
    
    cat > cloudflare-worker.js << 'EOF'
// Cloudflare Worker for caching and rate limiting

addEventListener('fetch', event => {
  event.respondWith(handleRequest(event.request))
})

async function handleRequest(request) {
  const cache = caches.default
  
  // Check cache
  let response = await cache.match(request)
  
  if (!response) {
    // Forward to origin
    response = await fetch(request)
    
    // Cache successful responses
    if (response.status === 200) {
      const headers = new Headers(response.headers)
      headers.set('Cache-Control', 'public, max-age=300')
      
      response = new Response(response.body, {
        status: response.status,
        statusText: response.statusText,
        headers: headers
      })
      
      event.waitUntil(cache.put(request, response.clone()))
    }
  }
  
  return response
}
EOF

    echo -e "${GREEN}✓ Cloudflare Worker created${NC}"
}

# ============================================
# MONITORING SETUP
# ============================================

setup_monitoring() {
    echo -e "${BLUE}Setting up monitoring...${NC}"
    
    # Deploy Grafana Cloud Agent
    cat > grafana-agent.yaml << 'EOF'
server:
  log_level: info
  
metrics:
  wal_directory: /tmp/wal
  global:
    scrape_interval: 15s
    remote_write:
    - url: https://prometheus-blocks-prod-us-central1.grafana.net/api/prom/push
      basic_auth:
        username: YOUR_METRICS_USER
        password: YOUR_METRICS_KEY
        
logs:
  configs:
  - name: default
    clients:
    - url: https://logs-prod-us-central1.grafana.net/loki/api/v1/push
      basic_auth:
        username: YOUR_LOGS_USER
        password: YOUR_LOGS_KEY
    positions:
      filename: /tmp/positions.yaml
    target_config:
      sync_period: 10s
    scrape_configs:
    - job_name: system
      static_configs:
      - targets: [localhost]
        labels:
          job: matrix-ai
          __path__: /var/log/*.log
EOF

    echo -e "${GREEN}✓ Monitoring configured${NC}"
}

# ============================================
# DATABASE OPTIMIZATION
# ============================================

optimize_neon() {
    echo -e "${BLUE}Optimizing Neon Database...${NC}"
    
    cat > neon_optimize.sql << 'EOF'
-- Enable extensions
CREATE EXTENSION IF NOT EXISTS pg_stat_statements;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE EXTENSION IF NOT EXISTS btree_gin;
CREATE EXTENSION IF NOT EXISTS unaccent;

-- Optimize tables
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_task_queue_composite 
ON task_queue(status, priority DESC, created_at ASC) 
WHERE status = 'pending';

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_workers_heartbeat 
ON workers(last_heartbeat DESC) 
WHERE status = 'online';

-- Partitioning for large tables
CREATE TABLE IF NOT EXISTS task_queue_archive 
PARTITION OF task_queue 
FOR VALUES IN ('completed', 'failed');

-- Autovacuum settings
ALTER TABLE task_queue SET (autovacuum_vacuum_scale_factor = 0.1);
ALTER TABLE workers SET (autovacuum_analyze_scale_factor = 0.05);

-- Connection pooling config
ALTER SYSTEM SET max_connections = 200;
ALTER SYSTEM SET shared_buffers = '256MB';
ALTER SYSTEM SET effective_cache_size = '1GB';
EOF

    echo -e "${GREEN}✓ Neon optimization script created${NC}"
}

# ============================================
# MAIN DEPLOYMENT
# ============================================

main() {
    echo -e "${YELLOW}Starting full production deployment...${NC}"
    
    # Check prerequisites
    command -v gcloud >/dev/null 2>&1 || { 
        echo "Installing gcloud CLI..."
        curl https://sdk.cloud.google.com | bash
        exec -l $SHELL
    }
    
    # Get configuration
    read -p "Enter your Neon DATABASE_URL: " DATABASE_URL
    export DATABASE_URL
    
    # Deploy components
    setup_gcp
    setup_hetzner
    optimize_neon
    setup_cloudflare
    setup_monitoring
    
    # Optional Kubernetes
    read -p "Deploy Kubernetes cluster? (y/n): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        setup_kubernetes
    fi
    
    echo -e "${GREEN}================================${NC}"
    echo -e "${GREEN}✅ DEPLOYMENT COMPLETE!${NC}"
    echo -e "${GREEN}================================${NC}"
    
    echo -e "\n${YELLOW}Access Points:${NC}"
    echo "• Main API: https://matrix-orchestrator-xxxxx.run.app"
    echo "• Monitoring: https://grafana.com/your-dashboard"
    echo "• Database: Neon Console"
    
    echo -e "\n${YELLOW}Next Steps:${NC}"
    echo "1. SSH to Hetzner server and run: bash hetzner-setup.sh"
    echo "2. Configure DNS in Cloudflare"
    echo "3. Set up monitoring alerts"
    echo "4. Test with: python local_worker.py"
}

# Run main
main "$@"