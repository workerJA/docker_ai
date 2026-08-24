# Diagnostyka repozytorium `docker_ai`

Data: 2026-08-24 · gałąź: `claude/diagnostyka-tet03c` · badany stan: `a49d434`

Raport z przeglądu statycznego: 14 plików Python, 6 skryptów shell, 2 pliki compose,
Dockerfile, 4 dokumenty konfiguracyjne. Kod nie był uruchamiany (brak demona Dockera
i zależności w środowisku) — wszystkie wnioski pochodzą z analizy źródeł.

## Podsumowanie

| Waga | Liczba | Czego dotyczy |
|---|---|---|
| Krytyczne | 4 | ujawnione hasło do bazy, zdalne wykonanie SQL, wstrzyknięcie poleceń powłoki, brak uwierzytelniania |
| Wysokie | 5 | martwy import, niekompletne `requirements.txt`, build Dockera, brakujące pliki compose, brak firewalla |
| Średnie | 7 | auto-commit, jakość obsługi błędów, niespójności konfiguracji |

Stan faktyczny: **żaden z trzech stacków (`docker-compose.yml`, `docker-compose-matrix.yml`,
`hetzner_deploy.sh`) nie wystartuje na czystej maszynie bez poprawek.** Kod kompiluje się
poprawnie (14/14 plików `.py`, 6/6 skryptów `.sh` przechodzi `bash -n`), ale warstwa
uruchomieniowa i zależności są rozjechane z kodem.

---

## KRYTYCZNE

### K1. Hasło do produkcyjnej bazy Neon w repozytorium i w historii git

Pełny connection string z hasłem `npg_Uy9Kwf7juJsi` znajduje się w pięciu miejscach:

- `quick_test.py:14`
- `local_worker.py:48` (jako wartość domyślna `os.getenv`)
- `test_local_loop.py:25`
- `PRODUCTION_SETUP.md:299`
- `hetzner_deploy.sh:353`

Poświadczenia są w commitach od `f7a4a57`, więc **usunięcie ich z plików niczego nie
naprawia** — pozostaną w historii i w każdym klonie. Jeśli repozytorium było kiedykolwiek
publiczne lub udostępnione, hasło należy traktować jako spalone.

Kolejność działań:
1. Zrotować hasło w konsoli Neon (to jest właściwa naprawa, nie edycja plików).
2. Usunąć literały z kodu, zostawić wyłącznie `os.getenv('DATABASE_URL')` bez wartości
   domyślnej — brak zmiennej ma powodować twardy błąd, nie ciche połączenie do produkcji.
3. Dodać `.env.example` (obecnie go nie ma) z pustymi kluczami.
4. Opcjonalnie wyczyścić historię (`git filter-repo`) — ale dopiero po rotacji.

Dodatkowo `hetzner_deploy.sh:112,134` zawiera `matrix:matrix2024@postgres:5432` — hasło
wpisane na stałe w plik deploymentu.

### K2. `POST /db/execute` wykonuje dowolne SQL bez uwierzytelniania

`app.py:189-210` przyjmuje parametr `query` i przekazuje go wprost do `cur.execute()`.
Endpoint nie ma żadnej kontroli dostępu, a serwer domyślnie nasłuchuje na `0.0.0.0:8000`
(`app.py:213-215`). Każdy, kto osiągnie port, może wykonać `DROP TABLE`, odczytać dowolne
dane lub — przy odpowiednich uprawnieniach roli — użyć `COPY ... FROM PROGRAM`.

To nie jest „SQL injection” do naprawienia parametryzacją — to celowo wystawiona konsola
SQL. Endpoint powinien zniknąć albo zostać schowany za uwierzytelnianiem i rolą
tylko-do-odczytu.

### K3. Wstrzyknięcie poleceń powłoki przez `shell=True` z danymi wejściowymi użytkownika

Trzy miejsca budują polecenie przez f-string i uruchamiają je w powłoce:

- `rag_system.py:392-399` — `f'ollama run {model} "{prompt}"'`, gdzie `prompt` pochodzi
  z zapytania użytkownika do RAG. Wystarczy cudzysłów w treści pytania, by wyjść z
  łańcucha i dopisać własne polecenie.
- `orchestrator.py:498-499` — `f'ollama run {task["model"]} "{task["input_data"]["prompt"]}"'`,
  dane z kolejki zadań.
- `ocr_linux_tools.py:66,70,85,238,244,254` — `image_path` i `lang` wklejane do
  poleceń `tesseract` / `pdftotext`.

Naprawa jest mechaniczna: lista argumentów zamiast stringa i `shell=False`
(np. `subprocess.run(["ollama", "run", model], input=prompt, ...)`).

### K4. Brak jakiejkolwiek warstwy uwierzytelniania mimo deklaracji w dokumentacji

`app.py:20` opisuje aplikację jako „with … Stack Auth integration”, a `PRODUCTION_SETUP.md`
mówi o wdrożeniu produkcyjnym. W rzeczywistości żaden endpoint w `app.py` nie sprawdza
tożsamości. Do tego:

- `docker-compose.yml:24` uruchamia Jupyter z `--NotebookApp.token=''` na `0.0.0.0:8888`
  — notebook bez hasła to wykonanie dowolnego kodu na hoście.
- `docker-compose-matrix.yml` publikuje na hosta Redis (6379), Postgres (5432),
  Qdrant (6333/6334), Ollama (11434), Chroma (8000), Grafanę z domyślnym hasłem
  `admin` (`GRAFANA_PASSWORD:-admin`). Redis i Qdrant nie mają uwierzytelniania w ogóle.
- W żadnym ze skryptów wdrożeniowych (`hetzner_deploy.sh`, `deploy_production.sh`,
  `docker-swarm-deploy.sh`) nie ma reguł `ufw`/`iptables` ani wiązania portów do
  `127.0.0.1`. Na publicznym VPS oznacza to komplet usług otwartych na świat.

---

## WYSOKIE

### W1. `matrix_workspace.py` nie da się zaimportować

Linia 20: `from stack_auth import verify_token, get_user_id`. Plik `stack_auth.py` nie
istnieje w repozytorium i nie jest to pakiet z PyPI o tej nazwie importowej. Moduł wywala
się `ImportError` przy imporcie, więc cały serwis Matrix Workspace (7 endpointów + WebSocket,
linie 467-510) jest martwym kodem. `get_user_id` jest użyte jako zależność FastAPI w
`matrix_workspace.py:484` — bez niego nie ma też autoryzacji sesji.

### W2. `requirements.txt` pomija 21 z 34 używanych pakietów

Brakuje: `aiohttp`, `boto3`, `beautifulsoup4`, `camelot-py`, `chromadb`, `python-dotenv`,
`easyocr`, `mpi4py`, `paddleocr`, `pdf2image`, `plotly`, `psutil`, `psycopg2-binary`,
`pydantic`, `pytesseract`, `qdrant-client`, `redis`, `sentence-transformers`, `streamlit`,
`surya-ocr`, `Wand` (plus nieistniejący `stack_auth`).

Skutek: `pip install -r requirements.txt && python app.py` kończy się `ModuleNotFoundError`
na `dotenv` już przy pierwszym imporcie.

W drugą stronę — cztery przypięte pakiety nie są przez nic importowane:
`tensorflow==2.20.0`, `scikit-learn`, `scikit-image`, `flask`, `jupyter`. TensorFlow to
ok. 600 MB w obrazie, którego nikt nie używa (a jednoczesna instalacja TF 2.20 i Torch 2.8
to typowe źródło konfliktu wersji `numpy`/`protobuf`).

### W3. Build obrazu prawdopodobnie nie przechodzi — `libgl1-mesa-glx`

`Dockerfile:12` instaluje `libgl1-mesa-glx`. Pakiet został usunięty z Debiana 12
(bookworm), na którym bazuje `python:3.12-slim`; w tym środowisku `apt-cache policy
libgl1-mesa-glx` zwraca `Candidate: (none)`. Zamiennikiem jest `libgl1`. Cała warstwa
`apt-get install` kończy się wtedy błędem i build się zatrzymuje.

Nie udało się tego potwierdzić realnym buildem (brak demona Dockera w środowisku
diagnostycznym) — do sprawdzenia przez `docker build .` przed poprawką.

### W4. `docker-compose-matrix.yml` odwołuje się do 11 nieistniejących ścieżek

`Dockerfile.orchestrator`, `Dockerfile.ocr`, `Dockerfile.llama`, `Dockerfile.workspace`,
`./nginx/nginx.conf`, `./prometheus/prometheus.yml`, `./grafana/dashboards`,
`./init-scripts`, `./workspace-ui`, `./shared-workspace`, `/app/ocr_worker.py`.

`docker compose -f docker-compose-matrix.yml up` przerywa na pierwszym `build:`.
Osobno: montowanie `./orchestrator:/app` (linia 96) podstawia katalog — a w repo jest plik
`orchestrator.py`, nie katalog `orchestrator/`, więc Docker utworzy pusty katalog i przykryje
nim `/app` obrazu.

### W5. `deploy: replicas` bez Swarma jest ignorowane

`docker-compose-matrix.yml:118-126` deklaruje `replicas: 2` i limity CPU/pamięci dla
`ocr-tesseract`. `docker compose up` ignoruje sekcję `deploy` poza trybem Swarm — usługa
wystartuje w jednej instancji bez limitów. Albo wdrażać przez `docker stack deploy`
(jak robi `docker-swarm-deploy.sh`), albo przenieść limity na `cpus`/`mem_limit`.

---

## ŚREDNIE

**Ś1. `auto_commit.sh` — zaszyta ścieżka i ślepe `git add .`**
Linia 21 wchodzi w `/home/workerai-ii/Pulpit/docker ai/docker_ai`; na innej maszynie `cd`
zawodzi, a pętla i tak leci dalej i commituje w bieżącym katalogu. `git add .` co godzinę
bez whitelisty to mechanizm, którym poświadczenia z K1 najprawdopodobniej trafiły do repo.
Skrypt pushuje na sztywno do `feature/linux-setup`.

**Ś2. Puste `except:` w 8 plikach (19 wystąpień)**
`local_worker.py` (5), `control_gui.py` (4), `mpi_image_server.py` (3), `rag_system.py` (2),
`orchestrator.py` (2), po jednym w `quick_test.py`, `matrix_workspace.py`, `test_local_loop.py`.
Łapią też `KeyboardInterrupt` i `SystemExit` — procesy workerów będą ignorować Ctrl+C
i sygnały zatrzymania kontenera.

**Ś3. `.gitignore` ignoruje `.dockerignore`**
Ostatnia linia `.gitignore` to `.dockerignore`. Plik jest już śledzony, więc reguła nic nie
robi, ale przy świeżym klonie i odtworzeniu pliku zniknie on z indeksu. Wygląda na
przypadkowe dopisanie pod sekcją `# Docker`.

**Ś4. Klucz cache agenta oparty na `hash()`**
`app.py:153` — `hash(request.system_prompt)`. Python losuje ziarno hashowania stringów przy
starcie procesu (`PYTHONHASHSEED`), więc ten sam agent dostaje inny klucz po każdym
restarcie i przy każdym workerze uvicorna. Powinien być `hashlib.sha256(...).hexdigest()`.

**Ś5. `/health` zwraca zaszytą datę**
`app.py:63` — `{"status": "healthy", "timestamp": "2025-09-11"}`. Wartość jest stała,
więc probe nie odróżni żywego procesu od zamrożonego.

**Ś6. Montowanie `.:/app` przykrywa zainstalowany kod**
`docker-compose.yml:9` i `:20` montują katalog roboczy na `/app`, a Dockerfile ustawia
`USER app` po `chown`. Bind mount zachowuje właściciela z hosta (zwykle root), więc
zapisy z kontenera do `/app` polecą na `Permission denied`. Wolumen `/app/venv` jest
przy tym bez znaczenia — obraz nie tworzy venva, pakiety idą do systemowego site-packages.

**Ś7. `app.py:93` — `text: str` jako parametr zapytania**
`@app.post("/analyze-text")` z gołym `str` sprawia, że FastAPI oczekuje tekstu w query
stringu, nie w ciele żądania. Dla dłuższych tekstów oznacza to przekroczenie limitu URL.
To samo w `/db/execute` (`query: str`).

---

## Co jest w porządku

- Wszystkie 14 modułów Python kompiluje się bez błędów składni; 6 skryptów shell przechodzi
  `bash -n`.
- Dockerfile poprawnie tworzy użytkownika nieuprzywilejowanego i przełącza się na niego
  przed `CMD` — rzadkość w projektach tej wielkości.
- `.gitignore` prawidłowo wyklucza `.env`, `.env.local`, `.env.production`.
- Warstwa integracji Azure (`azure_ai_integration.py`) konsekwentnie czyta konfigurację
  z `os.getenv` i sprawdza obecność kluczy przed wywołaniem (linie 19, 43, 67).
- `docker-compose-matrix.yml` używa `${ZMIENNA}` dla poświadczeń zamiast literałów —
  to jest wzorzec, który powinien objąć resztę repo.

---

## Sugerowana kolejność napraw

1. **Rotacja hasła Neon** (K1) — niezależnie od reszty, natychmiast.
2. Usunięcie `/db/execute` lub zamknięcie go za auth (K2).
3. `shell=False` + listy argumentów w trzech modułach (K3).
4. Token dla Jupytera, wiązanie portów do `127.0.0.1`, reguły `ufw` w skryptach wdrożeniowych (K4).
5. Uzupełnienie `requirements.txt` i wycięcie nieużywanego TensorFlow (W2) — bez tego nic
   nie uruchomi się lokalnie.
6. `libgl1` zamiast `libgl1-mesa-glx` i weryfikacja `docker build .` (W3).
7. Dopisanie `stack_auth.py` albo wycięcie `matrix_workspace.py` z projektu (W1).
8. Uzupełnienie brakujących plików compose albo oznaczenie stacka Matrix jako szkicu (W4).

Punkty 1-4 zamykają wektory ataku. Punkty 5-6 przywracają możliwość uruchomienia projektu.
7-8 porządkują to, co obecnie jest kodem nieosiągalnym.
