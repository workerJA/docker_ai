import os
from typing import Optional, Dict, Any
from dotenv import load_dotenv
import asyncio
import aiohttp
import json

load_dotenv()

class AzureAIFoundry:
    def __init__(self):
        self.endpoint = os.getenv('AZURE_AI_ENDPOINT')
        self.api_key = os.getenv('AZURE_AI_API_KEY')
        self.deployment_name = os.getenv('AZURE_OPENAI_DEPLOYMENT_NAME')
        self.api_version = os.getenv('AZURE_OPENAI_API_VERSION', '2024-02-01')
        
    async def deploy_model(self, model_id: str, deployment_name: str) -> Dict[str, Any]:
        """Deploy a model from Azure AI catalog"""
        if not self.endpoint or not self.api_key:
            return {"error": "Azure AI credentials not configured"}
        
        url = f"{self.endpoint}/deployments"
        headers = {
            "api-key": self.api_key,
            "Content-Type": "application/json"
        }
        
        payload = {
            "model": model_id,
            "name": deployment_name,
            "sku": {
                "name": "Standard",
                "capacity": 1
            }
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.post(url, headers=headers, json=payload) as response:
                return await response.json()
    
    async def chat_completion(self, messages: list, **kwargs) -> Dict[str, Any]:
        """Send chat completion request to Azure OpenAI"""
        if not all([self.endpoint, self.api_key, self.deployment_name]):
            return {"error": "Azure OpenAI not fully configured"}
        
        url = f"{self.endpoint}/openai/deployments/{self.deployment_name}/chat/completions?api-version={self.api_version}"
        headers = {
            "api-key": self.api_key,
            "Content-Type": "application/json"
        }
        
        payload = {
            "messages": messages,
            "temperature": kwargs.get("temperature", 0.7),
            "max_tokens": kwargs.get("max_tokens", 800),
            "top_p": kwargs.get("top_p", 0.95),
            "frequency_penalty": kwargs.get("frequency_penalty", 0),
            "presence_penalty": kwargs.get("presence_penalty", 0),
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.post(url, headers=headers, json=payload) as response:
                return await response.json()
    
    async def list_models(self) -> Dict[str, Any]:
        """List available models in Azure AI catalog"""
        if not self.endpoint or not self.api_key:
            return {"error": "Azure AI credentials not configured"}
        
        url = f"{self.endpoint}/models"
        headers = {
            "api-key": self.api_key,
            "Content-Type": "application/json"
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=headers) as response:
                return await response.json()
    
    async def test_playground(self, prompt: str) -> Dict[str, Any]:
        """Test model in playground mode"""
        messages = [
            {"role": "system", "content": "You are a helpful AI assistant."},
            {"role": "user", "content": prompt}
        ]
        return await self.chat_completion(messages)

class AzureAIAgent:
    def __init__(self, agent_name: str, system_prompt: str):
        self.agent_name = agent_name
        self.system_prompt = system_prompt
        self.ai_client = AzureAIFoundry()
        self.conversation_history = []
        
    async def process(self, user_input: str) -> str:
        """Process user input with agent context"""
        messages = [
            {"role": "system", "content": self.system_prompt}
        ]
        messages.extend(self.conversation_history)
        messages.append({"role": "user", "content": user_input})
        
        response = await self.ai_client.chat_completion(messages)
        
        if "error" in response:
            return f"Agent Error: {response['error']}"
        
        assistant_message = response['choices'][0]['message']['content']
        
        self.conversation_history.append({"role": "user", "content": user_input})
        self.conversation_history.append({"role": "assistant", "content": assistant_message})
        
        if len(self.conversation_history) > 20:
            self.conversation_history = self.conversation_history[-20:]
        
        return assistant_message

if __name__ == "__main__":
    async def test():
        ai = AzureAIFoundry()
        
        print("Testing Azure AI Foundry integration...")
        
        models = await ai.list_models()
        print(f"Available models: {json.dumps(models, indent=2)}")
        
        if not models.get("error"):
            response = await ai.test_playground("Hello, Azure AI!")
            print(f"Playground response: {json.dumps(response, indent=2)}")
        
        agent = AzureAIAgent(
            agent_name="Support Agent",
            system_prompt="You are a helpful support agent for a tech company."
        )
        
        agent_response = await agent.process("How do I reset my password?")
        print(f"Agent response: {agent_response}")
    
    asyncio.run(test())