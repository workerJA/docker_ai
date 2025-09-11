from fastapi import FastAPI, File, UploadFile
from fastapi.responses import JSONResponse
import numpy as np
import cv2
from PIL import Image
import io
import torch
from transformers import pipeline

app = FastAPI(title="AI Docker App", description="Przykład aplikacji AI w kontenerze Docker")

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
        "message": "AI Docker App is running!",
        "gpu_available": torch.cuda.is_available(),
        "device": "GPU" if torch.cuda.is_available() else "CPU"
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

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
