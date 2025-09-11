#!/usr/bin/env python3
"""
Azure AI Services - OCR and Document Intelligence Integration
Integracja z Azure Cognitive Services dla OCR i analizy dokumentów
"""
import os
import asyncio
import aiohttp
import json
from typing import Optional, Dict, Any, List
from dotenv import load_dotenv
import base64
from PIL import Image
import io

load_dotenv()

class AzureOCRServices:
    """Azure Computer Vision and Document Intelligence APIs"""
    
    def __init__(self):
        # Azure Computer Vision (OCR)
        self.vision_endpoint = os.getenv('AZURE_VISION_ENDPOINT')
        self.vision_key = os.getenv('AZURE_VISION_KEY')
        self.vision_api_version = "2023-10-01"
        
        # Azure Document Intelligence (Form Recognizer)
        self.document_endpoint = os.getenv('AZURE_DOCUMENT_ENDPOINT')
        self.document_key = os.getenv('AZURE_DOCUMENT_KEY')
        self.document_api_version = "2023-07-31"
        
    async def ocr_from_image(self, image_path: str, language: str = "pl") -> Dict[str, Any]:
        """
        OCR z obrazu używając Azure Computer Vision
        Wspiera polski język (pl) i wiele innych
        """
        if not self.vision_endpoint or not self.vision_key:
            return {
                "error": "Brak konfiguracji Azure Computer Vision",
                "setup": """
                1. Utwórz zasób 'Computer Vision' w Azure Portal
                2. Pobierz endpoint i klucz
                3. Dodaj do .env:
                   AZURE_VISION_ENDPOINT=https://your-resource.cognitiveservices.azure.com/
                   AZURE_VISION_KEY=your-key
                """
            }
        
        url = f"{self.vision_endpoint}/vision/v{self.vision_api_version}/ocr"
        headers = {
            'Ocp-Apim-Subscription-Key': self.vision_key,
            'Content-Type': 'application/octet-stream'
        }
        params = {
            'language': language,
            'detectOrientation': 'true'
        }
        
        try:
            with open(image_path, 'rb') as image_file:
                image_data = image_file.read()
            
            async with aiohttp.ClientSession() as session:
                async with session.post(url, headers=headers, params=params, data=image_data) as response:
                    result = await response.json()
                    
                    if response.status == 200:
                        # Ekstraktuj tekst z wyniku
                        extracted_text = self._extract_text_from_ocr(result)
                        return {
                            "status": "success",
                            "text": extracted_text,
                            "raw_result": result
                        }
                    else:
                        return {"error": f"OCR failed: {result}"}
                        
        except Exception as e:
            return {"error": str(e)}
    
    def _extract_text_from_ocr(self, ocr_result: Dict) -> str:
        """Ekstraktuj tekst z wyniku OCR"""
        lines = []
        for region in ocr_result.get('regions', []):
            for line in region.get('lines', []):
                line_text = ' '.join([word['text'] for word in line.get('words', [])])
                lines.append(line_text)
        return '\n'.join(lines)
    
    async def read_api_enhanced(self, image_path: str) -> Dict[str, Any]:
        """
        Zaawansowane OCR z Read API - lepsze dla dokumentów
        """
        if not self.vision_endpoint or not self.vision_key:
            return {"error": "Brak konfiguracji Azure Computer Vision"}
        
        # Submit image for processing
        submit_url = f"{self.vision_endpoint}/vision/v{self.vision_api_version}/read/analyze"
        headers = {
            'Ocp-Apim-Subscription-Key': self.vision_key,
            'Content-Type': 'application/octet-stream'
        }
        
        try:
            with open(image_path, 'rb') as image_file:
                image_data = image_file.read()
            
            async with aiohttp.ClientSession() as session:
                # Submit for analysis
                async with session.post(submit_url, headers=headers, data=image_data) as response:
                    if response.status != 202:
                        return {"error": "Failed to submit image for analysis"}
                    
                    # Get operation location
                    operation_location = response.headers.get('Operation-Location')
                    if not operation_location:
                        return {"error": "No operation location returned"}
                
                # Wait for results
                await asyncio.sleep(2)
                
                # Get results
                get_headers = {'Ocp-Apim-Subscription-Key': self.vision_key}
                async with session.get(operation_location, headers=get_headers) as result_response:
                    result = await result_response.json()
                    
                    # Check if analysis is complete
                    status = result.get('status')
                    if status == 'succeeded':
                        text_lines = []
                        for page in result.get('analyzeResult', {}).get('readResults', []):
                            for line in page.get('lines', []):
                                text_lines.append(line.get('text', ''))
                        
                        return {
                            "status": "success",
                            "text": '\n'.join(text_lines),
                            "pages": len(result.get('analyzeResult', {}).get('readResults', [])),
                            "raw_result": result
                        }
                    else:
                        return {"error": f"Analysis status: {status}"}
                        
        except Exception as e:
            return {"error": str(e)}
    
    async def analyze_document(self, document_path: str, document_type: str = "invoice") -> Dict[str, Any]:
        """
        Analiza dokumentów strukturalnych (faktury, formularze, etc.)
        document_type: invoice, receipt, businessCard, idDocument
        """
        if not self.document_endpoint or not self.document_key:
            return {
                "error": "Brak konfiguracji Azure Document Intelligence",
                "setup": """
                1. Utwórz zasób 'Document Intelligence' w Azure Portal
                2. Pobierz endpoint i klucz
                3. Dodaj do .env:
                   AZURE_DOCUMENT_ENDPOINT=https://your-resource.cognitiveservices.azure.com/
                   AZURE_DOCUMENT_KEY=your-key
                """
            }
        
        # Prebuilt models URLs
        model_urls = {
            "invoice": f"{self.document_endpoint}/formrecognizer/documentModels/prebuilt-invoice:analyze",
            "receipt": f"{self.document_endpoint}/formrecognizer/documentModels/prebuilt-receipt:analyze",
            "businessCard": f"{self.document_endpoint}/formrecognizer/documentModels/prebuilt-businessCard:analyze",
            "idDocument": f"{self.document_endpoint}/formrecognizer/documentModels/prebuilt-idDocument:analyze",
            "layout": f"{self.document_endpoint}/formrecognizer/documentModels/prebuilt-layout:analyze"
        }
        
        url = model_urls.get(document_type, model_urls["layout"])
        url += f"?api-version={self.document_api_version}"
        
        headers = {
            'Ocp-Apim-Subscription-Key': self.document_key,
            'Content-Type': 'application/octet-stream'
        }
        
        try:
            with open(document_path, 'rb') as doc_file:
                doc_data = doc_file.read()
            
            async with aiohttp.ClientSession() as session:
                # Submit document
                async with session.post(url, headers=headers, data=doc_data) as response:
                    if response.status != 202:
                        error_text = await response.text()
                        return {"error": f"Failed to submit document: {error_text}"}
                    
                    operation_location = response.headers.get('Operation-Location')
                    if not operation_location:
                        return {"error": "No operation location returned"}
                
                # Wait for processing
                await asyncio.sleep(3)
                
                # Get results
                get_headers = {'Ocp-Apim-Subscription-Key': self.document_key}
                async with session.get(operation_location, headers=get_headers) as result_response:
                    result = await result_response.json()
                    
                    if result.get('status') == 'succeeded':
                        # Extract key information based on document type
                        extracted_data = self._extract_document_data(result, document_type)
                        return {
                            "status": "success",
                            "document_type": document_type,
                            "extracted_data": extracted_data,
                            "raw_result": result
                        }
                    else:
                        return {"error": f"Analysis status: {result.get('status')}"}
                        
        except Exception as e:
            return {"error": str(e)}
    
    def _extract_document_data(self, result: Dict, document_type: str) -> Dict:
        """Ekstraktuj kluczowe dane z analizowanego dokumentu"""
        extracted = {}
        documents = result.get('analyzeResult', {}).get('documents', [])
        
        if not documents:
            return {"content": result.get('analyzeResult', {}).get('content', '')}
        
        doc = documents[0]
        fields = doc.get('fields', {})
        
        # Extract common fields
        for field_name, field_data in fields.items():
            if field_data and 'valueString' in field_data:
                extracted[field_name] = field_data['valueString']
            elif field_data and 'valueNumber' in field_data:
                extracted[field_name] = field_data['valueNumber']
            elif field_data and 'valueDate' in field_data:
                extracted[field_name] = field_data['valueDate']
            elif field_data and 'content' in field_data:
                extracted[field_name] = field_data['content']
        
        return extracted

class AzureTranslator:
    """Azure Translator Service Integration"""
    
    def __init__(self):
        self.translator_key = os.getenv('AZURE_TRANSLATOR_KEY')
        self.translator_endpoint = "https://api.cognitive.microsofttranslator.com"
        self.translator_region = os.getenv('AZURE_TRANSLATOR_REGION', 'global')
    
    async def translate(self, text: str, target_language: str = "en", source_language: str = "auto") -> Dict[str, Any]:
        """
        Tłumaczenie tekstu używając Azure Translator
        """
        if not self.translator_key:
            return {
                "error": "Brak konfiguracji Azure Translator",
                "setup": """
                1. Utwórz zasób 'Translator' w Azure Portal
                2. Pobierz klucz i region
                3. Dodaj do .env:
                   AZURE_TRANSLATOR_KEY=your-key
                   AZURE_TRANSLATOR_REGION=your-region
                """
            }
        
        path = '/translate'
        url = self.translator_endpoint + path
        
        params = {
            'api-version': '3.0',
            'to': target_language
        }
        
        if source_language != "auto":
            params['from'] = source_language
        
        headers = {
            'Ocp-Apim-Subscription-Key': self.translator_key,
            'Ocp-Apim-Subscription-Region': self.translator_region,
            'Content-type': 'application/json'
        }
        
        body = [{'text': text}]
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(url, params=params, headers=headers, json=body) as response:
                    result = await response.json()
                    
                    if response.status == 200:
                        return {
                            "status": "success",
                            "original": text,
                            "translated": result[0]['translations'][0]['text'],
                            "target_language": target_language,
                            "detected_language": result[0].get('detectedLanguage', {}).get('language')
                        }
                    else:
                        return {"error": f"Translation failed: {result}"}
                        
        except Exception as e:
            return {"error": str(e)}

# Przykład użycia
async def test_azure_services():
    # Test OCR
    ocr = AzureOCRServices()
    
    # Przykład OCR z obrazu
    result = await ocr.ocr_from_image("example.jpg", language="pl")
    print("OCR Result:", json.dumps(result, indent=2, ensure_ascii=False))
    
    # Test analizy dokumentu (faktura)
    doc_result = await ocr.analyze_document("invoice.pdf", document_type="invoice")
    print("Document Analysis:", json.dumps(doc_result, indent=2, ensure_ascii=False))
    
    # Test tłumaczenia
    translator = AzureTranslator()
    translation = await translator.translate("Witaj świecie!", target_language="en")
    print("Translation:", json.dumps(translation, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    print("""
    🔍 Azure AI Services - OCR & Document Intelligence
    
    Funkcjonalności:
    1. OCR - rozpoznawanie tekstu z obrazów
    2. Read API - zaawansowane OCR dla dokumentów
    3. Document Intelligence - analiza faktur, paragonów, wizytówek
    4. Translator - tłumaczenie tekstów
    
    Wymagane klucze API w .env:
    - AZURE_VISION_ENDPOINT
    - AZURE_VISION_KEY
    - AZURE_DOCUMENT_ENDPOINT
    - AZURE_DOCUMENT_KEY
    - AZURE_TRANSLATOR_KEY
    - AZURE_TRANSLATOR_REGION
    """)
    
    # Uncomment to test
    # asyncio.run(test_azure_services())