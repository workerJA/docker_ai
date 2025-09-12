#!/usr/bin/env python3
"""
Wzorce regex z arkusza wzorcowego
Definicje wyrażeń regularnych do przetwarzania dokumentów prawnych
"""

import re

# Wzorce dat
DATE_PATTERNS = [
    r'\d{1,2}[\s\.]\d{1,2}[\s\.]\d{4}',  # DD.MM.YYYY lub DD MM YYYY
    r'\d{4}-\d{2}-\d{2}',  # YYYY-MM-DD
    r'\d{1,2}\s+(stycznia|lutego|marca|kwietnia|maja|czerwca|lipca|sierpnia|września|października|listopada|grudnia)\s+\d{4}'  # DD miesiąc YYYY
]

# Wzorce sygnatur spraw
CASE_NUMBER_PATTERN = r'\b[IVX]+\s*[A-Z]{1,3}\s*\d+/\d{2,4}\b'  # np. II K 123/20

# Wzorce imion i nazwisk
NAME_PATTERN = r'\b[A-ZĄĆĘŁŃÓŚŹŻ][a-ząćęłńóśźż]+\s+[A-ZĄĆĘŁŃÓŚŹŻ][a-ząćęłńóśźż]+\b'

# Wzorce artykułów prawnych
LEGAL_ARTICLE_PATTERN = r'art\.\s*\d+[a-z]?(?:\s*§\s*\d+)?(?:\s+[kpkw\.]+)?'  # np. art. 148 § 1 k.k.

# Wzorce poprawy jakości OCR
OCR_FIX_PATTERNS = {
    r'\[2/3\]\s*(?:\[2/3\]\s*)+': '',  # Usuń powtórzenia [2/3]
    r'\b0\b': 'o',  # 0 -> o
    r'\b1\b(?=[a-z])': 'i',  # 1 -> i przed literami
    r'\bl\b(?=[0-9])': '1',  # l -> 1 przed cyframi
    r'PROTOK[ÓO][ŁL]': 'PROTOKÓŁ',
    r'PRZES[ŁL]UCHANIA': 'PRZESŁUCHANIA',
    r'[ŚS]WIADKA': 'ŚWIADKA',
    r'S[ĄA]D': 'SĄD',
    r'PODEJRZAN[EY]GO': 'PODEJRZANEGO',
    r'\s+': ' ',  # Wiele spacji na jedną
    r'\n{3,}': '\n\n',  # Wiele nowych linii na podwójną
}

# Słowa kluczowe dla typu dokumentu
DOCUMENT_TYPE_KEYWORDS = {
    "protokół": ["protokół", "przesłuchania", "zeznania"],
    "postanowienie": ["postanowienie", "postanawia"],
    "wyrok": ["wyrok", "skazuje", "uniewinnia"],
    "wniosek": ["wniosek", "wnioskuje"],
    "notatka": ["notatka", "służbowa"]
}

# Ważne frazy prawne
IMPORTANT_LEGAL_PHRASES = [
    r'przedstawiono zarzut[^.]*',
    r'zeznaje[^.]*',
    r'postanawia[^.]*',
    r'skazuje[^.]*',
    r'uniewinnia[^.]*',
    r'na podstawie art[^.]*'
]

# Kategorie treści
CONTENT_CATEGORY_KEYWORDS = {
    "zeznania_świadka": ["świadek", "zeznaje"],
    "przesłuchanie_podejrzanego": ["podejrzany", "zarzut"],
    "materiał_dowodowy": ["dowód", "dowody"],
    "postanowienie_sądu": ["postanowienie"],
    "wyrok": ["wyrok"]
}

# Wzorce do ekstrakcji danych JSON
JSON_PATTERN = r'\{.*?\}'

# Polskie znaki diakrytyczne (do sprawdzania jakości tekstu)
POLISH_CHARS = 'ąćęłńóśźżĄĆĘŁŃÓŚŹŻ'

# Często występujące frazy do filtrowania
COMMON_LEGAL_PHRASES = [
    'Sąd Rejonowy',
    'Prokurator Rejonowy',
    'Protokół Przesłuchania',
    'Sąd Okręgowy',
    'Prokurator Okręgowy',
    'Kodeks Karny',
    'Kodeks Postępowania Karnego',
    'Kodeks Cywilny',
    'Kodeks Postępowania Cywilnego'
]


class RegexProcessor:
    """Klasa do przetwarzania tekstu przy użyciu wzorców regex"""
    
    @staticmethod
    def extract_dates(text):
        """Wyodrębnia daty z tekstu"""
        dates = []
        for pattern in DATE_PATTERNS:
            matches = re.findall(pattern, text, re.IGNORECASE)
            dates.extend(matches)
        return list(set(dates))
    
    @staticmethod
    def extract_case_numbers(text):
        """Wyodrębnia sygnatury spraw"""
        return list(set(re.findall(CASE_NUMBER_PATTERN, text)))
    
    @staticmethod
    def extract_names(text):
        """Wyodrębnia imiona i nazwiska"""
        names = re.findall(NAME_PATTERN, text)
        # Filtruj popularne frazy prawne
        return [n for n in names if n not in COMMON_LEGAL_PHRASES]
    
    @staticmethod
    def extract_legal_articles(text):
        """Wyodrębnia artykuły prawne"""
        return list(set(re.findall(LEGAL_ARTICLE_PATTERN, text, re.IGNORECASE)))
    
    @staticmethod
    def fix_ocr_errors(text):
        """Poprawia błędy OCR"""
        if not text:
            return ""
        
        for pattern, replacement in OCR_FIX_PATTERNS.items():
            text = re.sub(pattern, replacement, text)
        
        return text.strip()
    
    @staticmethod
    def detect_document_type(text):
        """Wykrywa typ dokumentu"""
        text_lower = text.lower()
        for doc_type, keywords in DOCUMENT_TYPE_KEYWORDS.items():
            if any(keyword in text_lower for keyword in keywords):
                return doc_type
        return "nieznany"
    
    @staticmethod
    def extract_important_phrases(text):
        """Wyodrębnia ważne frazy prawne"""
        phrases = []
        text_lower = text.lower()
        for pattern in IMPORTANT_LEGAL_PHRASES:
            matches = re.findall(pattern, text_lower, re.IGNORECASE)
            phrases.extend(matches[:2])  # Max 2 na wzorzec
        return phrases[:5]  # Limit do 5
    
    @staticmethod
    def categorize_content(text):
        """Kategoryzuje treść dokumentu"""
        categories = []
        text_lower = text.lower()
        
        for category, keywords in CONTENT_CATEGORY_KEYWORDS.items():
            if any(keyword in text_lower for keyword in keywords):
                categories.append(category)
        
        return categories
    
    @staticmethod
    def extract_json_data(text):
        """Wyodrębnia dane JSON z tekstu"""
        json_match = re.search(JSON_PATTERN, text, re.DOTALL)
        if json_match:
            try:
                import json
                return json.loads(json_match.group())
            except:
                return None
        return None
    
    @staticmethod
    def calculate_ocr_quality_score(text):
        """Oblicza wynik jakości OCR"""
        if not text:
            return 0
        
        score = 100
        
        # Odejmij punkty za problemy jakości
        if "???" in text:
            score -= 20
        if "[2/3]" in text:
            score -= 15
        if len(text) < 100:
            score -= 30
        if len(text.split()) < 20:
            score -= 20
        
        # Dodaj punkty za polskie znaki (dobry znak)
        if any(char in text for char in POLISH_CHARS):
            score += 10
        
        return max(0, min(100, score))
    
    @staticmethod
    def process_document(text):
        """Przetwarza dokument używając wszystkich wzorców"""
        # Popraw błędy OCR
        fixed_text = RegexProcessor.fix_ocr_errors(text)
        
        # Wyodrębnij wszystkie elementy
        result = {
            "text": fixed_text,
            "dates": RegexProcessor.extract_dates(fixed_text),
            "case_numbers": RegexProcessor.extract_case_numbers(fixed_text),
            "persons": RegexProcessor.extract_names(fixed_text),
            "legal_articles": RegexProcessor.extract_legal_articles(fixed_text),
            "document_type": RegexProcessor.detect_document_type(fixed_text),
            "important_phrases": RegexProcessor.extract_important_phrases(fixed_text),
            "content_categories": RegexProcessor.categorize_content(fixed_text),
            "ocr_quality_score": RegexProcessor.calculate_ocr_quality_score(fixed_text),
            "json_data": RegexProcessor.extract_json_data(fixed_text)
        }
        
        return result


# Przykład użycia
if __name__ == "__main__":
    sample_text = """
    PROTOKÓŁ PRZESŁUCHANIA ŚWIADKA
    
    Dnia 15.03.2024 roku w Sądzie Rejonowym w Warszawie
    Sygn. akt II K 234/24
    
    Jan Kowalski zeznaje, że w dniu 10 marca 2024 roku
    był świadkiem zdarzenia przy ul. Głównej 123.
    
    Na podstawie art. 148 § 1 k.k. przedstawiono zarzut
    podejrzanemu Piotrowi Nowakowi.
    """
    
    processor = RegexProcessor()
    result = processor.process_document(sample_text)
    
    print("Przetworzony dokument:")
    print(f"Typ dokumentu: {result['document_type']}")
    print(f"Daty: {result['dates']}")
    print(f"Sygnatury: {result['case_numbers']}")
    print(f"Osoby: {result['persons']}")
    print(f"Artykuły prawne: {result['legal_articles']}")
    print(f"Kategorie: {result['content_categories']}")
    print(f"Jakość OCR: {result['ocr_quality_score']}/100")