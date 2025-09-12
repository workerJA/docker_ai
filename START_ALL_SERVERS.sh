#!/bin/bash

# Skrypt uruchamiający wszystkie serwery po restarcie
# Uruchom: ./START_ALL_SERVERS.sh

echo ""
echo "╔══════════════════════════════════════════════════════╗"
echo "║           URUCHAMIANIE WSZYSTKICH SERWERÓW          ║"
echo "╚══════════════════════════════════════════════════════╝"
echo ""

DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR"

# Aktywuj venv
if [ -f "venv/bin/activate" ]; then
    source venv/bin/activate
else
    echo "❌ Brak venv! Twórz: python3 -m venv venv"
    exit 1
fi

# Funkcja do uruchamiania serwera w tle
start_server() {
    NAME=$1
    SCRIPT=$2
    PORT=$3
    
    # Sprawdź czy już działa
    if lsof -i :$PORT > /dev/null 2>&1; then
        echo "⚠️  $NAME już działa na porcie $PORT"
    else
        echo "🚀 Uruchamianie $NAME na porcie $PORT..."
        nohup python $SCRIPT > logs/${NAME}_$(date +%Y%m%d).log 2>&1 &
        sleep 2
        
        # Sprawdź czy się uruchomiło
        if lsof -i :$PORT > /dev/null 2>&1; then
            echo "✅ $NAME uruchomiony!"
        else
            echo "❌ $NAME nie uruchomił się!"
        fi
    fi
}

# Utwórz folder na logi
mkdir -p logs

# Uruchom serwery
echo "🌐 1. Production API (Neon - 721k dokumentów)"
start_server "production" "start_production.py" 8000

echo ""
echo "📦 2. Portable API (SQLite - offline)"
start_server "portable" "portable/bin/portable_server.py" 8001

echo ""
echo "🌉 3. Network Bridge Proxy (udostępnianie internetu)"
start_server "network" "portable/simple_network_share.py" 8002

echo ""
echo "════════════════════════════════════════════════════════"
echo "🏁 PODSUMOWANIE:"
echo "════════════════════════════════════════════════════════"
echo ""
echo "🌐 Dostępne usługi:"
echo "  • http://localhost:8000 - Production API (721k dok.)"
echo "  • http://localhost:8001 - Portable API (offline)"
echo "  • http://localhost:8002 - Network Bridge Proxy"
echo ""
echo "💻 Dla drugiego komputera:"
echo "  • IP tego komputera: 192.168.32.171"
echo "  • Proxy HTTP: 192.168.32.171:8002"
echo ""
echo "📁 Logi:"
echo "  • tail -f logs/production_*.log"
echo "  • tail -f logs/portable_*.log"
echo "  • tail -f logs/network_*.log"
echo ""
echo "🔄 Restart wszystkich serwerów:"
echo "  • pkill -f 'python.*server|python.*share'"
echo "  • ./START_ALL_SERVERS.sh"
echo ""