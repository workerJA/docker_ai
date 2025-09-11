#!/usr/bin/env python3
"""
Darmowe alternatywy dla Azure AI - bez karty kredytowej
"""
import os
import asyncio
import aiohttp
import json
from typing import Optional, Dict, Any
from dotenv import load_dotenv

load_dotenv()

class FreeAIProviders:
    """Darmowe API AI które nie wymagają karty kredytowej"""
    
    def __init__(self):
        self.providers = {
            "huggingface": {
                "api_key": os.getenv('HUGGINGFACE_API_KEY'),
                "base_url": "https://api-inference.huggingface.co/models/",
                "models": {
                    "chat": "microsoft/DialoGPT-medium",
                    "gpt2": "gpt2",
                    "llama": "meta-llama/Llama-2-7b-chat-hf",
                    "mistral": "mistralai/Mistral-7B-Instruct-v0.1",
                    "polish": "allegro/herbert-large-cased"
                }
            },
            "groq": {
                "api_key": os.getenv('GROQ_API_KEY'),
                "base_url": "https://api.groq.com/openai/v1/",
                "models": ["llama2-70b-4096", "mixtral-8x7b-32768"]
            },
            "together": {
                "api_key": os.getenv('TOGETHER_API_KEY'),
                "base_url": "https://api.together.xyz/v1/",
                "models": ["togethercomputer/llama-2-7b-chat"]
            }
        }
    
    async def huggingface_inference(self, text: str, model: str = "gpt2") -> Dict[str, Any]:
        """
        HuggingFace Inference API - DARMOWE bez karty
        1. Zarejestruj się na: https://huggingface.co/join
        2. Wygeneruj token: https://huggingface.co/settings/tokens
        3. Dodaj do .env: HUGGINGFACE_API_KEY=your_token
        """
        if not self.providers["huggingface"]["api_key"]:
            return {
                "error": "Brak klucza HuggingFace",
                "instruction": """
                1. Zarejestruj się na: https://huggingface.co/join
                2. Przejdź do: https://huggingface.co/settings/tokens
                3. Kliknij 'New token' i skopiuj
                4. Dodaj do .env: HUGGINGFACE_API_KEY=twój_token
                """
            }
        
        model_url = self.providers["huggingface"]["models"].get(model, model)
        url = f"{self.providers['huggingface']['base_url']}{model_url}"
        
        headers = {
            "Authorization": f"Bearer {self.providers['huggingface']['api_key']}"
        }
        
        payload = {"inputs": text}
        
        async with aiohttp.ClientSession() as session:
            async with session.post(url, headers=headers, json=payload) as response:
                return await response.json()
    
    async def groq_chat(self, messages: list, model: str = "llama2-70b-4096") -> Dict[str, Any]:
        """
        Groq Cloud - DARMOWE, bardzo szybkie
        1. Zarejestruj się na: https://console.groq.com/signup
        2. Wygeneruj klucz API
        3. Dodaj do .env: GROQ_API_KEY=your_key
        """
        if not self.providers["groq"]["api_key"]:
            return {
                "error": "Brak klucza Groq",
                "instruction": """
                1. Zarejestruj się na: https://console.groq.com/signup
                2. Przejdź do API Keys
                3. Wygeneruj nowy klucz
                4. Dodaj do .env: GROQ_API_KEY=twój_klucz
                """
            }
        
        url = f"{self.providers['groq']['base_url']}chat/completions"
        
        headers = {
            "Authorization": f"Bearer {self.providers['groq']['api_key']}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "model": model,
            "messages": messages,
            "temperature": 0.7,
            "max_tokens": 1024
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.post(url, headers=headers, json=payload) as response:
                return await response.json()
    
    def get_free_options(self) -> str:
        """Zwraca listę darmowych opcji AI"""
        return """
        🆓 DARMOWE OPCJE AI (bez karty kredytowej):
        
        1. 🤗 HuggingFace (NAJŁATWIEJSZE)
           - Link: https://huggingface.co/join
           - Limity: 30,000 requests/miesiąc za darmo
           - Modele: GPT-2, DialoGPT, Llama 2, Mistral
           
        2. ⚡ Groq Cloud (NAJSZYBSZE)
           - Link: https://console.groq.com/signup
           - Limity: Darmowy tier z szybkimi modelami
           - Modele: Llama 2 70B, Mixtral 8x7B
           
        3. 🦙 Ollama (LOKALNE)
           - Link: https://ollama.ai
           - Działa całkowicie offline na Twoim komputerze
           - Modele: Llama 2, Mistral, CodeLlama
           
        4. 🌐 Google Colab + Transformers (DARMOWE GPU)
           - Link: https://colab.research.google.com
           - Darmowe GPU do uruchamiania modeli
           
        5. 🔥 Together AI
           - Link: https://api.together.xyz
           - $25 darmowych kredytów przy rejestracji
           
        6. 🚀 Replicate
           - Link: https://replicate.com
           - Darmowy tier dla deweloperów
        """

class LocalLLM:
    """Integracja z Ollama - lokalne modele AI"""
    
    def __init__(self):
        self.base_url = "http://localhost:11434"
    
    async def install_ollama(self) -> str:
        """Instrukcje instalacji Ollama"""
        return """
        🦙 INSTALACJA OLLAMA (działa lokalnie, bez internetu):
        
        Linux/WSL:
        curl -fsSL https://ollama.ai/install.sh | sh
        
        Następnie uruchom model:
        ollama run llama2
        ollama run mistral
        ollama run codellama
        
        API będzie dostępne na: http://localhost:11434
        """
    
    async def chat(self, model: str, messages: list) -> Dict[str, Any]:
        """Chat z lokalnym modelem Ollama"""
        url = f"{self.base_url}/api/chat"
        
        payload = {
            "model": model,
            "messages": messages,
            "stream": False
        }
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(url, json=payload) as response:
                    return await response.json()
        except aiohttp.ClientConnectorError:
            return {
                "error": "Ollama nie jest uruchomiona",
                "instruction": await self.install_ollama()
            }

# Przykład użycia
async def test_free_providers():
    providers = FreeAIProviders()
    
    # Test HuggingFace
    print("Testing HuggingFace...")
    result = await providers.huggingface_inference("Hello, how are you?")
    print(f"HuggingFace: {result}")
    
    # Test Groq
    print("\nTesting Groq...")
    messages = [{"role": "user", "content": "Hello!"}]
    result = await providers.groq_chat(messages)
    print(f"Groq: {result}")
    
    # Test Ollama
    print("\nTesting Ollama (local)...")
    ollama = LocalLLM()
    messages = [{"role": "user", "content": "Hello!"}]
    result = await ollama.chat("llama2", messages)
    print(f"Ollama: {result}")

if __name__ == "__main__":
    free_ai = FreeAIProviders()
    print(free_ai.get_free_options())
    
    # Uncomment to test
    # asyncio.run(test_free_providers())