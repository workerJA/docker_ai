#!/bin/bash
# DEPLOY PRODUCTION - Wdrożenie produkcyjne
# Kompletny deployment wszystkich modułów

set -e

echo "╔══════════════════════════════════════════════════════╗"
echo "║     WDROŻENIE PRODUKCYJNE                           ║"
echo "║     Portable AI Services Deployment                 ║"
echo "╚══════════════════════════════════════════════════════╝"

# Kolory
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

BASE_DIR="/home/workerai-ii/Pulpit/docker ai/docker_ai"

# Sprawdź czy build_portable.sh istnieje
if [ ! -f "$BASE_DIR/build_portable.sh" ]; then
    echo -e "${RED}❌ Brak skryptu build_portable.sh${NC}"
    exit 1
fi

# Krok 1: Buduj portable
echo -e "\n${BLUE}📦 KROK 1: Budowanie modułów portable${NC}"
echo "========================================="
cd "$BASE_DIR"
bash build_portable.sh

# Krok 2: Weryfikuj strukturę
echo -e "\n${BLUE}🔍 KROK 2: Weryfikacja struktury${NC}"
echo "========================================="
REQUIRED_DIRS=(
    "portable/arkusz_processor"
    "portable/regex_engine"
    "portable/ai_chat"
    "portable/gemini_service"
    "portable/openai_service"
    "portable/database_manager"
    "portable/production"
)

for dir in "${REQUIRED_DIRS[@]}"; do
    if [ -d "$BASE_DIR/$dir" ]; then
        echo -e "${GREEN}✅ $dir${NC}"
    else
        echo -e "${RED}❌ Brak: $dir${NC}"
        exit 1
    fi
done

# Krok 3: Kopiuj endpoint lokalny
echo -e "\n${BLUE}🌐 KROK 3: Instalacja Local Endpoint${NC}"
echo "========================================="
cp "$BASE_DIR/local_endpoint.py" "$BASE_DIR/portable/"
cd "$BASE_DIR/portable"
python3 -m venv endpoint_venv
source endpoint_venv/bin/activate
pip install flask requests aiohttp python-dotenv > /dev/null 2>&1
deactivate

# Utwórz launcher dla endpointu
cat > "$BASE_DIR/portable/START_ENDPOINT.sh" << 'EOF'
#!/bin/bash
# Start Local AI Endpoint

echo "🌐 Starting Local AI Endpoint..."
source endpoint_venv/bin/activate
python3 local_endpoint.py
EOF
chmod +x "$BASE_DIR/portable/START_ENDPOINT.sh"

# Krok 4: Skrypt startowy dla całego środowiska
echo -e "\n${BLUE}🚀 KROK 4: Tworzenie głównego launchera${NC}"
echo "========================================="

cat > "$BASE_DIR/portable/START_ALL.sh" << 'EOF'
#!/bin/bash
# START ALL PRODUCTION SERVICES

echo "╔══════════════════════════════════════════════════════╗"
echo "║     URUCHAMIANIE ŚRODOWISKA PRODUKCYJNEGO           ║"
echo "╚══════════════════════════════════════════════════════╝"

# Funkcja do uruchomienia usługi w tle
start_service() {
    local name=$1
    local path=$2
    echo "🚀 Starting $name..."
    cd "$path"
    nohup ./run.sh > "$name.log" 2>&1 &
    echo $! > "$name.pid"
    sleep 2
}

BASE_DIR="$(dirname "$0")"
cd "$BASE_DIR"

# Uruchom wszystkie usługi
start_service "gemini" "gemini_service"
start_service "openai" "openai_service"
start_service "database" "database_manager"

sleep 3

# Uruchom endpoint
echo "🌐 Starting Local Endpoint..."
./START_ENDPOINT.sh &
echo $! > endpoint.pid

echo ""
echo "✅ WSZYSTKIE USŁUGI URUCHOMIONE"
echo ""
echo "📡 DOSTĘPNE ENDPOINTY:"
echo "   Dashboard:  http://localhost:8080"
echo "   Gemini:     http://localhost:5001"
echo "   OpenAI:     http://localhost:5002"
echo "   Database:   http://localhost:5003"
echo ""
echo "🛑 Aby zatrzymać: ./STOP_ALL.sh"
EOF
chmod +x "$BASE_DIR/portable/START_ALL.sh"

# Skrypt zatrzymujący
cat > "$BASE_DIR/portable/STOP_ALL.sh" << 'EOF'
#!/bin/bash
# STOP ALL PRODUCTION SERVICES

echo "🛑 Zatrzymywanie usług..."

# Funkcja do zatrzymania usługi
stop_service() {
    local name=$1
    if [ -f "$name.pid" ]; then
        PID=$(cat "$name.pid")
        if ps -p $PID > /dev/null; then
            kill $PID
            echo "✅ Zatrzymano $name (PID: $PID)"
        fi
        rm "$name.pid"
    fi
}

# Zatrzymaj wszystkie usługi
stop_service "gemini"
stop_service "openai"
stop_service "database"
stop_service "endpoint"

# Zabij pozostałe procesy Pythona z tego katalogu
pkill -f "portable.*python3" 2>/dev/null || true

echo "✅ Wszystkie usługi zatrzymane"
EOF
chmod +x "$BASE_DIR/portable/STOP_ALL.sh"

# Krok 5: Skrypt monitoringu
echo -e "\n${BLUE}📊 KROK 5: Tworzenie monitora${NC}"
echo "========================================="

cat > "$BASE_DIR/portable/MONITOR.sh" << 'EOF'
#!/bin/bash
# MONITOR PRODUCTION SERVICES

while true; do
    clear
    echo "╔══════════════════════════════════════════════════════╗"
    echo "║     MONITOR USŁUG PRODUKCYJNYCH                     ║"
    echo "╚══════════════════════════════════════════════════════╝"
    echo ""
    echo "Timestamp: $(date '+%Y-%m-%d %H:%M:%S')"
    echo ""
    
    # Sprawdź każdą usługę
    services=("gemini:5001" "openai:5002" "database:5003" "endpoint:8080")
    
    for service in "${services[@]}"; do
        IFS=':' read -r name port <<< "$service"
        if curl -s "http://localhost:$port/health" > /dev/null 2>&1; then
            echo "✅ $name (port $port) - ONLINE"
        else
            echo "❌ $name (port $port) - OFFLINE"
        fi
    done
    
    echo ""
    echo "📊 Użycie zasobów:"
    echo "$(ps aux | grep -E 'portable.*python3' | grep -v grep | awk '{print "   PID " $2 ": CPU " $3 "%, MEM " $4 "%"}')"
    
    echo ""
    echo "Odśwież: 5s | Wyjście: Ctrl+C"
    sleep 5
done
EOF
chmod +x "$BASE_DIR/portable/MONITOR.sh"

# Krok 6: Dokumentacja
echo -e "\n${BLUE}📚 KROK 6: Generowanie dokumentacji${NC}"
echo "========================================="

cat > "$BASE_DIR/portable/README.md" << 'EOF'
# 🚀 Portable AI Services - Production Deployment

## Struktura

```
portable/
├── arkusz_processor/     # Przetwarzanie arkuszy prawnych
├── regex_engine/         # Silnik wyrażeń regularnych
├── ai_chat/             # Interfejs czatu AI
├── gemini_service/      # Google Gemini API (port 5001)
├── openai_service/      # OpenAI GPT API (port 5002)
├── database_manager/    # Neon Database Manager (port 5003)
├── production/          # Orchestrator produkcyjny
└── local_endpoint.py    # Unified API Gateway (port 8080)
```

## Uruchomienie

### Wszystkie usługi naraz:
```bash
./START_ALL.sh
```

### Pojedyncza usługa:
```bash
cd gemini_service && ./run.sh
```

### Dashboard:
Otwórz w przeglądarce: http://localhost:8080

## API Endpoints

### Local Endpoint (port 8080)
- `GET /` - Dashboard HTML
- `GET /api/status` - Status wszystkich usług
- `POST /api/generate` - Generowanie tekstu
- `POST /api/chat` - Chat z AI
- `POST /api/compare` - Porównanie modeli

### Gemini Service (port 5001)
- `GET /health` - Health check
- `POST /generate` - Generuj z Gemini
- `POST /chat` - Chat z Gemini

### OpenAI Service (port 5002)
- `GET /health` - Health check
- `POST /generate` - Generuj z GPT
- `POST /chat` - Chat z GPT

### Database Manager (port 5003)
- `GET /health` - Health check
- `POST /query` - Wykonaj zapytanie SQL
- `GET /stats` - Statystyki bazy

## Monitoring

```bash
./MONITOR.sh
```

## Zatrzymanie

```bash
./STOP_ALL.sh
```

## Logi

Każda usługa zapisuje logi do pliku `{service_name}.log`

## Wymagania

- Python 3.8+
- 2GB RAM minimum
- Porty: 5001-5003, 8080

## Bezpieczeństwo

- Wszystkie klucze API w pliku .env
- Usługi nasłuchują tylko na localhost
- Brak ekspozycji na zewnątrz bez proxy

## Troubleshooting

### Port zajęty
```bash
lsof -i:5001
kill -9 PID
```

### Brak modułu
```bash
cd service_name
source venv/bin/activate
pip install missing_module
```

### Reset środowiska
```bash
./STOP_ALL.sh
rm -rf */venv
cd .. && ./build_portable.sh
```
EOF

# Krok 7: Test deployment
echo -e "\n${BLUE}🧪 KROK 7: Test wdrożenia${NC}"
echo "========================================="

cd "$BASE_DIR/portable"

# Test struktury
echo -e "${YELLOW}Testowanie struktury...${NC}"
for dir in "${REQUIRED_DIRS[@]}"; do
    if [ -f "$BASE_DIR/$dir/run.sh" ]; then
        echo -e "  ${GREEN}✅ $dir/run.sh${NC}"
    else
        echo -e "  ${RED}❌ Brak launcher: $dir/run.sh${NC}"
    fi
done

# Podsumowanie
echo ""
echo "╔══════════════════════════════════════════════════════╗"
echo "║     ✅ WDROŻENIE ZAKOŃCZONE SUKCESEM                ║"
echo "╚══════════════════════════════════════════════════════╝"
echo ""
echo "📁 Lokalizacja: $BASE_DIR/portable"
echo ""
echo "🚀 Aby uruchomić produkcję:"
echo "   cd portable"
echo "   ./START_ALL.sh"
echo ""
echo "🌐 Dashboard będzie dostępny pod:"
echo "   http://localhost:8080"
echo ""
echo "📊 Monitoring:"
echo "   ./MONITOR.sh"
echo ""
echo "🛑 Zatrzymanie:"
echo "   ./STOP_ALL.sh"
echo ""
echo "Każdy moduł jest w pełni niezależny z własnymi zależnościami!"
echo ""