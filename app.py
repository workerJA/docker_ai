from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
import numpy as np
import cv2
from PIL import Image
import io
import torch
from transformers import pipeline
import asyncio
from azure_ai_integration import AzureAIFoundry, AzureAIAgent
import psycopg2
import os
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(
    title="AI Docker App with Azure AI Foundry", 
    description="AI application with Azure AI Foundry, Neon DB, and Stack Auth integration",
    version="2.0.0"
)

class ChatRequest(BaseModel):
    message: str
    temperature: float = 0.7
    max_tokens: int = 800

class AgentRequest(BaseModel):
    agent_name: str
    system_prompt: str
    user_input: str

azure_ai = AzureAIFoundry()
agents = {}

# Sprawdź dostępność GPU
device = 0 if torch.cuda.is_available() else -1
print(f"Using device: {'GPU' if device == 0 else 'CPU'}")

# Inicjalizuj model analizy sentymentu (przykład)
try:
    sentiment_analyzer = pipeline("sentiment-analysis", device=device)
except Exception as e:
    print(f"Error loading sentiment model: {e}")
    sentiment_analyzer = None

@app.get("/")
async def root():
    return {
        "message": "AI Docker App with Azure AI Foundry is running!",
        "gpu_available": torch.cuda.is_available(),
        "device": "GPU" if torch.cuda.is_available() else "CPU",
        "integrations": {
            "azure_ai": bool(os.getenv('AZURE_AI_ENDPOINT')),
            "neon_db": bool(os.getenv('DATABASE_URL')),
            "stack_auth": bool(os.getenv('STACK_SECRET_SERVER_KEY'))
        }
    }

@app.get("/health")
async def health_check():
    return {"status": "healthy", "timestamp": "2025-09-11"}

@app.post("/analyze-image")
async def analyze_image(file: UploadFile = File(...)):
    """
    Przykład analizy obrazu - zwraca podstawowe informacje
    """
    try:
        # Odczytaj obraz
        contents = await file.read()
        image = Image.open(io.BytesIO(contents))

        # Konwertuj do numpy array
        img_array = np.array(image)

        # Podstawowa analiza
        height, width = img_array.shape[:2]
        channels = img_array.shape[2] if len(img_array.shape) > 2 else 1

        return {
            "filename": file.filename,
            "size": f"{width}x{height}",
            "channels": channels,
            "format": image.format,
            "mode": image.mode
        }
    except Exception as e:
        return JSONResponse(status_code=400, content={"error": str(e)})

@app.post("/analyze-text")
async def analyze_text(text: str):
    """
    Przykład analizy tekstu z wykorzystaniem transformers
    """
    if not sentiment_analyzer:
        return JSONResponse(status_code=500, content={"error": "Model not available"})

    try:
        result = sentiment_analyzer(text)
        return {
            "text": text,
            "sentiment": result[0]["label"],
            "confidence": round(result[0]["score"], 4)
        }
    except Exception as e:
        return JSONResponse(status_code=400, content={"error": str(e)})

@app.get("/numpy-test")
async def numpy_test():
    """
    Test działania NumPy
    """
    arr = np.random.rand(100, 100)
    return {
        "array_shape": arr.shape,
        "mean": float(np.mean(arr)),
        "std": float(np.std(arr))
    }

@app.post("/azure/chat")
async def azure_chat(request: ChatRequest):
    """Send chat request to Azure OpenAI"""
    messages = [
        {"role": "system", "content": "You are a helpful AI assistant."},
        {"role": "user", "content": request.message}
    ]
    
    response = await azure_ai.chat_completion(
        messages=messages,
        temperature=request.temperature,
        max_tokens=request.max_tokens
    )
    
    if "error" in response:
        raise HTTPException(status_code=503, detail=response["error"])
    
    return {
        "response": response['choices'][0]['message']['content'],
        "usage": response.get('usage', {})
    }

@app.get("/azure/models")
async def list_azure_models():
    """List available Azure AI models"""
    models = await azure_ai.list_models()
    return models

@app.post("/azure/agent")
async def create_agent(request: AgentRequest):
    """Create and interact with an Azure AI agent"""
    agent_key = f"{request.agent_name}_{hash(request.system_prompt)}"
    
    if agent_key not in agents:
        agents[agent_key] = AzureAIAgent(
            agent_name=request.agent_name,
            system_prompt=request.system_prompt
        )
    
    response = await agents[agent_key].process(request.user_input)
    
    return {
        "agent_name": request.agent_name,
        "response": response
    }

@app.get("/db/test")
async def test_database():
    """Test Neon database connection"""
    try:
        conn = psycopg2.connect(os.getenv('DATABASE_URL'))
        cur = conn.cursor()
        cur.execute('SELECT version()')
        version = cur.fetchone()[0]
        cur.execute('SELECT current_database(), current_user')
        db_info = cur.fetchone()
        conn.close()
        
        return {
            "status": "connected",
            "version": version,
            "database": db_info[0],
            "user": db_info[1]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/db/execute")
async def execute_query(query: str):
    """Execute a query on Neon database"""
    try:
        conn = psycopg2.connect(os.getenv('DATABASE_URL'))
        cur = conn.cursor()
        cur.execute(query)
        
        if query.strip().upper().startswith('SELECT'):
            results = cur.fetchall()
            columns = [desc[0] for desc in cur.description] if cur.description else []
            conn.close()
            return {"columns": columns, "data": results}
        else:
            conn.commit()
            affected_rows = cur.rowcount
            conn.close()
            return {"affected_rows": affected_rows}
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv('APP_PORT', 8000))
    host = os.getenv('APP_HOST', '0.0.0.0')
    uvicorn.run(app, host=host, port=port)
