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

