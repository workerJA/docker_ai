#!/usr/bin/env python3
"""
Arkusz Wzorcowy - Pierwsza pętla z dwoma modelami AI
Poprawa jakości OCR w miejscach gdzie tekst jest nieczytelny
"""

import psycopg2
from psycopg2.extras import RealDictCursor
import json
import time
import re
from datetime import datetime
import os
from pathlib import Path
import numpy as np

# Neon database
DATABASE_URL = 'postgresql://neondb_owner:npg_Uy9Kwf7juJsi@ep-super-band-ada7zgr3-pooler.c-2.us-east-1.aws.neon.tech/neondb?sslmode=require'

class ArkuszWzorcowy:
    """Template sheet for AI processing with OCR improvement"""
    
    def __init__(self):
        self.conn = psycopg2.connect(DATABASE_URL)
        self.results_dir = Path("./arkusz_results")
        self.results_dir.mkdir(exist_ok=True)
        self.processed_count = 0
        
    def get_documents_for_processing(self, limit=10):
        """Get documents with poor OCR quality"""
        cur = self.conn.cursor(cursor_factory=RealDictCursor)
        
        # Find documents with poor OCR or missing text
        cur.execute("""
            SELECT 
                nr_batesa,
                tom,
                strona_pdf,
                sygnatura_sprawy,
                tresc_strony,
                jakosc_ocr,
                typ_dokumentu
            FROM master_legal_documents
            WHERE 
                (jakosc_ocr = 'niska' OR jakosc_ocr IS NULL OR
                 LENGTH(tresc_strony) < 100 OR
                 tresc_strony LIKE '%%[2/3]%%' OR
                 tresc_strony LIKE '%%???%%')
            ORDER BY nr_batesa
            LIMIT %s
        """, (limit,))
        
        documents = cur.fetchall()
        cur.close()
        return documents
    
    def improve_ocr_quality(self, text):
        """Improve OCR text quality using pattern matching and AI"""
        if not text:
            return ""
            
        # Remove repetitive patterns like [2/3] [2/3]
        text = re.sub(r'\[2/3\]\s*(?:\[2/3\]\s*)+', '', text)
        
        # Fix common OCR errors in Polish legal text
        replacements = {
            r'\b0\b': 'o',  # 0 -> o
            r'\b1\b(?=[a-z])': 'i',  # 1 -> i before letters
            r'\bl\b(?=[0-9])': '1',  # l -> 1 before numbers
            r'PROTOK[ÓO][ŁL]': 'PROTOKÓŁ',
            r'PRZES[ŁL]UCHANIA': 'PRZESŁUCHANIA',
            r'[ŚS]WIADKA': 'ŚWIADKA',
            r'S[ĄA]D': 'SĄD',
            r'PODEJRZAN[EY]GO': 'PODEJRZANEGO',
            r'\s+': ' ',  # Multiple spaces to single
            r'\n{3,}': '\n\n',  # Multiple newlines to double
        }
        
        for pattern, replacement in replacements.items():
            text = re.sub(pattern, replacement, text)
        
        # Extract JSON data if present
        json_match = re.search(r'\{.*?\}', text, re.DOTALL)
        if json_match:
            try:
                json_data = json.loads(json_match.group())
                # Extract meaningful fields
                extracted = []
                for key, value in json_data.items():
                    if value and str(value).strip() and not str(value).startswith('[2/3]'):
                        extracted.append(f"{key}: {value}")
                if extracted:
                    text = '\n'.join(extracted)
            except:
                pass
        
        return text.strip()
    
    def ai_model_1_analysis(self, text):
        """First AI model - Entity extraction"""
        analysis = {
            "model": "entity_extractor",
            "timestamp": datetime.now().isoformat(),
            "entities": {}
        }
        
        # Extract dates
        date_patterns = [
            r'\d{1,2}[\s\.]\d{1,2}[\s\.]\d{4}',
            r'\d{4}-\d{2}-\d{2}',
            r'\d{1,2}\s+(stycznia|lutego|marca|kwietnia|maja|czerwca|lipca|sierpnia|września|października|listopada|grudnia)\s+\d{4}'
        ]
        
        dates = []
        for pattern in date_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            dates.extend(matches)
        analysis["entities"]["dates"] = list(set(dates))
        
        # Extract case numbers (sygnatury)
        sygnatura_pattern = r'\b[IVX]+\s*[A-Z]{1,3}\s*\d+/\d{2,4}\b'
        sygnatury = re.findall(sygnatura_pattern, text)
        analysis["entities"]["case_numbers"] = list(set(sygnatury))
        
        # Extract person names (simple pattern)
        name_pattern = r'\b[A-ZĄĆĘŁŃÓŚŹŻ][a-ząćęłńóśźż]+\s+[A-ZĄĆĘŁŃÓŚŹŻ][a-ząćęłńóśźż]+\b'
        names = re.findall(name_pattern, text)
        # Filter out common words
        common_words = ['Sąd Rejonowy', 'Prokurator Rejonowy', 'Protokół Przesłuchania']
        names = [n for n in names if n not in common_words]
        analysis["entities"]["persons"] = list(set(names))[:10]  # Limit to 10
        
        # Extract legal articles
        article_pattern = r'art\.\s*\d+[a-z]?(?:\s*§\s*\d+)?(?:\s+[kpkw\.]+)?'
        articles = re.findall(article_pattern, text, re.IGNORECASE)
        analysis["entities"]["legal_articles"] = list(set(articles))
        
        # Document type classification
        doc_types = {
            "protokół": ["protokół", "przesłuchania", "zeznania"],
            "postanowienie": ["postanowienie", "postanawia"],
            "wyrok": ["wyrok", "skazuje", "uniewinnia"],
            "wniosek": ["wniosek", "wnioskuje"],
            "notatka": ["notatka", "służbowa"]
        }
        
        text_lower = text.lower()
        detected_type = "nieznany"
        for doc_type, keywords in doc_types.items():
            if any(keyword in text_lower for keyword in keywords):
                detected_type = doc_type
                break
        analysis["entities"]["document_type"] = detected_type
        
        return analysis
    
    def ai_model_2_analysis(self, text):
        """Second AI model - Content summarization and quality scoring"""
        analysis = {
            "model": "content_analyzer",
            "timestamp": datetime.now().isoformat(),
            "metrics": {}
        }
        
        # Text quality metrics
        analysis["metrics"]["length"] = len(text)
        analysis["metrics"]["word_count"] = len(text.split())
        analysis["metrics"]["sentence_count"] = text.count('.') + text.count('!') + text.count('?')
        
        # OCR quality score
        quality_score = 100
        
        # Deduct points for quality issues
        if "???" in text:
            quality_score -= 20
        if "[2/3]" in text:
            quality_score -= 15
        if len(text) < 100:
            quality_score -= 30
        if analysis["metrics"]["word_count"] < 20:
            quality_score -= 20
        
        # Check for Polish characters (good sign)
        polish_chars = 'ąćęłńóśźżĄĆĘŁŃÓŚŹŻ'
        if any(char in text for char in polish_chars):
            quality_score += 10
        
        analysis["metrics"]["ocr_quality_score"] = max(0, min(100, quality_score))
        
        # Content categories
        categories = []
        text_lower = text.lower()
        
        if "świadek" in text_lower or "zeznaje" in text_lower:
            categories.append("zeznania_świadka")
        if "podejrzany" in text_lower or "zarzut" in text_lower:
            categories.append("przesłuchanie_podejrzanego")
        if "dowód" in text_lower or "dowody" in text_lower:
            categories.append("materiał_dowodowy")
        if "postanowienie" in text_lower:
            categories.append("postanowienie_sądu")
        if "wyrok" in text_lower:
            categories.append("wyrok")
        
        analysis["metrics"]["content_categories"] = categories
        
        # Key phrases extraction
        key_phrases = []
        
        # Look for important legal phrases
        important_patterns = [
            r'przedstawiono zarzut[^.]*',
            r'zeznaje[^.]*',
            r'postanawia[^.]*',
            r'skazuje[^.]*',
            r'uniewinnia[^.]*',
            r'na podstawie art[^.]*'
        ]
        
        for pattern in important_patterns:
            matches = re.findall(pattern, text_lower, re.IGNORECASE)
            key_phrases.extend(matches[:2])  # Max 2 per pattern
        
        analysis["metrics"]["key_phrases"] = key_phrases[:5]  # Limit to 5
        
        # Generate summary
        sentences = re.split(r'[.!?]', text)
        meaningful_sentences = [s.strip() for s in sentences if len(s.strip()) > 30]
        analysis["summary"] = '. '.join(meaningful_sentences[:3]) + '.' if meaningful_sentences else "Brak wystarczającej treści"
        
        return analysis
    
    def process_document(self, doc):
        """Process single document through both AI models"""
        print(f"\n{'='*60}")
        print(f"📄 Processing: BATES #{doc['nr_batesa']}, Tom {doc['tom']}, Strona {doc['strona_pdf']}")
        
        # Original text
        original_text = doc['tresc_strony'] or ""
        print(f"📝 Original length: {len(original_text)} chars")
        
        # Improve OCR quality
        improved_text = self.improve_ocr_quality(original_text)
        print(f"✨ Improved length: {len(improved_text)} chars")
        
        # Run AI models
        model1_results = self.ai_model_1_analysis(improved_text)
        model2_results = self.ai_model_2_analysis(improved_text)
        
        # Combine results
        result = {
            "document_id": doc['nr_batesa'],
            "tom": doc['tom'],
            "strona_pdf": doc['strona_pdf'],
            "sygnatura_sprawy": doc['sygnatura_sprawy'],
            "original_length": len(original_text),
            "improved_length": len(improved_text),
            "original_ocr_quality": doc['jakosc_ocr'],
            "improved_text": improved_text[:1000],  # First 1000 chars
            "ai_model_1": model1_results,
            "ai_model_2": model2_results,
            "processing_time": datetime.now().isoformat()
        }
        
        # Print results
        print(f"\n🤖 Model 1 (Entity Extractor):")
        print(f"   - Dates found: {len(model1_results['entities']['dates'])}")
        print(f"   - Case numbers: {len(model1_results['entities']['case_numbers'])}")
        print(f"   - Persons: {len(model1_results['entities']['persons'])}")
        print(f"   - Document type: {model1_results['entities']['document_type']}")
        
        print(f"\n🧠 Model 2 (Content Analyzer):")
        print(f"   - OCR Quality Score: {model2_results['metrics']['ocr_quality_score']}/100")
        print(f"   - Word count: {model2_results['metrics']['word_count']}")
        print(f"   - Categories: {', '.join(model2_results['metrics']['content_categories']) or 'none'}")
        
        return result
    
    def save_results(self, results):
        """Save results locally"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # Save as JSON
        json_file = self.results_dir / f"arkusz_{timestamp}.json"
        with open(json_file, 'w', encoding='utf-8') as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
        print(f"\n💾 Results saved to: {json_file}")
        
        # Save summary report
        report_file = self.results_dir / f"raport_{timestamp}.txt"
        with open(report_file, 'w', encoding='utf-8') as f:
            f.write("ARKUSZ WZORCOWY - RAPORT PRZETWARZANIA\n")
            f.write("="*50 + "\n\n")
            f.write(f"Data: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"Przetworzonych dokumentów: {len(results)}\n\n")
            
            total_improved = 0
            total_quality = 0
            
            for r in results:
                f.write(f"\nDokument BATES #{r['document_id']}:\n")
                f.write(f"  Tom: {r['tom']}, Strona: {r['strona_pdf']}\n")
                f.write(f"  Sygnatura: {r['sygnatura_sprawy'] or 'brak'}\n")
                f.write(f"  Poprawa tekstu: {r['original_length']} -> {r['improved_length']} znaków\n")
                
                quality_score = r['ai_model_2']['metrics']['ocr_quality_score']
                f.write(f"  Jakość OCR: {quality_score}/100\n")
                
                entities = r['ai_model_1']['entities']
                f.write(f"  Znalezione elementy:\n")
                f.write(f"    - Daty: {len(entities['dates'])}\n")
                f.write(f"    - Sygnatury: {len(entities['case_numbers'])}\n")
                f.write(f"    - Osoby: {len(entities['persons'])}\n")
                f.write(f"    - Typ dokumentu: {entities['document_type']}\n")
                
                if r['improved_length'] > r['original_length']:
                    total_improved += 1
                total_quality += quality_score
            
            f.write(f"\n" + "="*50 + "\n")
            f.write(f"PODSUMOWANIE:\n")
            f.write(f"  Dokumenty z poprawioną jakością: {total_improved}/{len(results)}\n")
            f.write(f"  Średnia jakość OCR: {total_quality/len(results) if results else 0:.1f}/100\n")
            
        print(f"📊 Report saved to: {report_file}")
        
        return json_file, report_file
    
    def run_first_loop(self, document_count=5):
        """Execute first loop on template sheet"""
        print("""
        ╔══════════════════════════════════════════════════════╗
        ║         ARKUSZ WZORCOWY - PIERWSZA PĘTLA            ║
        ║     Przetwarzanie z dwoma modelami AI               ║
        ║     Poprawa jakości OCR                             ║
        ╚══════════════════════════════════════════════════════╝
        """)
        
        # Get documents
        print(f"\n📚 Pobieranie {document_count} dokumentów do przetwarzania...")
        documents = self.get_documents_for_processing(document_count)
        
        if not documents:
            print("❌ Brak dokumentów do przetwarzania")
            return
        
        print(f"✅ Znaleziono {len(documents)} dokumentów\n")
        
        # Process each document
        results = []
        start_time = time.time()
        
        for i, doc in enumerate(documents, 1):
            print(f"\n[{i}/{len(documents)}] Processing...")
            result = self.process_document(doc)
            results.append(result)
            self.processed_count += 1
        
        # Save results
        processing_time = time.time() - start_time
        print(f"\n⏱️ Total processing time: {processing_time:.2f}s")
        print(f"📈 Average per document: {processing_time/len(documents):.2f}s")
        
        json_file, report_file = self.save_results(results)
        
        print(f"""
        \n╔══════════════════════════════════════════════════════╗
        ║                  ZAKOŃCZONO                         ║
        ╚══════════════════════════════════════════════════════╝
        
        ✅ Przetworzono: {self.processed_count} dokumentów
        📁 Wyniki zapisane lokalnie:
           - JSON: {json_file}
           - Raport: {report_file}
        """)
        
        return results

if __name__ == "__main__":
    arkusz = ArkuszWzorcowy()
    
    # Run first loop with 5 documents
    results = arkusz.run_first_loop(document_count=5)
    
    # Close connection
    arkusz.conn.close()
