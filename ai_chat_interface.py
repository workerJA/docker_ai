#!/usr/bin/env python3
"""
AI Chat Interface - Interfejs do komunikacji z różnymi agentami AI
"""

import os
import json
import asyncio
from typing import Dict, List, Optional, Any
from datetime import datetime
import requests

class AIAgentManager:
    """Menedżer agentów AI dla VS Code"""
    
    def __init__(self, config_path: str = "ai_agents_config.json"):
        self.config_path = config_path
        self.agents_config = self.load_config()
        self.active_agents = {}
        self.chat_history = []
        
    def load_config(self) -> Dict:
        """Wczytaj konfigurację agentów"""
        if os.path.exists(self.config_path):
            with open(self.config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {}
    
    def get_available_agents(self) -> List[str]:
        """Zwróć listę dostępnych agentów"""
        return list(self.agents_config.get("ai_agents", {}).keys())
    
    def get_agent_info(self, agent_id: str) -> Dict:
        """Pobierz informacje o agencie"""
        return self.agents_config.get("ai_agents", {}).get(agent_id, {})
    
    def initialize_agent(self, agent_id: str) -> bool:
        """Inicjalizuj agenta"""
        agent_info = self.get_agent_info(agent_id)
        if not agent_info:
            return False
        
        # Pobierz API key z ENV lub konfiguracji
        api_key = os.getenv(agent_info.get("api_key_env", ""))
        if not api_key:
            api_key = agent_info.get("api_key", "")
        
        if not api_key and agent_id != "ollama":  # Ollama nie wymaga klucza
            print(f"⚠️ Brak API key dla {agent_info.get('name')}")
            return False
        
        self.active_agents[agent_id] = {
            "info": agent_info,
            "api_key": api_key,
            "initialized": True
        }
        
        print(f"✅ Zainicjalizowano: {agent_info.get('name')}")
        return True
    
    async def send_to_agent(self, agent_id: str, message: str, context: Optional[str] = None) -> str:
        """Wyślij wiadomość do agenta"""
        if agent_id not in self.active_agents:
            if not self.initialize_agent(agent_id):
                return f"❌ Nie można zainicjalizować agenta: {agent_id}"
        
        agent = self.active_agents[agent_id]
        agent_info = agent["info"]
        
        # Przygotuj prompt
        full_prompt = message
        if context:
            full_prompt = f"Context:\n{context}\n\nQuestion: {message}"
        
        # Zapisz do historii
        self.chat_history.append({
            "timestamp": datetime.now().isoformat(),
            "agent": agent_id,
            "message": message,
            "context": context
        })
        
        # Symulacja odpowiedzi (w prawdziwej implementacji byłoby wywołanie API)
        response = await self._call_agent_api(agent_id, full_prompt)
        
        # Zapisz odpowiedź
        self.chat_history.append({
            "timestamp": datetime.now().isoformat(),
            "agent": agent_id,
            "response": response
        })
        
        return response
    
    async def _call_agent_api(self, agent_id: str, prompt: str) -> str:
        """Wywołaj API agenta (przykładowa implementacja)"""
        agent = self.active_agents[agent_id]
        agent_info = agent["info"]
        
        # Przykład dla Gemini
        if agent_id == "gemini":
            try:
                import google.generativeai as genai
                genai.configure(api_key=agent["api_key"])
                model = genai.GenerativeModel('gemini-pro')
                response = model.generate_content(prompt)
                return response.text
            except Exception as e:
                return f"Błąd Gemini: {str(e)}"
        
        # Przykład dla lokalnego Ollama
        elif agent_id == "ollama":
            try:
                response = requests.post(
                    f"{agent_info['endpoint']}/api/generate",
                    json={
                        "model": "codellama",
                        "prompt": prompt,
                        "stream": False
                    }
                )
                if response.status_code == 200:
                    return response.json().get("response", "")
                return f"Błąd Ollama: {response.status_code}"
            except Exception as e:
                return f"Błąd Ollama: {str(e)}"
        
        # Dla innych agentów - zwróć przykładową odpowiedź
        return f"[{agent_info.get('name')}] Odpowiedź na: {prompt[:50]}..."
    
    async def multi_agent_query(self, message: str, agents: List[str]) -> Dict[str, str]:
        """Zapytaj wielu agentów jednocześnie"""
        tasks = []
        for agent_id in agents:
            if agent_id in self.get_available_agents():
                tasks.append(self.send_to_agent(agent_id, message))
        
        responses = await asyncio.gather(*tasks)
        
        return {
            agent_id: response 
            for agent_id, response in zip(agents, responses)
        }
    
    def compare_responses(self, responses: Dict[str, str]) -> str:
        """Porównaj odpowiedzi różnych agentów"""
        comparison = "🔍 **Porównanie odpowiedzi agentów:**\n\n"
        
        for agent_id, response in responses.items():
            agent_name = self.get_agent_info(agent_id).get("name", agent_id)
            comparison += f"### {agent_name}\n"
            comparison += f"{response[:500]}...\n\n"
        
        return comparison
    
    def get_best_agent_for_task(self, task_type: str) -> str:
        """Wybierz najlepszego agenta dla zadania"""
        agent_selection = self.agents_config.get("agent_selection", {})
        
        task_mapping = {
            "code": "for_code_generation",
            "review": "for_code_review",
            "chat": "for_chat",
            "debug": "for_debugging",
            "docs": "for_documentation",
            "refactor": "for_refactoring",
            "test": "for_testing"
        }
        
        selection_key = task_mapping.get(task_type, "for_chat")
        return agent_selection.get(selection_key, "gemini")


class VSCodeAIChat:
    """Interfejs czatu AI dla VS Code"""
    
    def __init__(self):
        self.manager = AIAgentManager()
        self.current_agent = "gemini"
        self.context = None
        
    def list_agents(self):
        """Wyświetl dostępne agenty"""
        print("\n📋 **Dostępne agenty AI:**\n")
        
        for agent_id in self.manager.get_available_agents():
            info = self.manager.get_agent_info(agent_id)
            status = "✅" if self.manager.initialize_agent(agent_id) else "❌"
            print(f"{status} **{info.get('name')}** ({agent_id})")
            print(f"   Provider: {info.get('provider')}")
            print(f"   Models: {', '.join(info.get('models', []))}")
            print(f"   Features: {', '.join(info.get('features', []))}")
            print(f"   Extension: {info.get('vscode_extension', 'N/A')}")
            print()
    
    def switch_agent(self, agent_id: str):
        """Przełącz aktywnego agenta"""
        if agent_id in self.manager.get_available_agents():
            self.current_agent = agent_id
            print(f"✅ Przełączono na: {self.manager.get_agent_info(agent_id).get('name')}")
        else:
            print(f"❌ Nieznany agent: {agent_id}")
    
    def set_context(self, context: str):
        """Ustaw kontekst dla czatu"""
        self.context = context
        print("✅ Kontekst ustawiony")
    
    async def chat(self, message: str):
        """Wyślij wiadomość do aktywnego agenta"""
        print(f"\n💬 [{self.manager.get_agent_info(self.current_agent).get('name')}]")
        response = await self.manager.send_to_agent(
            self.current_agent, 
            message, 
            self.context
        )
        print(f"\n{response}")
    
    async def ask_all(self, message: str):
        """Zapytaj wszystkich agentów"""
        print("\n🤖 Pytanie do wszystkich agentów...\n")
        
        agents = ["gemini", "claude", "blackbox", "ollama"]
        responses = await self.manager.multi_agent_query(message, agents)
        
        comparison = self.manager.compare_responses(responses)
        print(comparison)
    
    def suggest_agent(self, task: str):
        """Sugeruj najlepszego agenta dla zadania"""
        suggested = self.manager.get_best_agent_for_task(task)
        info = self.manager.get_agent_info(suggested)
        
        print(f"\n💡 Sugerowany agent dla '{task}': **{info.get('name')}**")
        print(f"   Powód: {', '.join(info.get('features', []))}")


# Przykład użycia
async def main():
    chat = VSCodeAIChat()
    
    # Wyświetl dostępne agenty
    chat.list_agents()
    
    # Przełącz na Gemini
    chat.switch_agent("gemini")
    
    # Ustaw kontekst
    chat.set_context("Working on a Python web application")
    
    # Przykładowe zapytanie
    await chat.chat("How to optimize database queries?")
    
    # Zapytaj wielu agentów
    await chat.ask_all("What's the best way to implement caching?")
    
    # Sugeruj agenta
    chat.suggest_agent("code")
    chat.suggest_agent("review")


if __name__ == "__main__":
    # Uruchom przykład
    asyncio.run(main()