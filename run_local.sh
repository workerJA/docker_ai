#!/bin/bash

# Skrypt do uruchamiania aplikacji AI lokalnie

echo "=== AI Docker Project - Local Runner ==="
echo ""

# Sprawdź czy virtual environment istnieje
if [ ! -d "venv" ]; then
    echo "Tworzę virtual environment..."
    python3 -m venv venv
fi

# Aktywuj virtual environment
echo "Aktywuję virtual environment..."
source venv/bin/activate

# Zainstaluj zależności jeśli requirements.txt istnieje
if [ -f "requirements.txt" ]; then
    echo "Instaluję zależności..."
    pip install -r requirements.txt
fi

# Uruchom aplikację
echo "Uruchamiam aplikację..."
echo "Aplikacja będzie dostępna na: http://localhost:8000"
echo "Dokumentacja API: http://localhost:8000/docs"
echo ""
echo "Naciśnij Ctrl+C aby zatrzymać"

python app.py

# Zakończenie skryptu
echo ""
echo "=== Skrypt zakończony ==="
echo "Dziękujemy za skorzystanie z AI Docker Project!"
