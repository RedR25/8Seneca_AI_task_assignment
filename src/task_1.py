import sys
import re
import json
import os
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Optional
from io import BytesIO

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

try:
    import fitz  # type: ignore
except ImportError:
    print("Error: PyMuPDF not installed")
    sys.exit(1)

try:
    from PIL import Image
except ImportError:
    print("Error: Pillow not installed")
    sys.exit(1)

try:
    import pytesseract  # type: ignore
    TESSERACT_AVAILABLE = True
except ImportError:
    TESSERACT_AVAILABLE = False


class CzechLegalProcessor:
    
    def __init__(self, max_pages: Optional[int] = None):
        self.max_pages = max_pages
        self.tesseract_available = TESSERACT_AVAILABLE
        
        if self.tesseract_available:
            tesseract_path = os.getenv('TESSERACT_PATH')
            if tesseract_path:
                pytesseract.pytesseract.tesseract_cmd = tesseract_path
    
    def extract_with_ocr(self, pdf_path: str) -> str:
        doc = fitz.open(pdf_path)  # type: ignore
        full_text = []
        
        total_pages = len(doc)
        pages_to_process = min(self.max_pages, total_pages) if self.max_pages else total_pages
        
        print(f"Extracting {pages_to_process} of {total_pages} pages")
        
        for page_num in range(pages_to_process):
            print(f"  Page {page_num + 1}/{pages_to_process}...", end=' ')
            page = doc[page_num]
            
            pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))
            img_bytes = pix.tobytes("png")
            
            try:
                image = Image.open(BytesIO(img_bytes))
                text = pytesseract.image_to_string(image, lang='ces')
                full_text.append(text)
                print(f"{len(text)} chars")
            except Exception as e:
                print(f"failed: {e}")
        
        doc.close()
        return '\n'.join(full_text)
    
    def parse_law(self, text: str, source_file: str) -> Dict:
        law_id = self.extract_law_id(text)
        title = self.extract_title(text)
        effective_date = self.extract_date(text)
        sections = self.extract_sections(text)
        
        return {
            'law_id': law_id,
            'title': title,
            'effective_date': effective_date,
            'agency': None,
            'sections': sections,
            'metadata': {
                'processed_date': datetime.now().isoformat(),
                'source_file': source_file,
                'total_characters': len(text),
                'total_sections': len(sections)
            }
        }
    
    def extract_law_id(self, text: str) -> str:
        match = re.search(r'(\d+/\d{4})', text[:2000])
        if match:
            return match.group(1)
        
        match = re.search(r'č\.\s*(\d+)\s*/\s*(\d{4})', text[:2000])
        if match:
            return f"{match.group(1)}/{match.group(2)}"
        
        return "unknown"
    
    def extract_title(self, text: str) -> str:
        lines = text.split('\n')[:30]
        
        for line in lines:
            line = line.strip()
            if 'zákon' in line.lower() and len(line) > 10 and len(line) < 150:
                return line
        
        return "Unknown Law"
    
    def extract_date(self, text: str) -> Optional[str]:
        match = re.search(r'ze dne\s+(\d{1,2})\.\s*(\w+)\s+(\d{4})', text[:2000])
        if match:
            day = match.group(1)
            month_name = match.group(2)
            year = match.group(3)
            
            months = {
                'ledna': '01', 'února': '02', 'března': '03', 'dubna': '04',
                'května': '05', 'června': '06', 'července': '07', 'srpna': '08',
                'září': '09', 'října': '10', 'listopadu': '11', 'prosince': '12'
            }
            
            month = months.get(month_name.lower(), '01')
            return f"{year}-{month}-{day.zfill(2)}"
        
        return None
    
    def extract_sections(self, text: str) -> List[Dict]:
        sections = []
        
        pattern = re.compile(r'(?:^|\n)s\s*(\d+)\s*\n', re.MULTILINE | re.IGNORECASE)
        matches = list(pattern.finditer(text))
        
        for i, match in enumerate(matches):
            section_num = match.group(1)
            start_pos = match.end()
            
            if i + 1 < len(matches):
                end_pos = matches[i + 1].start()
            else:
                end_pos = start_pos + 2000
            
            section_text = text[start_pos:end_pos].strip()
            
            paragraphs = section_text.split('\n\n')
            clean_text = ' '.join([p.strip() for p in paragraphs if p.strip()])[:1000]
            
            sections.append({
                'number': section_num,
                'text': clean_text
            })
        
        return sections
    
    def save_json(self, data: Dict, output_dir: str = 'output') -> Path:
        output_path = Path(output_dir)
        output_path.mkdir(exist_ok=True)
        
        filename = f"{data['law_id'].replace('/', '_')}.json"
        filepath = output_path / filename
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        
        print(f"\nSaved to: {filepath}")
        return filepath
    
    def process(self, pdf_path: str):
        if not self.tesseract_available:
            print("Error: Tesseract not available")
            sys.exit(1)
        
        print(f"\nProcessing: {pdf_path}\n")
        
        text = self.extract_with_ocr(pdf_path)
        print(f"\nExtracted {len(text)} characters")
        
        result = self.parse_law(text, Path(pdf_path).name)
        print(f"Law ID: {result['law_id']}")
        print(f"Title: {result['title']}")
        print(f"Sections found: {len(result['sections'])}")
        
        self.save_json(result)
        
        return result


def main():
    if len(sys.argv) < 2:
        print("Usage: python task_1.py <pdf_file> [--pages=5]")
        sys.exit(1)
    
    pdf_path = sys.argv[1]
    max_pages = None
    
    for arg in sys.argv:
        if arg.startswith("--pages="):
            try:
                max_pages = int(arg.split("=")[1])
            except:
                print(f"Invalid pages value")
                sys.exit(1)
    
    if not Path(pdf_path).exists():
        print(f"Error: File not found: {pdf_path}")
        sys.exit(1)
    
    processor = CzechLegalProcessor(max_pages=max_pages)
    result = processor.process(pdf_path)
    
    print("\n" + "="*60)
    print("Summary")
    print("="*60)
    print(json.dumps({
        'law_id': result['law_id'],
        'title': result['title'],
        'effective_date': result['effective_date'],
        'total_sections': len(result['sections'])
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()