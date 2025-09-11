#!/usr/bin/env python3
"""
Advanced Linux OCR Tools - Better alternatives to cloud services
Zaawansowane narzędzia OCR dla Linux - lepsze alternatywy
"""
import os
import subprocess
import asyncio
from typing import List, Dict, Any, Optional
import json
from pathlib import Path

class LinuxOCREngines:
    """Multi-engine OCR for Linux with fallback support"""
    
    def __init__(self):
        self.engines = {
            "tesseract": {
                "installed": self._check_command("tesseract"),
                "install": "sudo apt-get install tesseract-ocr tesseract-ocr-pol tesseract-ocr-eng",
                "languages": ["pol", "eng", "deu", "fra", "rus"],
                "priority": 1
            },
            "easyocr": {
                "installed": self._check_python_module("easyocr"),
                "install": "pip install easyocr",
                "languages": ["pl", "en", "de", "fr", "ru"],
                "priority": 2
            },
            "paddleocr": {
                "installed": self._check_python_module("paddleocr"),
                "install": "pip install paddlepaddle paddleocr",
                "languages": ["ch", "en", "ml"],  # Multi-language
                "priority": 3
            },
            "ocrmypdf": {
                "installed": self._check_command("ocrmypdf"),
                "install": "sudo apt-get install ocrmypdf",
                "priority": 4
            },
            "surya": {  # New layout-aware OCR
                "installed": self._check_python_module("surya"),
                "install": "pip install surya-ocr",
                "priority": 5
            }
        }
    
    def _check_command(self, cmd: str) -> bool:
        """Check if system command exists"""
        return subprocess.run(f"which {cmd}", shell=True, capture_output=True).returncode == 0
    
    def _check_python_module(self, module: str) -> bool:
        """Check if Python module is installed"""
        try:
            __import__(module)
            return True
        except ImportError:
            return False
    
    async def tesseract_ocr(self, image_path: str, lang: str = "pol+eng") -> Dict[str, Any]:
        """Tesseract OCR - najlepszy dla dokumentów"""
        if not self.engines["tesseract"]["installed"]:
            return {"error": f"Tesseract not installed. Run: {self.engines['tesseract']['install']}"}
        
        try:
            cmd = f"tesseract {image_path} stdout -l {lang} --oem 3 --psm 3"
            result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
            
            # Advanced with HOCR output for layout
            hocr_cmd = f"tesseract {image_path} stdout -l {lang} hocr"
            hocr_result = subprocess.run(hocr_cmd, shell=True, capture_output=True, text=True)
            
            return {
                "engine": "tesseract",
                "text": result.stdout,
                "confidence": self._get_tesseract_confidence(image_path, lang),
                "hocr": hocr_result.stdout,
                "status": "success"
            }
        except Exception as e:
            return {"error": str(e), "engine": "tesseract"}
    
    def _get_tesseract_confidence(self, image_path: str, lang: str) -> float:
        """Get Tesseract confidence score"""
        cmd = f"tesseract {image_path} stdout -l {lang} tsv"
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        lines = result.stdout.strip().split('\n')
        
        confidences = []
        for line in lines[1:]:  # Skip header
            parts = line.split('\t')
            if len(parts) > 10 and parts[10] != '-1':
                confidences.append(float(parts[10]))
        
        return sum(confidences) / len(confidences) if confidences else 0.0
    
    async def easyocr_process(self, image_path: str, languages: List[str] = ['pl', 'en']) -> Dict[str, Any]:
        """EasyOCR - deep learning based, good for mixed content"""
        if not self.engines["easyocr"]["installed"]:
            return {"error": f"EasyOCR not installed. Run: {self.engines['easyocr']['install']}"}
        
        try:
            import easyocr
            reader = easyocr.Reader(languages, gpu=True)  # GPU if available
            results = reader.readtext(image_path, detail=1)
            
            text_blocks = []
            full_text = []
            total_confidence = 0
            
            for bbox, text, confidence in results:
                text_blocks.append({
                    "bbox": bbox,
                    "text": text,
                    "confidence": confidence
                })
                full_text.append(text)
                total_confidence += confidence
            
            return {
                "engine": "easyocr",
                "text": " ".join(full_text),
                "blocks": text_blocks,
                "avg_confidence": total_confidence / len(results) if results else 0,
                "status": "success"
            }
        except Exception as e:
            return {"error": str(e), "engine": "easyocr"}
    
    async def paddleocr_process(self, image_path: str) -> Dict[str, Any]:
        """PaddleOCR - best for tables and complex layouts"""
        if not self.engines["paddleocr"]["installed"]:
            return {"error": f"PaddleOCR not installed. Run: {self.engines['paddleocr']['install']}"}
        
        try:
            from paddleocr import PaddleOCR
            
            ocr = PaddleOCR(use_angle_cls=True, lang='en', use_gpu=True)
            result = ocr.ocr(image_path, cls=True)
            
            text_lines = []
            for line in result[0]:
                text_lines.append({
                    "bbox": line[0],
                    "text": line[1][0],
                    "confidence": line[1][1]
                })
            
            full_text = " ".join([item["text"] for item in text_lines])
            
            return {
                "engine": "paddleocr",
                "text": full_text,
                "lines": text_lines,
                "status": "success"
            }
        except Exception as e:
            return {"error": str(e), "engine": "paddleocr"}
    
    async def surya_ocr(self, image_path: str) -> Dict[str, Any]:
        """Surya - layout-aware OCR for complex documents"""
        if not self.engines["surya"]["installed"]:
            return {"error": f"Surya not installed. Run: {self.engines['surya']['install']}"}
        
        try:
            from surya.ocr import run_ocr
            from surya.model.detection import segformer
            from surya.model.recognition import parseq
            from PIL import Image
            
            image = Image.open(image_path)
            langs = ["pl", "en"]
            
            det_model = segformer.load_model()
            rec_model = parseq.load_model()
            
            predictions = run_ocr([image], [langs], det_model, rec_model)
            
            return {
                "engine": "surya",
                "predictions": predictions,
                "status": "success"
            }
        except Exception as e:
            return {"error": str(e), "engine": "surya"}
    
    async def multi_engine_ocr(self, image_path: str, engines: List[str] = None) -> Dict[str, Any]:
        """Run multiple OCR engines and combine results"""
        if engines is None:
            engines = ["tesseract", "easyocr"]
        
        results = {}
        tasks = []
        
        for engine in engines:
            if engine == "tesseract" and self.engines["tesseract"]["installed"]:
                tasks.append(self.tesseract_ocr(image_path))
            elif engine == "easyocr" and self.engines["easyocr"]["installed"]:
                tasks.append(self.easyocr_process(image_path))
            elif engine == "paddleocr" and self.engines["paddleocr"]["installed"]:
                tasks.append(self.paddleocr_process(image_path))
        
        engine_results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Combine results intelligently
        combined_text = []
        best_confidence = 0
        best_engine = None
        
        for i, result in enumerate(engine_results):
            if isinstance(result, dict) and "text" in result:
                engine_name = engines[i]
                results[engine_name] = result
                
                if "confidence" in result or "avg_confidence" in result:
                    conf = result.get("confidence", result.get("avg_confidence", 0))
                    if conf > best_confidence:
                        best_confidence = conf
                        best_engine = engine_name
        
        return {
            "best_engine": best_engine,
            "best_confidence": best_confidence,
            "all_results": results,
            "status": "success"
        }

class DocumentProcessor:
    """Advanced document processing with layout understanding"""
    
    def __init__(self):
        self.ocr = LinuxOCREngines()
    
    async def process_pdf(self, pdf_path: str, output_format: str = "text") -> Dict[str, Any]:
        """Process PDF with OCR if needed"""
        
        # Check if PDF has text layer
        check_cmd = f"pdftotext {pdf_path} - | wc -c"
        result = subprocess.run(check_cmd, shell=True, capture_output=True, text=True)
        has_text = int(result.stdout.strip()) > 100
        
        if has_text:
            # Extract existing text
            text_cmd = f"pdftotext -layout {pdf_path} -"
            text_result = subprocess.run(text_cmd, shell=True, capture_output=True, text=True)
            return {
                "text": text_result.stdout,
                "method": "pdftotext",
                "status": "success"
            }
        else:
            # OCR the PDF
            if output_format == "searchable_pdf":
                ocr_cmd = f"ocrmypdf -l pol+eng --rotate-pages --deskew --clean {pdf_path} output_{Path(pdf_path).name}"
                subprocess.run(ocr_cmd, shell=True)
                return {
                    "output": f"output_{Path(pdf_path).name}",
                    "method": "ocrmypdf",
                    "status": "success"
                }
            else:
                # Convert to images and OCR
                import pdf2image
                images = pdf2image.convert_from_path(pdf_path)
                
                all_text = []
                for i, image in enumerate(images):
                    img_path = f"/tmp/page_{i}.png"
                    image.save(img_path)
                    result = await self.ocr.multi_engine_ocr(img_path)
                    if result.get("best_engine"):
                        text = result["all_results"][result["best_engine"]]["text"]
                        all_text.append(f"--- Page {i+1} ---\n{text}")
                
                return {
                    "text": "\n\n".join(all_text),
                    "pages": len(images),
                    "method": "multi_engine_ocr",
                    "status": "success"
                }
    
    async def extract_tables(self, image_path: str) -> Dict[str, Any]:
        """Extract tables from documents"""
        try:
            # Use Camelot for PDF tables
            import camelot
            
            if image_path.endswith('.pdf'):
                tables = camelot.read_pdf(image_path, pages='all')
                return {
                    "tables": [table.df.to_dict() for table in tables],
                    "count": len(tables),
                    "status": "success"
                }
            else:
                # For images, use PaddleOCR with table structure
                result = await self.ocr.paddleocr_process(image_path)
                # Additional table extraction logic here
                return result
                
        except Exception as e:
            return {"error": str(e)}

# Installation script
def install_ocr_tools():
    """Install all OCR tools on Linux"""
    commands = [
        "sudo apt-get update",
        "sudo apt-get install -y tesseract-ocr tesseract-ocr-pol tesseract-ocr-eng",
        "sudo apt-get install -y ocrmypdf poppler-utils",
        "pip install easyocr paddlepaddle paddleocr",
        "pip install pdf2image camelot-py[cv]",
        "pip install surya-ocr",
    ]
    
    for cmd in commands:
        print(f"Running: {cmd}")
        subprocess.run(cmd, shell=True)

if __name__ == "__main__":
    print("""
    🔍 Linux OCR Tools - Professional Document Processing
    
    Engines:
    1. Tesseract - Best for clean documents
    2. EasyOCR - Deep learning, good for mixed content  
    3. PaddleOCR - Best for tables and layouts
    4. Surya - Layout-aware for complex documents
    5. OCRmyPDF - PDF processing
    
    To install all tools:
    python ocr_linux_tools.py --install
    """)
    
    import sys
    if "--install" in sys.argv:
        install_ocr_tools()