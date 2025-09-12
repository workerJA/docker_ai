#!/bin/bash
# Docker Swarm deployment script for Matrix Workspace

echo "🚀 Matrix Workspace - Docker Swarm Deployment"
echo "============================================="

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Check if running as swarm manager
check_swarm_status() {
    if ! docker info | grep -q "Swarm: active"; then
        echo -e "${YELLOW}Swarm not initialized. Initializing...${NC}"
        docker swarm init --advertise-addr $(hostname -I | awk '{print $1}')
    else
        echo -e "${GREEN}✓ Swarm is active${NC}"
    fi
}

# Create overlay network for swarm
create_network() {
    if ! docker network ls | grep -q "matrix-overlay"; then
        echo "Creating overlay network..."
        docker network create --driver overlay --attachable matrix-overlay
    else
        echo -e "${GREEN}✓ Overlay network exists${NC}"
    fi
}

# Deploy stack
deploy_stack() {
    echo "Deploying Matrix stack..."
    
    # Convert docker-compose to stack-compatible format
    cat > docker-stack.yml << 'EOF'
version: '3.8'

services:
  redis:
    image: redis:7-alpine
    networks:
      - matrix-overlay
    deploy:
      replicas: 1
      placement:
        constraints:
          - node.role == manager
      restart_policy:
        condition: on-failure
        delay: 5s
        max_attempts: 3

  postgres-vector:
    image: pgvector/pgvector:pg16
    environment:
      POSTGRES_DB: matrix_db
      POSTGRES_USER: matrix_user
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:-matrix_pass}
    networks:
      - matrix-overlay
    volumes:
      - postgres-data:/var/lib/postgresql/data
    deploy:
      replicas: 1
      placement:
        constraints:
          - node.role == manager

  qdrant:
    image: qdrant/qdrant
    networks:
      - matrix-overlay
    volumes:
      - qdrant-data:/qdrant/storage
    deploy:
      replicas: 1
      resources:
        limits:
          cpus: '2'
          memory: 2G

  orchestrator:
    image: matrix-orchestrator:latest
    environment:
      DATABASE_URL: ${DATABASE_URL}
      REDIS_URL: redis://redis:6379
      VECTOR_DB_HOST: qdrant
      NODE_TYPE: orchestrator
    networks:
      - matrix-overlay
    ports:
      - target: 8001
        published: 8001
        mode: ingress
    deploy:
      replicas: 2
      update_config:
        parallelism: 1
        delay: 10s
      restart_policy:
        condition: on-failure

  ocr-worker:
    image: matrix-ocr:latest
    environment:
      REDIS_URL: redis://redis:6379
      OCR_ENGINE: multi
    networks:
      - matrix-overlay
    deploy:
      replicas: 3
      placement:
        preferences:
          - spread: node.id
      resources:
        limits:
          cpus: '1'
          memory: 1G

  llm-worker:
    image: ollama/ollama:latest
    environment:
      OLLAMA_HOST: 0.0.0.0
    networks:
      - matrix-overlay
    volumes:
      - ollama-data:/root/.ollama
    deploy:
      replicas: 2
      placement:
        constraints:
          - node.labels.gpu == true
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]

  workspace-ui:
    image: matrix-workspace:latest
    environment:
      NEXT_PUBLIC_API_URL: http://orchestrator:8001
      STACK_PROJECT_ID: ${STACK_PROJECT_ID}
    networks:
      - matrix-overlay
    ports:
      - target: 3000
        published: 3000
        mode: ingress
    deploy:
      replicas: 2
      update_config:
        parallelism: 1
        delay: 10s

  nginx:
    image: nginx:alpine
    networks:
      - matrix-overlay
    ports:
      - target: 80
        published: 80
        mode: ingress
      - target: 443
        published: 443
        mode: ingress
    configs:
      - source: nginx_config
        target: /etc/nginx/nginx.conf
    deploy:
      replicas: 2
      placement:
        preferences:
          - spread: node.id

networks:
  matrix-overlay:
    external: true

volumes:
  postgres-data:
    driver: local
  qdrant-data:
    driver: local
  ollama-data:
    driver: local

configs:
  nginx_config:
    file: ./nginx/nginx.conf
EOF

    # Deploy the stack
    docker stack deploy -c docker-stack.yml matrix
    
    echo -e "${GREEN}✓ Stack deployed${NC}"
}

# Add worker nodes
add_worker() {
    echo "To add a worker node, run this command on the worker machine:"
    TOKEN=$(docker swarm join-token worker -q)
    MANAGER_IP=$(hostname -I | awk '{print $1}')
    echo -e "${YELLOW}docker swarm join --token $TOKEN $MANAGER_IP:2377${NC}"
}

# Label nodes for GPU support
label_gpu_nodes() {
    echo "Labeling nodes with GPU..."
    
    # Get node ID with GPU
    NODE_ID=$(docker node ls --format "{{.ID}}" | head -1)
    
    # Check if node has GPU
    if nvidia-smi &> /dev/null; then
        docker node update --label-add gpu=true $NODE_ID
        echo -e "${GREEN}✓ Node $NODE_ID labeled with GPU support${NC}"
    fi
}

# Monitor deployment
monitor_deployment() {
    echo "Monitoring deployment status..."
    
    # Wait for services to be ready
    sleep 5
    
    echo -e "\n${YELLOW}Service Status:${NC}"
    docker service ls --filter label=com.docker.stack.namespace=matrix
    
    echo -e "\n${YELLOW}Service Details:${NC}"
    docker stack ps matrix --no-trunc
    
    echo -e "\n${YELLOW}To view logs:${NC}"
    echo "docker service logs -f matrix_orchestrator"
    echo "docker service logs -f matrix_workspace-ui"
}

# Scale services
scale_services() {
    echo "Scaling services for production..."
    
    docker service scale matrix_ocr-worker=5
    docker service scale matrix_llm-worker=3
    docker service scale matrix_orchestrator=3
    
    echo -e "${GREEN}✓ Services scaled${NC}"
}

# Main deployment flow
main() {
    echo "Starting Matrix Workspace Swarm Deployment..."
    
    check_swarm_status
    create_network
    
    # Build images if needed
    if [[ "$1" == "--build" ]]; then
        echo "Building Docker images..."
        docker build -t matrix-orchestrator:latest -f Dockerfile.orchestrator .
        docker build -t matrix-ocr:latest -f Dockerfile.ocr .
        docker build -t matrix-workspace:latest -f Dockerfile.workspace .
    fi
    
    deploy_stack
    label_gpu_nodes
    
    if [[ "$2" == "--scale" ]]; then
        scale_services
    fi
    
    monitor_deployment
    
    echo -e "\n${GREEN}✅ Deployment complete!${NC}"
    echo -e "Access workspace at: ${YELLOW}http://localhost:3000${NC}"
    echo -e "API available at: ${YELLOW}http://localhost:8001${NC}"
    
    echo -e "\n${YELLOW}Useful commands:${NC}"
    echo "• Add worker: $0 --add-worker"
    echo "• Scale services: docker service scale matrix_<service>=<replicas>"
    echo "• View logs: docker service logs -f matrix_<service>"
    echo "• Remove stack: docker stack rm matrix"
}

# Handle command line arguments
case "$1" in
    --add-worker)
        add_worker
        ;;
    --scale)
        scale_services
        ;;
    --monitor)
        monitor_deployment
        ;;
    *)
        main $@
        ;;
esac