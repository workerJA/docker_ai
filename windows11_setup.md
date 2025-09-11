# Windows 11 - Azure AI Setup Guide

## Instalacja na Windows 11

### 1. Wymagania systemowe
- Windows 11 (64-bit)
- WSL2 (Windows Subsystem for Linux)
- Docker Desktop for Windows
- Python 3.12+
- Visual Studio Code

### 2. Instalacja WSL2
```powershell
# PowerShell jako Administrator
wsl --install
wsl --set-default-version 2
wsl --install -d Ubuntu-22.04
```

### 3. Docker Desktop
1. Pobierz: https://www.docker.com/products/docker-desktop/
2. Zainstaluj z opcją WSL2 backend
3. Włącz integrację z WSL2 w Settings

### 4. Python Environment
```powershell
# W PowerShell
winget install Python.Python.3.12
python -m pip install --upgrade pip
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
```

### 5. Azure CLI dla Windows
```powershell
# Instalacja Azure CLI
winget install Microsoft.AzureCLI

# Logowanie
az login

# Tworzenie zasobów
az group create --name ai-resources --location eastus
az cognitiveservices account create \
    --name my-ai-service \
    --resource-group ai-resources \
    --kind OpenAI \
    --sku S0 \
    --location eastus
```

### 6. Visual Studio Code Extensions
```powershell
# Instalacja rozszerzeń
code --install-extension ms-python.python
code --install-extension ms-vscode-remote.remote-wsl
code --install-extension ms-azuretools.vscode-docker
code --install-extension ms-toolsai.vscode-ai-foundry
code --install-extension ms-vscode.azure-account
```

### 7. Konfiguracja środowiska Windows

#### A. Zmienne środowiskowe (System Properties)
1. Win + X → System → Advanced system settings
2. Environment Variables → New:
   - `AZURE_AI_ENDPOINT`
   - `AZURE_AI_API_KEY`
   - `DATABASE_URL`

#### B. Windows Terminal Profile
```json
{
    "profiles": {
        "defaults": {
            "font": {
                "face": "Cascadia Code",
                "size": 12
            }
        },
        "list": [
            {
                "name": "Docker AI Dev",
                "commandline": "wsl.exe -d Ubuntu-22.04",
                "startingDirectory": "//wsl$/Ubuntu-22.04/home/user/docker_ai",
                "icon": "🤖"
            }
        ]
    }
}
```

### 8. GPU Support (NVIDIA CUDA na Windows 11)
```powershell
# Sprawdź wsparcie GPU
wsl cat /proc/version

# Instalacja CUDA Toolkit
# Pobierz z: https://developer.nvidia.com/cuda-downloads

# W WSL2
sudo apt-get update
sudo apt-get install nvidia-cuda-toolkit

# Test GPU w Python
python -c "import torch; print(torch.cuda.is_available())"
```

### 9. Uruchomienie aplikacji

#### Opcja 1: Native Windows
```powershell
# PowerShell
cd C:\Users\YourName\docker_ai
.\venv\Scripts\activate
python app.py
```

#### Opcja 2: WSL2
```bash
# W Ubuntu WSL2
cd ~/docker_ai
source venv/bin/activate
python app.py
```

#### Opcja 3: Docker Desktop
```powershell
# PowerShell
docker-compose up -d
docker logs docker_ai_app
```

### 10. Integracja z Azure DevOps
```yaml
# azure-pipelines.yml
trigger:
- main

pool:
  vmImage: 'windows-latest'

steps:
- task: UsePythonVersion@0
  inputs:
    versionSpec: '3.12'
    
- script: |
    python -m pip install --upgrade pip
    pip install -r requirements.txt
  displayName: 'Install dependencies'
  
- task: AzureCLI@2
  inputs:
    azureSubscription: 'Your-Subscription'
    scriptType: 'ps'
    scriptLocation: 'inlineScript'
    inlineScript: |
      az cognitiveservices account keys list --name my-ai-service --resource-group ai-resources
```

### 11. Windows Security & Firewall
```powershell
# Zezwól na port 8000 dla API
New-NetFirewallRule -DisplayName "Docker AI API" -Direction Inbound -Protocol TCP -LocalPort 8000 -Action Allow

# Windows Defender exclusions
Add-MpPreference -ExclusionPath "C:\Users\YourName\docker_ai"
Add-MpPreference -ExclusionProcess "python.exe"
```

### 12. Troubleshooting Windows 11

#### Problem: WSL2 nie działa
```powershell
# Enable features
dism.exe /online /enable-feature /featurename:Microsoft-Windows-Subsystem-Linux /all /norestart
dism.exe /online /enable-feature /featurename:VirtualMachinePlatform /all /norestart

# Restart i update
wsl --update
```

#### Problem: Docker Desktop nie startuje
```powershell
# Reset Docker
& "C:\Program Files\Docker\Docker\DockerCli.exe" -SwitchDaemon
net stop com.docker.service
net start com.docker.service
```

#### Problem: Python packages nie instalują się
```powershell
# Użyj Microsoft Store Python
winget uninstall Python.Python.3.12
# Zainstaluj z Microsoft Store

# Lub użyj Anaconda
winget install Anaconda.Anaconda3
```

### 13. Performance Optimization dla Windows 11
```powershell
# .wslconfig w %USERPROFILE%
[wsl2]
memory=8GB
processors=4
swap=4GB
localhostForwarding=true

# Docker Desktop settings.json
{
  "memoryMiB": 4096,
  "cpus": 4,
  "diskSizeMiB": 65536
}
```

### 14. Backup & Sync
```powershell
# Backup WSL2
wsl --export Ubuntu-22.04 docker_ai_backup.tar

# Sync z OneDrive
mklink /D "C:\Users\YourName\OneDrive\docker_ai" "C:\Users\YourName\docker_ai"
```

## Quick Start dla Windows 11
```powershell
# 1. Clone repo
git clone https://github.com/workerJA/docker_ai.git
cd docker_ai

# 2. Setup Python
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt

# 3. Configure Azure
az login
$env:AZURE_AI_ENDPOINT = "your-endpoint"
$env:AZURE_AI_API_KEY = "your-key"

# 4. Run
python app.py

# 5. Test
Invoke-RestMethod -Uri "http://localhost:8000/" -Method Get
```