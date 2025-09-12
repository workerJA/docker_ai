#!/usr/bin/env python3
"""
OCR Service - Lokalny endpoint dla OCR
Wielopoziomowy system OCR z lokalnymi modelami
"""

import os
import json
import base64
import time
from flask import Flask, request, jsonify
from datetime import datetime
import numpy as np
from PIL import Image
import io
import re

app = Flask(__name__)

# Konfiguracja modeli
OCR_MODELS = {
    'fast': {
        'name': 'PaddleOCR',
        'speed': '10-30ms',
        'accuracy': '95%',
        'ram': '500MB',
        'gpu': False
    },
    'medium': {
        'name': 'Florence-2',  
        'speed': '40-80ms',
        'accuracy': '96%',
        'ram': '1GB',
        'gpu': 'optional'
    },
    'deep': {
        'name': 'Mistral-OCR',
        'speed': '200-500ms', 
        'accuracy': '98.5%',
        'ram': '8GB',
        'gpu': True
    }
}

class FastOCR:
    """PaddleOCR - Ultra szybki OCR"""
    
    def __init__(self):
        try:
            from paddleocr import PaddleOCR
            self.ocr = PaddleOCR(
                use_angle_cls=True,
                lang='pl',
                use_gpu=False,
                show_log=False
            )
            self.available = True
        except:
            self.available = False
            print("⚠️ PaddleOCR nie zainstalowany. Użyj: pip install paddlepaddle paddleocr")
    
    def extract(self, image_path):
        """Szybka ekstrakcja podstawowych danych"""
        if not self.available:
            return {'error': 'PaddleOCR not available'}
        
        start_time = time.time()
        
        try:
            result = self.ocr.ocr(image_path, cls=True)
            
            extracted = {
                'page_number': None,
                'dates': [],
                'case_numbers': [],
                'names': [],
                'tables': [],
                'full_text': ""
            }
            
            full_text_lines = []
            
            for line in result[0] if result[0] else []:
                text = line[1][0]
                confidence = line[1][1]
                
                full_text_lines.append(text)
                
                if confidence > 0.9:
                    # Wykryj numer strony
                    if any(word in text.lower() for word in ['strona', 'page', 'str.']):
                        numbers = re.findall(r'\d+', text)
                        if numbers:
                            extracted['page_number'] = numbers[0]
                    
                    # Wykryj daty
                    date_patterns = [
                        r'\d{1,2}[.\-/]\d{1,2}[.\-/]\d{2,4}',
                        r'\d{4}[.\-/]\d{1,2}[.\-/]\d{1,2}',
                        r'\d{1,2}\s+(stycznia|lutego|marca|kwietnia|maja|czerwca|lipca|sierpnia|września|października|listopada|grudnia)\s+\d{4}'
                    ]
                    for pattern in date_patterns:
                        dates = re.findall(pattern, text, re.IGNORECASE)
                        extracted['dates'].extend(dates)
                    
                    # Wykryj sygnatury
                    case_pattern = r'[IVX]+\s*[A-Z]{1,3}\s*\d+/\d{2,4}'
                    cases = re.findall(case_pattern, text)
                    extracted['case_numbers'].extend(cases)
                    
                    # Wykryj nazwiska
                    name_pattern = r'\b[A-ZĄĆĘŁŃÓŚŹŻ][a-ząćęłńóśźż]+\s+[A-ZĄĆĘŁŃÓŚŹŻ][a-ząćęłńóśźż]+\b'
                    names = re.findall(name_pattern, text)
                    extracted['names'].extend(names[:5])  # Max 5 nazwisk
            
            extracted['full_text'] = '\n'.join(full_text_lines)
            extracted['processing_time'] = f"{(time.time() - start_time)*1000:.1f}ms"
            extracted['model'] = 'PaddleOCR'
            
            # Usuń duplikaty
            extracted['dates'] = list(set(extracted['dates']))
            extracted['case_numbers'] = list(set(extracted['case_numbers']))
            extracted['names'] = list(set(extracted['names']))
            
            return extracted
            
        except Exception as e:
            return {'error': str(e)}

class MediumOCR:
    """Florence-2 lub EasyOCR - Średni poziom"""
    
    def __init__(self):
        try:
            import easyocr
            self.reader = easyocr.Reader(['pl', 'en'], gpu=False)
            self.available = True
        except:
            self.available = False
            print("⚠️ EasyOCR nie zainstalowany. Użyj: pip install easyocr")
    
    def extract(self, image_path):
        """Dokładniejsza analiza z wykrywaniem struktury"""
        if not self.available:
            return {'error': 'EasyOCR not available'}
        
        start_time = time.time()
        
        try:
            result = self.reader.readtext(image_path)
            
            extracted = {
                'full_text': "",
                'paragraphs': [],
                'tables': [],
                'confidence_avg': 0,
                'layout': []
            }
            
            texts = []
            confidences = []
            
            for (bbox, text, confidence) in result:
                texts.append(text)
                confidences.append(confidence)
                
                # Zapisz layout
                extracted['layout'].append({
                    'text': text,
                    'confidence': confidence,
                    'position': bbox
                })
            
            extracted['full_text'] = '\n'.join(texts)
            extracted['confidence_avg'] = np.mean(confidences) if confidences else 0
            extracted['processing_time'] = f"{(time.time() - start_time)*1000:.1f}ms"
            extracted['model'] = 'EasyOCR'
            
            # Wykryj paragrafy
            current_paragraph = []
            for text in texts:
                if len(text) > 50:  # Dłuższy tekst = paragraf
                    if current_paragraph:
                        extracted['paragraphs'].append(' '.join(current_paragraph))
                    current_paragraph = [text]
                else:
                    current_paragraph.append(text)
            
            if current_paragraph:
                extracted['paragraphs'].append(' '.join(current_paragraph))
            
            return extracted
            
        except Exception as e:
            return {'error': str(e)}

class DeepOCR:
    """Mistral/Ollama - Głęboka analiza z AI"""
    
    def __init__(self):
        try:
            import ollama
            self.client = ollama
            # Sprawdź dostępne modele
            models = [m['name'] for m in self.client.list()['models']]
            
            # Preferowane modele do OCR
            ocr_models = ['llava:7b', 'bakllava:7b', 'llava:13b', 'mistral:7b']
            self.model = next((m for m in ocr_models if m in models), None)
            
            if self.model:
                self.available = True
                print(f"✅ Używam modelu: {self.model}")
            else:
                self.available = False
                print("⚠️ Brak modelu OCR w Ollama. Zainstaluj: ollama pull llava:7b")
        except:
            self.available = False
            print("⚠️ Ollama nie dostępna. Zainstaluj: https://ollama.ai")
    
    def extract(self, image_path):
        """Głęboka analiza z użyciem AI"""
        if not self.available:
            return {'error': 'Ollama OCR not available'}
        
        start_time = time.time()
        
        try:
            # Konwertuj obraz do base64
            with open(image_path, 'rb') as f:
                image_data = base64.b64encode(f.read()).decode()
            
            prompt = """Wykonaj dokładne OCR tego dokumentu prawnego.
            
            Zwróć w formacie JSON:
            {
                "full_text": "pełny tekst dokumentu",
                "metadata": {
                    "page_number": "numer strony",
                    "document_type": "typ dokumentu",
                    "date": "data dokumentu",
                    "case_number": "sygnatura sprawy"
                },
                "entities": {
                    "persons": ["lista osób"],
                    "organizations": ["lista organizacji"],
                    "locations": ["lista miejsc"]
                },
                "tables": ["zawartość tabel jeśli są"],
                "summary": "krótkie podsumowanie dokumentu"
            }"""
            
            response = self.client.generate(
                model=self.model,
                prompt=prompt,
                images=[image_data],
                format="json"
            )
            
            result = json.loads(response['response'])
            result['processing_time'] = f"{(time.time() - start_time)*1000:.1f}ms"
            result['model'] = self.model
            
            return result
            
        except Exception as e:
            return {'error': str(e)}

class TesseractOCR:
    """Tesseract - Klasyczny OCR jako fallback"""
    
    def __init__(self):
        try:
            import pytesseract
            from pytesseract import Output
            self.pytesseract = pytesseract
            self.Output = Output
            self.available = True
        except:
            self.available = False
            print("⚠️ Tesseract nie zainstalowany. Użyj: apt-get install tesseract-ocr")
    
    def extract(self, image_path):
        """Podstawowy OCR z Tesseract"""
        if not self.available:
            return {'error': 'Tesseract not available'}
        
        start_time = time.time()
        
        try:
            img = Image.open(image_path)
            
            # OCR z dodatkowymi danymi
            data = self.pytesseract.image_to_data(
                img, 
                lang='pol+eng',
                output_type=self.Output.DICT
            )
            
            # Podstawowy tekst
            text = self.pytesseract.image_to_string(img, lang='pol+eng')
            
            # Analiza confidence
            confidences = [float(c) for c in data['conf'] if int(c) > 0]
            avg_confidence = np.mean(confidences) if confidences else 0
            
            result = {
                'full_text': text,
                'confidence': f"{avg_confidence:.1f}%",
                'word_count': len([w for w in data['text'] if w.strip()]),
                'processing_time': f"{(time.time() - start_time)*1000:.1f}ms",
                'model': 'Tesseract'
            }
            
            return result
            
        except Exception as e:
            return {'error': str(e)}

# Inicjalizacja modeli
ocr_models = {
    'fast': FastOCR(),
    'medium': MediumOCR(),
    'deep': DeepOCR(),
    'tesseract': TesseractOCR()
}

@app.route('/health', methods=['GET'])
def health():
    """Health check z informacją o dostępnych modelach"""
    available_models = []
    for name, model in ocr_models.items():
        if hasattr(model, 'available') and model.available:
            available_models.append(name)
    
    return jsonify({
        'status': 'healthy',
        'service': 'OCR Service',
        'available_models': available_models,
        'models_info': OCR_MODELS,
        'timestamp': datetime.now().isoformat()
    })

@app.route('/ocr', methods=['POST'])
def perform_ocr():
    """Wykonaj OCR na obrazie"""
    try:
        # Pobierz obraz
        if 'image' in request.files:
            image = request.files['image']
            image_path = f"/tmp/{image.filename}"
            image.save(image_path)
        elif 'image_path' in request.json:
            image_path = request.json['image_path']
        elif 'image_base64' in request.json:
            # Dekoduj base64
            image_data = base64.b64decode(request.json['image_base64'])
            image = Image.open(io.BytesIO(image_data))
            image_path = '/tmp/temp_ocr.png'
            image.save(image_path)
        else:
            return jsonify({'error': 'No image provided'}), 400
        
        # Wybierz model
        model_type = request.json.get('model', 'auto')
        
        if model_type == 'auto':
            # Automatyczny wybór na podstawie jakości
            quality = check_image_quality(image_path)
            if quality > 0.8:
                model_type = 'fast'
            elif quality > 0.5:
                model_type = 'medium'
            else:
                model_type = 'deep'
        
        # Wykonaj OCR
        if model_type in ocr_models:
            result = ocr_models[model_type].extract(image_path)
        else:
            # Fallback do Tesseract
            result = ocr_models['tesseract'].extract(image_path)
        
        result['selected_model'] = model_type
        
        # Cleanup
        if os.path.exists(image_path) and 'tmp' in image_path:
            os.remove(image_path)
        
        return jsonify(result)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/ocr/batch', methods=['POST'])
def batch_ocr():
    """Przetwarzaj wiele obrazów"""
    try:
        data = request.json
        images = data.get('images', [])
        model_type = data.get('model', 'fast')
        
        results = []
        for image_data in images:
            # Process each image
            if 'base64' in image_data:
                img_bytes = base64.b64decode(image_data['base64'])
                img = Image.open(io.BytesIO(img_bytes))
                image_path = f'/tmp/batch_{len(results)}.png'
                img.save(image_path)
                
                result = ocr_models[model_type].extract(image_path)
                result['image_id'] = image_data.get('id', len(results))
                results.append(result)
                
                os.remove(image_path)
        
        return jsonify({
            'results': results,
            'count': len(results),
            'model': model_type
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/ocr/compare', methods=['POST'])
def compare_models():
    """Porównaj wyniki różnych modeli OCR"""
    try:
        # Pobierz obraz
        if 'image' in request.files:
            image = request.files['image']
            image_path = f"/tmp/{image.filename}"
            image.save(image_path)
        else:
            return jsonify({'error': 'No image provided'}), 400
        
        results = {}
        
        # Testuj każdy dostępny model
        for name, model in ocr_models.items():
            if hasattr(model, 'available') and model.available:
                results[name] = model.extract(image_path)
        
        # Cleanup
        if os.path.exists(image_path):
            os.remove(image_path)
        
        return jsonify({
            'comparison': results,
            'best_model': select_best_result(results)
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

def check_image_quality(image_path):
    """Sprawdź jakość obrazu"""
    try:
        img = Image.open(image_path).convert('L')
        img_array = np.array(img)
        
        # Kontrast
        contrast = img_array.std() / 100
        
        # Rozmiar
        size_factor = min(1.0, (img.width * img.height) / (1920 * 1080))
        
        # Jakość 0-1
        quality = (contrast + size_factor) / 2
        
        return min(1.0, quality)
    except:
        return 0.5

def select_best_result(results):
    """Wybierz najlepszy wynik OCR"""
    best_model = None
    best_score = 0
    
    for model, result in results.items():
        if 'error' not in result:
            # Oblicz score na podstawie ilości wydobytego tekstu
            score = len(result.get('full_text', ''))
            if score > best_score:
                best_score = score
                best_model = model
    
    return best_model

if __name__ == '__main__':
    print("""
    ╔══════════════════════════════════════════════════════╗
    ║     LOCAL OCR SERVICE                               ║
    ║     Multi-Model OCR Engine                          ║
    ╚══════════════════════════════════════════════════════╝
    
    🔍 Dostępne modele:
       - fast (PaddleOCR): 10-30ms
       - medium (EasyOCR): 40-80ms  
       - deep (Ollama): 200-500ms
       - tesseract: Fallback
    
    📡 Endpoint: http://localhost:5004/ocr
    
    """)
    
    app.run(host='0.0.0.0', port=5004, debug=False)