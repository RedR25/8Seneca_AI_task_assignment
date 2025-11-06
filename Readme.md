Windows only set up:
TesseractOCR: https://github.com/UB-Mannheim/tesseract/wiki
Ollama: https://ollama.com/download
Ensure that these files are available:
1) requirements.txt
2) docker-compose.yml

python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt

$env:PATH += ";C:\Program Files\Tesseract-OCR"
ollama pull nomic-embed-text
ollama pull llama3.1:8b

link to documents:
https://www.e-sbirka.cz/sb/2012/90?zalozka=text
https://www.e-sbirka.cz/sb/1993/1?zalozka=text

task 1:
```



python src\task_1.py data\pdf\Sb_2006_84_Castka_OZ.pdf
or
python src\task_1.py data\pdf\Sb_2006_84_Castka_OZ.pdf --pages=10
```



Task 2:
cd src
cd task_2
python init_schema.py
python load_graph.py ..\..\output