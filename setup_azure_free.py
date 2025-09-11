#!/usr/bin/env python3
"""
Skrypt do automatycznego setupu Azure AI z darmowym kontem
"""
import webbrowser
import time
import os
from pathlib import Path

def setup_azure_free():
    print("🚀 Azure AI Foundry - Setup Wizard")
    print("=" * 50)
    
    steps = [
        {
            "title": "Krok 1: Utwórz darmowe konto Azure",
            "url": "https://azure.microsoft.com/free/",
            "instruction": """
            1. Kliknij 'Start free'
            2. Zaloguj się kontem Microsoft lub utwórz nowe
            3. Wypełnij formularz rejestracji
            4. Otrzymasz $200 kredytów na 30 dni
            
            Naciśnij Enter gdy skończysz...
            """
        },
        {
            "title": "Krok 2: Przejdź do Azure Portal",
            "url": "https://portal.azure.com",
            "instruction": """
            1. Zaloguj się swoim kontem
            2. Kliknij 'Create a resource' (+ w lewym górnym rogu)
            3. Wyszukaj 'Azure OpenAI'
            4. Kliknij 'Create'
            
            Naciśnij Enter gdy będziesz na stronie tworzenia zasobu...
            """
        },
        {
            "title": "Krok 3: Utwórz zasób Azure OpenAI",
            "url": None,
            "instruction": """
            Wypełnij formularz:
            - Subscription: Wybierz swoją subskrypcję (Free Trial)
            - Resource group: Kliknij 'Create new' i nazwij np. 'ai-resources'
            - Region: Wybierz 'East US' lub 'West Europe'
            - Name: Wpisz unikalną nazwę, np. 'myai' + random liczby
            - Pricing tier: Standard S0
            
            Kliknij 'Review + create', a potem 'Create'
            Poczekaj aż zasób zostanie utworzony (około 1-2 minuty)
            
            Naciśnij Enter gdy zasób będzie gotowy...
            """
        },
        {
            "title": "Krok 4: Deploy modelu",
            "url": None,
            "instruction": """
            1. Przejdź do swojego zasobu Azure OpenAI
            2. W menu po lewej wybierz 'Model deployments'
            3. Kliknij 'Manage Deployments' - otworzy się Azure AI Studio
            4. Kliknij '+ Create new deployment'
            5. Wybierz model:
               - Dla GPT-4: wybierz 'gpt-4'
               - Dla szybszego/tańszego: wybierz 'gpt-35-turbo'
            6. Nazwij deployment np. 'gpt4-deployment'
            7. Kliknij 'Create'
            
            Naciśnij Enter gdy deployment będzie gotowy...
            """
        },
        {
            "title": "Krok 5: Pobierz klucze API",
            "url": None,
            "instruction": """
            1. Wróć do Azure Portal
            2. Przejdź do swojego zasobu Azure OpenAI
            3. W menu po lewej kliknij 'Keys and Endpoint'
            4. Skopiuj:
               - Endpoint (np. https://myai123.openai.azure.com/)
               - KEY 1 lub KEY 2
            
            Przygotuj te dane, zaraz je wpiszemy do konfiguracji.
            Naciśnij Enter aby kontynuować...
            """
        }
    ]
    
    for step in steps:
        print("\n" + "=" * 50)
        print(f"📋 {step['title']}")
        print("=" * 50)
        
        if step['url']:
            print(f"\n🌐 Otwieram: {step['url']}")
            webbrowser.open(step['url'])
            time.sleep(2)
        
        print(step['instruction'])
        input()
    
    print("\n" + "=" * 50)
    print("📝 Konfiguracja .env")
    print("=" * 50)
    
    endpoint = input("\n🔗 Wklej Azure Endpoint URL: ").strip()
    api_key = input("🔑 Wklej Azure API Key: ").strip()
    deployment = input("📦 Nazwa deployment (np. gpt4-deployment): ").strip()
    
    # Update .env file
    env_path = Path(".env")
    if env_path.exists():
        with open(env_path, 'r') as f:
            lines = f.readlines()
        
        # Update Azure configuration
        updated = False
        for i, line in enumerate(lines):
            if line.startswith('AZURE_AI_ENDPOINT='):
                lines[i] = f'AZURE_AI_ENDPOINT={endpoint}\n'
                updated = True
            elif line.startswith('AZURE_AI_API_KEY='):
                lines[i] = f'AZURE_AI_API_KEY={api_key}\n'
                updated = True
            elif line.startswith('AZURE_OPENAI_DEPLOYMENT_NAME='):
                lines[i] = f'AZURE_OPENAI_DEPLOYMENT_NAME={deployment}\n'
                updated = True
            elif line.startswith('AZURE_OPENAI_API_VERSION='):
                lines[i] = f'AZURE_OPENAI_API_VERSION=2024-02-01\n'
                updated = True
        
        with open(env_path, 'w') as f:
            f.writelines(lines)
        
        print("\n✅ Plik .env został zaktualizowany!")
    else:
        print("\n⚠️  Plik .env nie istnieje. Tworzę nowy...")
        with open(env_path, 'w') as f:
            f.write(f"""# Azure AI Configuration
AZURE_AI_ENDPOINT={endpoint}
AZURE_AI_API_KEY={api_key}
AZURE_OPENAI_DEPLOYMENT_NAME={deployment}
AZURE_OPENAI_API_VERSION=2024-02-01
""")
        print("✅ Plik .env został utworzony!")
    
    print("\n" + "=" * 50)
    print("🎉 Setup zakończony!")
    print("=" * 50)
    print("""
    Możesz teraz:
    1. Uruchomić API: python app.py
    2. Testować endpoint: POST /azure/chat
    3. Sprawdzić modele: GET /azure/models
    
    Przykład testu:
    curl -X POST http://localhost:8000/azure/chat \\
      -H "Content-Type: application/json" \\
      -d '{"message": "Hello Azure AI!"}'
    """)

if __name__ == "__main__":
    setup_azure_free()