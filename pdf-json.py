import sys
import re
import json
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Optional, Tuple
import fitz


class LegalPDFProcessor:
    
    def __init__(self):
        self.patterns = {
            'law_number': re.compile(r'(?:zákon\s+č\.|Act\s+No\.?)\s*(\d+/\d{4})', re.IGNORECASE),
            'article': re.compile(r'^(?:Článek|Čl\.?|Article)\s+(\d+)', re.MULTILINE | re.IGNORECASE),
            'paragraph': re.compile(r'^§\s*(\d+)', re.MULTILINE),
            'subsection': re.compile(r'^\((\d+)\)', re.MULTILINE),
            'reference': re.compile(r'(?:§\s*\d+|článek\s+\d+)\s+(?:zákona\s+č\.|of\s+Act\s+No\.?)\s*(\d+/\d{4})', re.IGNORECASE),
            'date': re.compile(r'(\d{1,2})\.\s*(\d{1,2})\.\s*(\d{4})'),
            'authority': re.compile(r'(?:Ministerstvo|Ministry|Úřad|Office|Agency)\s+[\w\sáčďéěíňóřšťúůýž]+', re.IGNORECASE),
            'header_footer': re.compile(r'Sbírka zákonů|Collection of Laws|Strana \d+|Page \d+', re.IGNORECASE),
            'page_number': re.compile(r'^\d{1,4}$')
        }
    
    def extract_text_from_pdf(self, pdf_path: str) -> str:
        doc = fitz.open(pdf_path)
        full_text = []
        
        for page_num in range(len(doc)):
            page = doc[page_num]
            text = page.get_text()
            full_text.append(text)
        
        doc.close()
        return '\n'.join(full_text)
    
    def clean_text(self, text: str) -> str:
        lines = text.split('\n')
        cleaned_lines = []
        
        for line in lines:
            line = line.strip()
            
            if not line:
                continue
            
            if self.patterns['header_footer'].search(line):
                continue
            
            if self.patterns['page_number'].match(line):
                continue
            
            if len(line) < 3:
                continue
            
            cleaned_lines.append(line)
        
        return '\n'.join(cleaned_lines)
    
    def extract_metadata(self, text: str) -> Dict:
        metadata = {}
        
        law_match = self.patterns['law_number'].search(text[:2000])
        if law_match:
            metadata['law_id'] = law_match.group(1)
        
        date_matches = self.patterns['date'].findall(text[:2000])
        if date_matches:
            try:
                d, m, y = date_matches[0]
                metadata['effective_date'] = f"{y}-{m.zfill(2)}-{d.zfill(2)}"
            except:
                metadata['effective_date'] = None
        else:
            metadata['effective_date'] = None
        
        authority_match = self.patterns['authority'].search(text[:2000])
        if authority_match:
            metadata['agency'] = authority_match.group(0).strip()
        else:
            metadata['agency'] = None
        
        title_lines = text.split('\n')[:5]
        for line in title_lines:
            if 'zákon' in line.lower() or 'act' in line.lower():
                metadata['title'] = line.strip()
                break
        else:
            metadata['title'] = metadata.get('law_id', 'Unknown Law')
        
        return metadata
    
    def extract_references(self, text: str) -> List[Dict]:
        references = []
        seen = set()
        
        for match in self.patterns['reference'].finditer(text):
            target_law = match.group(1)
            full_match = match.group(0)
            
            section_match = re.search(r'§\s*(\d+)', full_match)
            target_section = f"§ {section_match.group(1)}" if section_match else None
            
            ref_key = (target_law, target_section)
            if ref_key not in seen:
                seen.add(ref_key)
                references.append({
                    'target_law': target_law,
                    'target_section': target_section
                })
        
        return references
    
    def extract_structure(self, text: str) -> List[Dict]:
        articles = []
        
        article_parts = self.patterns['article'].split(text)
        
        if len(article_parts) > 1:
            for i in range(1, len(article_parts), 2):
                if i + 1 < len(article_parts):
                    article_num = int(article_parts[i])
                    article_content = article_parts[i + 1]
                    
                    article_text = article_content.split('\n')[0] if article_content else ""
                    
                    paragraphs = self.extract_paragraphs(article_content)
                    
                    articles.append({
                        'number': article_num,
                        'text': article_text.strip(),
                        'paragraphs': paragraphs
                    })
        else:
            paragraphs = self.extract_paragraphs(text)
            if paragraphs:
                articles.append({
                    'number': 1,
                    'text': text[:200].strip(),
                    'paragraphs': paragraphs
                })
        
        return articles
    
    def extract_paragraphs(self, text: str) -> List[Dict]:
        paragraphs = []
        
        para_parts = self.patterns['paragraph'].split(text)
        
        if len(para_parts) > 1:
            for i in range(1, len(para_parts), 2):
                if i + 1 < len(para_parts):
                    para_num = para_parts[i]
                    para_content = para_parts[i + 1]
                    
                    para_text = para_content.split('\n')[0] if para_content else ""
                    
                    subsections = self.extract_subsections(para_content)
                    
                    paragraphs.append({
                        'number': para_num,
                        'text': para_text.strip(),
                        'subsections': subsections
                    })
        
        return paragraphs
    
    def extract_subsections(self, text: str) -> List[Dict]:
        subsections = []
        
        sub_parts = self.patterns['subsection'].split(text)
        
        if len(sub_parts) > 1:
            for i in range(1, len(sub_parts), 2):
                if i + 1 < len(sub_parts):
                    sub_num = sub_parts[i]
                    sub_content = sub_parts[i + 1]
                    
                    sub_text = sub_content.split('\n')[0] if sub_content else ""
                    
                    subsections.append({
                        'number': sub_num,
                        'text': sub_text.strip()
                    })
        
        return subsections
    
    def process(self, pdf_path: str) -> Dict:
        print(f"Processing: {pdf_path}")
        
        raw_text = self.extract_text_from_pdf(pdf_path)
        print(f"  Extracted {len(raw_text)} characters")
        
        cleaned_text = self.clean_text(raw_text)
        print(f"  Cleaned to {len(cleaned_text)} characters")
        
        metadata = self.extract_metadata(cleaned_text)
        print(f"  Found law ID: {metadata.get('law_id', 'Unknown')}")
        
        articles = self.extract_structure(cleaned_text)
        print(f"  Extracted {len(articles)} articles")
        
        references = self.extract_references(cleaned_text)
        print(f"  Found {len(references)} references")
        
        result = {
            'law_id': metadata.get('law_id', Path(pdf_path).stem),
            'title': metadata.get('title', 'Unknown Law'),
            'effective_date': metadata.get('effective_date'),
            'agency': metadata.get('agency'),
            'articles': articles,
            'references': references,
            'metadata': {
                'processed_date': datetime.now().isoformat(),
                'source_file': Path(pdf_path).name,
                'total_characters': len(cleaned_text),
                'total_articles': len(articles),
                'total_references': len(references)
            }
        }
        
        return result
    
    def save_json(self, data: Dict, output_dir: str = 'output'):
        output_path = Path(output_dir)
        output_path.mkdir(exist_ok=True)
        
        filename = f"{data['law_id'].replace('/', '_')}.json"
        filepath = output_path / filename
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        
        print(f"  Saved to: {filepath}")
        return filepath


def main():
    if len(sys.argv) < 2:
        print("Usage: python pdf-json.py <pdf_file_or_directory>")
        sys.exit(1)
    
    input_path = Path(sys.argv[1])
    processor = LegalPDFProcessor()
    
    if input_path.is_file() and input_path.suffix.lower() == '.pdf':
        result = processor.process(str(input_path))
        processor.save_json(result)
        
        print("\n=== Extracted Data Summary ===")
        print(json.dumps({
            'law_id': result['law_id'],
            'title': result['title'],
            'effective_date': result['effective_date'],
            'agency': result['agency'],
            'total_articles': len(result['articles']),
            'total_references': len(result['references'])
        }, ensure_ascii=False, indent=2))
        
    elif input_path.is_dir():
        pdf_files = list(input_path.glob('*.pdf'))
        print(f"Found {len(pdf_files)} PDF files\n")
        
        for pdf_file in pdf_files:
            try:
                result = processor.process(str(pdf_file))
                processor.save_json(result)
                print()
            except Exception as e:
                print(f"  Error: {e}\n")
    else:
        print(f"Error: {input_path} is not a valid PDF file or directory")
        sys.exit(1)


if __name__ == "__main__":
    main()