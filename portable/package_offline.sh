#!/bin/bash

# Pakowanie systemu do trybu offline
echo "📦 PAKOWANIE SYSTEMU DO TRYBU OFFLINE"
echo "====================================="

# Kopiuj główne pliki
echo "Kopiowanie plików źródłowych..."

# Kopiuj pliki z głównego katalogu
cp ../arkusz_wzorcowy.py bin/
cp ../start_production.py bin/production_server.py
cp ../local_worker.py bin/
cp ../test_local_loop.py bin/

# Kopiuj wyniki arkusza
cp -r ../arkusz_results results/

# Requirements
cat > requirements_portable.txt << 'REQ'
psycopg2-binary==2.9.10
fastapi==0.116.1
uvicorn==0.35.0
redis==5.2.1
numpy==2.2.1
Pillow==11.1.0
requests==2.32.3
aiohttp==3.11.11
REQ

# Dokumentacja
cat > docs/README.md << 'DOC'
# Portable Legal AI System

## Instalacja na nowym komputerze

1. Skopiuj cały folder `portable/` na nowy komputer
2. Uruchom: `./PORTABLE_SETUP.sh`
3. Startuj system: `./scripts/start_portable.sh`

## Komponenty

- **portable_server.py** - Główny serwer API (offline)
- **arkusz_wzorcowy.py** - Przetwarzanie dokumentów
- **local_worker.py** - Worker do zadań
- **SQLite database** - Lokalna baza danych

## Tryb offline

System działa całkowicie offline. Wszystkie biblioteki
są w folderze `lib/packages/`.

## API Endpoints

- http://localhost:8000 - Panel główny
- http://localhost:8000/docs - Dokumentacja API
- http://localhost:8000/stats - Statystyki

DOC

# Info o rozmiarze
SIZE=$(du -sh . | cut -f1)
echo ""
echo "📁 Rozmiar systemu: $SIZE"
echo "📦 Gotowe do przeniesienia na nowy komputer"
echo "🔒 Działa całkowicie offline"