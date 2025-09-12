#!/bin/bash

# Docker AI Production Deployment
# For local GTX 960 and Hetzner server

echo "🚀 Docker AI Deployment Script"
echo "================================"

# Check if Docker is running
if ! docker info > /dev/null 2>&1; then
    echo "❌ Docker is not running. Starting Docker..."
    sudo systemctl start docker
    sleep 5
fi

# Environment variables
export DATABASE_URL="postgresql://neondb_owner:npg_Uy9Kwf7juJsi@ep-super-band-ada7zgr3-pooler.c-2.us-east-1.aws.neon.tech/neondb?sslmode=require"
export WORKER_ID="local_gtx960_$(hostname)"

# Build Docker image
echo "\n🔨 Building Docker image..."
docker build -t docker-ai:production .

# Stop existing containers
echo "\n🛑 Stopping existing containers..."
docker-compose down 2>/dev/null || true

# Start services
echo "\n▶️ Starting services..."
docker-compose up -d

# Check status
echo "\n📊 Service Status:"
docker-compose ps

# Show logs
echo "\n📝 Recent logs:"
docker-compose logs --tail=20

# Health check
echo "\n🎯 Testing API endpoint..."
sleep 5
curl -s http://localhost:8000/health || echo "⚠️ API not responding yet"

echo "\n✅ Deployment complete!"
echo "\nAccess points:"
echo "  🌐 API: http://localhost:8000"
echo "  📊 Docs: http://localhost:8000/docs"
echo "  📓 Jupyter: http://localhost:8888"
echo "\nUseful commands:"
echo "  docker-compose logs -f        # View logs"
echo "  docker-compose restart        # Restart services"
echo "  docker-compose down           # Stop services"
echo "  docker exec -it docker_ai-app-1 bash  # Enter container"
