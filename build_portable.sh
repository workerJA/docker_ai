#!/bin/bash
# Build Portable Production Deployment
# Każdy moduł otrzymuje własne środowisko z zależnościami

set -e

echo "╔══════════════════════════════════════════════════════╗"
echo "║     PORTABLE PRODUCTION BUILDER                     ║"
echo "║     Budowanie niezależnych modułów                  ║"
echo "╚══════════════════════════════════════════════════════╝"

BASE_DIR="/home/workerai-ii/Pulpit/docker ai/docker_ai"
PORTABLE_DIR="$BASE_DIR/portable"

# Kolory dla outputu
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

# Funkcja kopiowania pliku .env
copy_env() {
    local target_dir=$1
    echo -e "${YELLOW}📋 Kopiowanie .env do $target_dir${NC}"
    cp "$BASE_DIR/.env" "$target_dir/.env"
}

# Funkcja tworzenia venv i instalacji zależności
setup_venv() {
    local module_dir=$1
    local requirements=$2
    
    echo -e "${YELLOW}🐍 Tworzenie venv w $module_dir${NC}"
    cd "$module_dir"
    python3 -m venv venv
    source venv/bin/activate
    pip install --upgrade pip > /dev/null 2>&1
    
    # Instaluj zależności
    echo -e "${YELLOW}📦 Instalowanie zależności...${NC}"
    pip install $requirements > /dev/null 2>&1
    deactivate
    echo -e "${GREEN}✅ Venv gotowe${NC}"
}

# Funkcja tworzenia launchera
create_launcher() {
    local module_dir=$1
    local script_name=$2
    local launcher_name=$3
    
    cat > "$module_dir/$launcher_name" << 'EOF'
#!/bin/bash
# Auto-generated launcher - DO NOT EDIT

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SCRIPT_DIR"

# Aktywuj venv
source venv/bin/activate

# Uruchom główny skrypt
EOF
    echo "python3 $script_name \"\$@\"" >> "$module_dir/$launcher_name"
    echo "deactivate" >> "$module_dir/$launcher_name"
    
    chmod +x "$module_dir/$launcher_name"
    echo -e "${GREEN}✅ Launcher utworzony: $launcher_name${NC}"
}

echo ""
echo "🏗️  MODUŁ 1: ARKUSZ PROCESSOR"
echo "================================"
MODULE_DIR="$PORTABLE_DIR/arkusz_processor"
cp "$BASE_DIR/arkusz_wzorcowy.py" "$MODULE_DIR/"
cp "$BASE_DIR/check_legal_tables.py" "$MODULE_DIR/"
copy_env "$MODULE_DIR"
setup_venv "$MODULE_DIR" "psycopg2-binary numpy requests"
create_launcher "$MODULE_DIR" "arkusz_wzorcowy.py" "run.sh"

echo ""
echo "🏗️  MODUŁ 2: REGEX ENGINE"
echo "================================"
MODULE_DIR="$PORTABLE_DIR/regex_engine"
cp "$BASE_DIR/regex_patterns.py" "$MODULE_DIR/"
copy_env "$MODULE_DIR"
setup_venv "$MODULE_DIR" "psycopg2-binary"
create_launcher "$MODULE_DIR" "regex_patterns.py" "run.sh"

echo ""
echo "🏗️  MODUŁ 3: AI CHAT INTERFACE"
echo "================================"
MODULE_DIR="$PORTABLE_DIR/ai_chat"
cp "$BASE_DIR/ai_chat_interface.py" "$MODULE_DIR/"
cp "$BASE_DIR/ai_agents_config.json" "$MODULE_DIR/"
copy_env "$MODULE_DIR"
setup_venv "$MODULE_DIR" "openai google-generativeai anthropic mistralai requests aiohttp"
create_launcher "$MODULE_DIR" "ai_chat_interface.py" "run.sh"

echo ""
echo "🏗️  MODUŁ 4: GEMINI SERVICE"
echo "================================"
MODULE_DIR="$PORTABLE_DIR/gemini_service"
cat > "$MODULE_DIR/gemini_service.py" << 'GEMINI_EOF'
#!/usr/bin/env python3
"""
Gemini AI Service - Lokalny endpoint
"""
import os
import json
from flask import Flask, request, jsonify
import google.generativeai as genai
from datetime import datetime

app = Flask(__name__)

# Konfiguracja
API_KEY = os.getenv('GEMINI_API_KEY', 'AIzaSyDWRmJePCjY42vRb_CB2EjW1hDvLArlGpw')
genai.configure(api_key=API_KEY)

# Model
model = genai.GenerativeModel('gemini-pro')

@app.route('/health', methods=['GET'])
def health():
    return jsonify({
        'status': 'healthy',
        'service': 'gemini',
        'timestamp': datetime.now().isoformat()
    })

@app.route('/generate', methods=['POST'])
def generate():
    try:
        data = request.json
        prompt = data.get('prompt', '')
        
        if not prompt:
            return jsonify({'error': 'No prompt provided'}), 400
        
        # Generuj odpowiedź
        response = model.generate_content(prompt)
        
        return jsonify({
            'response': response.text,
            'model': 'gemini-pro',
            'timestamp': datetime.now().isoformat()
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/chat', methods=['POST'])
def chat():
    try:
        data = request.json
        messages = data.get('messages', [])
        
        if not messages:
            return jsonify({'error': 'No messages provided'}), 400
        
        # Połącz wiadomości w prompt
        prompt = "\n".join([f"{m.get('role', 'user')}: {m.get('content', '')}" for m in messages])
        
        response = model.generate_content(prompt)
        
        return jsonify({
            'response': response.text,
            'model': 'gemini-pro',
            'timestamp': datetime.now().isoformat()
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    print("🚀 Gemini Service starting on http://localhost:5001")
    app.run(host='0.0.0.0', port=5001, debug=False)
GEMINI_EOF
copy_env "$MODULE_DIR"
setup_venv "$MODULE_DIR" "flask google-generativeai python-dotenv"
create_launcher "$MODULE_DIR" "gemini_service.py" "run.sh"

echo ""
echo "🏗️  MODUŁ 5: OPENAI SERVICE"
echo "================================"
MODULE_DIR="$PORTABLE_DIR/openai_service"
cat > "$MODULE_DIR/openai_service.py" << 'OPENAI_EOF'
#!/usr/bin/env python3
"""
OpenAI GPT Service - Lokalny endpoint
"""
import os
import json
from flask import Flask, request, jsonify
from openai import OpenAI
from datetime import datetime

app = Flask(__name__)

# Konfiguracja
API_KEY = os.getenv('OPENAI_API_KEY')
client = OpenAI(api_key=API_KEY)

@app.route('/health', methods=['GET'])
def health():
    return jsonify({
        'status': 'healthy',
        'service': 'openai',
        'timestamp': datetime.now().isoformat()
    })

@app.route('/generate', methods=['POST'])
def generate():
    try:
        data = request.json
        prompt = data.get('prompt', '')
        model = data.get('model', 'gpt-3.5-turbo')
        
        if not prompt:
            return jsonify({'error': 'No prompt provided'}), 400
        
        # Generuj odpowiedź
        response = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}]
        )
        
        return jsonify({
            'response': response.choices[0].message.content,
            'model': model,
            'timestamp': datetime.now().isoformat()
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/chat', methods=['POST'])
def chat():
    try:
        data = request.json
        messages = data.get('messages', [])
        model = data.get('model', 'gpt-3.5-turbo')
        
        if not messages:
            return jsonify({'error': 'No messages provided'}), 400
        
        response = client.chat.completions.create(
            model=model,
            messages=messages
        )
        
        return jsonify({
            'response': response.choices[0].message.content,
            'model': model,
            'usage': response.usage.dict() if response.usage else {},
            'timestamp': datetime.now().isoformat()
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    print("🚀 OpenAI Service starting on http://localhost:5002")
    app.run(host='0.0.0.0', port=5002, debug=False)
OPENAI_EOF
copy_env "$MODULE_DIR"
setup_venv "$MODULE_DIR" "flask openai python-dotenv"
create_launcher "$MODULE_DIR" "openai_service.py" "run.sh"

echo ""
echo "🏗️  MODUŁ 6: DATABASE MANAGER"
echo "================================"
MODULE_DIR="$PORTABLE_DIR/database_manager"
cat > "$MODULE_DIR/database_manager.py" << 'DB_EOF'
#!/usr/bin/env python3
"""
Database Manager - Zarządzanie połączeniami Neon
"""
import os
import psycopg2
from psycopg2.extras import RealDictCursor
from flask import Flask, request, jsonify
from datetime import datetime

app = Flask(__name__)

# Konfiguracja
DATABASE_URL = os.getenv('DATABASE_URL')

def get_connection():
    return psycopg2.connect(DATABASE_URL)

@app.route('/health', methods=['GET'])
def health():
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("SELECT 1")
        cur.close()
        conn.close()
        return jsonify({
            'status': 'healthy',
            'service': 'database',
            'timestamp': datetime.now().isoformat()
        })
    except:
        return jsonify({
            'status': 'unhealthy',
            'service': 'database',
            'timestamp': datetime.now().isoformat()
        }), 500

@app.route('/query', methods=['POST'])
def query():
    try:
        data = request.json
        sql = data.get('sql', '')
        params = data.get('params', [])
        
        if not sql:
            return jsonify({'error': 'No SQL provided'}), 400
        
        conn = get_connection()
        cur = conn.cursor(cursor_factory=RealDictCursor)
        cur.execute(sql, params)
        
        if sql.strip().upper().startswith('SELECT'):
            results = cur.fetchall()
        else:
            conn.commit()
            results = {'affected_rows': cur.rowcount}
        
        cur.close()
        conn.close()
        
        return jsonify({
            'results': results,
            'timestamp': datetime.now().isoformat()
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/stats', methods=['GET'])
def stats():
    try:
        conn = get_connection()
        cur = conn.cursor(cursor_factory=RealDictCursor)
        
        # Pobierz statystyki
        cur.execute("""
            SELECT 
                COUNT(*) as total_documents,
                COUNT(DISTINCT sygnatura_sprawy) as unique_cases,
                COUNT(DISTINCT tom) as total_volumes
            FROM master_legal_documents
        """)
        
        stats = cur.fetchone()
        cur.close()
        conn.close()
        
        return jsonify({
            'stats': stats,
            'timestamp': datetime.now().isoformat()
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    print("🚀 Database Manager starting on http://localhost:5003")
    app.run(host='0.0.0.0', port=5003, debug=False)
DB_EOF
copy_env "$MODULE_DIR"
setup_venv "$MODULE_DIR" "flask psycopg2-binary python-dotenv"
create_launcher "$MODULE_DIR" "database_manager.py" "run.sh"

echo ""
echo "🏗️  MODUŁ 7: PRODUCTION ORCHESTRATOR"
echo "================================"
MODULE_DIR="$PORTABLE_DIR/production"
cat > "$MODULE_DIR/production_orchestrator.py" << 'PROD_EOF'
#!/usr/bin/env python3
"""
Production Orchestrator - Zarządzanie wszystkimi usługami
"""
import os
import sys
import subprocess
import time
import signal
import requests
from datetime import datetime

class ProductionOrchestrator:
    def __init__(self):
        self.services = {
            'gemini': {
                'path': '../gemini_service/run.sh',
                'port': 5001,
                'health': 'http://localhost:5001/health'
            },
            'openai': {
                'path': '../openai_service/run.sh',
                'port': 5002,
                'health': 'http://localhost:5002/health'
            },
            'database': {
                'path': '../database_manager/run.sh',
                'port': 5003,
                'health': 'http://localhost:5003/health'
            }
        }
        self.processes = {}
        
    def start_service(self, name):
        """Uruchom pojedynczą usługę"""
        if name not in self.services:
            print(f"❌ Nieznana usługa: {name}")
            return False
            
        service = self.services[name]
        print(f"🚀 Uruchamianie {name}...")
        
        try:
            process = subprocess.Popen(
                ['bash', service['path']],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                preexec_fn=os.setsid
            )
            self.processes[name] = process
            
            # Czekaj na uruchomienie
            time.sleep(3)
            
            # Sprawdź health
            if self.check_health(name):
                print(f"✅ {name} uruchomiony na porcie {service['port']}")
                return True
            else:
                print(f"⚠️ {name} uruchomiony ale health check failed")
                return False
                
        except Exception as e:
            print(f"❌ Błąd uruchamiania {name}: {e}")
            return False
    
    def check_health(self, name):
        """Sprawdź stan usługi"""
        try:
            response = requests.get(self.services[name]['health'], timeout=2)
            return response.status_code == 200
        except:
            return False
    
    def stop_service(self, name):
        """Zatrzymaj usługę"""
        if name in self.processes:
            print(f"🛑 Zatrzymywanie {name}...")
            try:
                os.killpg(os.getpgid(self.processes[name].pid), signal.SIGTERM)
                self.processes[name].wait(timeout=5)
            except:
                os.killpg(os.getpgid(self.processes[name].pid), signal.SIGKILL)
            del self.processes[name]
            print(f"✅ {name} zatrzymany")
    
    def start_all(self):
        """Uruchom wszystkie usługi"""
        print("\n🚀 URUCHAMIANIE ŚRODOWISKA PRODUKCYJNEGO")
        print("=" * 50)
        
        for name in self.services:
            self.start_service(name)
            time.sleep(1)
        
        print("\n✅ WSZYSTKIE USŁUGI URUCHOMIONE")
        print("\n📊 ENDPOINTY:")
        print("   - Gemini:   http://localhost:5001")
        print("   - OpenAI:   http://localhost:5002")
        print("   - Database: http://localhost:5003")
        print("\n   Ctrl+C aby zatrzymać wszystkie usługi")
        
    def stop_all(self):
        """Zatrzymaj wszystkie usługi"""
        print("\n🛑 ZATRZYMYWANIE USŁUG...")
        for name in list(self.processes.keys()):
            self.stop_service(name)
        print("✅ WSZYSTKIE USŁUGI ZATRZYMANE")
    
    def monitor(self):
        """Monitoruj usługi"""
        try:
            while True:
                time.sleep(10)
                for name in self.services:
                    if not self.check_health(name):
                        print(f"⚠️ {name} nie odpowiada, restart...")
                        self.stop_service(name)
                        self.start_service(name)
        except KeyboardInterrupt:
            self.stop_all()

if __name__ == "__main__":
    orchestrator = ProductionOrchestrator()
    
    if len(sys.argv) > 1:
        command = sys.argv[1]
        if command == "start":
            orchestrator.start_all()
            orchestrator.monitor()
        elif command == "stop":
            orchestrator.stop_all()
        elif command == "status":
            for name in orchestrator.services:
                health = "✅ Online" if orchestrator.check_health(name) else "❌ Offline"
                print(f"{name}: {health}")
    else:
        print("Użycie: python3 production_orchestrator.py [start|stop|status]")
PROD_EOF
copy_env "$MODULE_DIR"
setup_venv "$MODULE_DIR" "flask requests psutil python-dotenv"
create_launcher "$MODULE_DIR" "production_orchestrator.py" "run.sh"

# Główny launcher produkcyjny
cat > "$PORTABLE_DIR/START_PRODUCTION.sh" << 'EOF'
#!/bin/bash
# START PRODUCTION ENVIRONMENT

echo "╔══════════════════════════════════════════════════════╗"
echo "║     ŚRODOWISKO PRODUKCYJNE                          ║"
echo "║     Portable AI Services                            ║"
echo "╚══════════════════════════════════════════════════════╝"
echo ""

cd "$(dirname "$0")/production"
./run.sh start
EOF
chmod +x "$PORTABLE_DIR/START_PRODUCTION.sh"

# Skrypt testowy
cat > "$PORTABLE_DIR/TEST_SERVICES.sh" << 'EOF'
#!/bin/bash
# Test all services

echo "🧪 TESTOWANIE USŁUG"
echo "=================="

# Test Gemini
echo -n "Testing Gemini... "
curl -s -X POST http://localhost:5001/generate \
    -H "Content-Type: application/json" \
    -d '{"prompt":"Hello"}' > /dev/null 2>&1
if [ $? -eq 0 ]; then
    echo "✅"
else
    echo "❌"
fi

# Test OpenAI
echo -n "Testing OpenAI... "
curl -s -X POST http://localhost:5002/generate \
    -H "Content-Type: application/json" \
    -d '{"prompt":"Hello"}' > /dev/null 2>&1
if [ $? -eq 0 ]; then
    echo "✅"
else
    echo "❌"
fi

# Test Database
echo -n "Testing Database... "
curl -s http://localhost:5003/health > /dev/null 2>&1
if [ $? -eq 0 ]; then
    echo "✅"
else
    echo "❌"
fi

echo ""
echo "Szczegóły: http://localhost:5001/health"
EOF
chmod +x "$PORTABLE_DIR/TEST_SERVICES.sh"

echo ""
echo "╔══════════════════════════════════════════════════════╗"
echo "║     ✅ BUDOWANIE ZAKOŃCZONE                         ║"
echo "╚══════════════════════════════════════════════════════╝"
echo ""
echo "📁 Struktura portable:"
echo "   portable/"
echo "   ├── arkusz_processor/     - Przetwarzanie arkuszy"
echo "   ├── regex_engine/         - Silnik regex"  
echo "   ├── ai_chat/             - Interfejs czatu AI"
echo "   ├── gemini_service/      - Endpoint Gemini (port 5001)"
echo "   ├── openai_service/      - Endpoint OpenAI (port 5002)"
echo "   ├── database_manager/    - Manager bazy danych (port 5003)"
echo "   └── production/          - Orchestrator produkcyjny"
echo ""
echo "🚀 Uruchomienie produkcji:"
echo "   cd portable && ./START_PRODUCTION.sh"
echo ""
echo "🧪 Test usług:"
echo "   cd portable && ./TEST_SERVICES.sh"
echo ""
echo "📦 Każdy moduł jest niezależny i zawiera:"
echo "   - Własne środowisko venv"
echo "   - Wszystkie zależności"
echo "   - Plik .env z konfiguracją"
echo "   - Launcher run.sh"
echo ""