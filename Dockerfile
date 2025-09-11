# Dockerfile dla aplikacji AI
FROM python:3.12-slim

# Ustaw katalog roboczy
WORKDIR /app

# Zainstaluj systemowe zależności
RUN apt-get update && apt-get install -y \
    build-essential \
    libgl1-mesa-glx \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender-dev \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Skopiuj pliki wymagań
COPY requirements.txt .

# Zainstaluj Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Skopiuj kod aplikacji
COPY . .

# Utwórz użytkownika nieuprzywilejowanego
RUN useradd --create-home --shell /bin/bash app \
    && chown -R app:app /app
USER app

# Eksponuj port dla aplikacji webowej
EXPOSE 8000

# Domyślne polecenie
CMD ["python", "app.py"]
