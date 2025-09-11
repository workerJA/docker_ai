# Azure AI Foundry Setup Guide

## Kroki do uzyskania danych Azure AI:

### 1. Utwórz konto Azure (jeśli nie masz)
- Przejdź do: https://azure.microsoft.com/free/
- Zarejestruj się za darmo (otrzymasz $200 kredytów na 30 dni)

### 2. Utwórz zasób Azure OpenAI
1. Zaloguj się do Azure Portal: https://portal.azure.com
2. Kliknij "Create a resource" (Utwórz zasób)
3. Wyszukaj "Azure OpenAI"
4. Kliknij "Create"
5. Wypełnij formularz:
   - **Subscription**: Wybierz swoją subskrypcję
   - **Resource group**: Utwórz nową lub wybierz istniejącą
   - **Region**: East US, West Europe lub inna dostępna
   - **Name**: np. "my-ai-foundry"
   - **Pricing tier**: Standard S0

### 3. Deploy modelu
1. Po utworzeniu zasobu, przejdź do niego
2. W menu po lewej wybierz "Model deployments"
3. Kliknij "Create new deployment"
4. Wybierz model:
   - **gpt-4**: Najnowszy model GPT-4
   - **gpt-35-turbo**: Szybszy i tańszy
   - **text-embedding-ada-002**: Do embeddingów
5. Nadaj nazwę deployment, np. "gpt4-deployment"

### 4. Pobierz dane dostępowe
1. W zasobie Azure OpenAI przejdź do "Keys and Endpoint"
2. Skopiuj:
   - **Endpoint**: np. `https://my-ai-foundry.openai.azure.com/`
   - **Key 1** lub **Key 2**: Twój klucz API

### 5. Alternatywa - Azure AI Studio
1. Przejdź do: https://ai.azure.com
2. Zaloguj się kontem Azure
3. Utwórz nowy projekt
4. W projekcie znajdziesz:
   - Model catalog (katalog modeli)
   - Playground do testowania
   - Deployment options

## Przykładowe wartości do .env:

```env
# Azure AI Configuration
AZURE_AI_ENDPOINT=https://your-resource-name.openai.azure.com/
AZURE_AI_API_KEY=your-api-key-here
AZURE_OPENAI_DEPLOYMENT_NAME=gpt4-deployment
AZURE_OPENAI_API_VERSION=2024-02-01
```

## Testowanie połączenia:

```python
import os
from azure_ai_integration import AzureAIFoundry

# Test połączenia
ai = AzureAIFoundry()
response = await ai.test_playground("Hello Azure!")
print(response)
```

## Darmowe opcje:

### 1. Azure Free Account
- $200 kredytów na 30 dni
- 12 miesięcy darmowych usług
- Link: https://azure.microsoft.com/free/

### 2. Azure for Students
- $100 kredytów bez karty kredytowej
- Link: https://azure.microsoft.com/free/students/

### 3. Visual Studio Dev Essentials
- Darmowe kredyty Azure
- Link: https://visualstudio.microsoft.com/dev-essentials/

## Ważne linki:
- Azure Portal: https://portal.azure.com
- Azure AI Studio: https://ai.azure.com
- Azure OpenAI Documentation: https://learn.microsoft.com/azure/ai-services/openai/
- Pricing Calculator: https://azure.microsoft.com/pricing/calculator/