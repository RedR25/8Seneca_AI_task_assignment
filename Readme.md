# Czech Legal AI System
## Windows Setup

### Prerequisites
Install the following tools:

1. **TesseractOCR**: https://github.com/UB-Mannheim/tesseract/wiki
2. **Ollama**: https://ollama.com/download
3. **Docker Desktop**: https://docs.docker.com/desktop/setup/install/windows-install/

### Initial Setup
1. Clone the repository and navigate to project directory

2. Create virtual environment and install dependencies:
```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

3. Add Tesseract to PATH:
```bash
$env:PATH += ";C:\Program Files\Tesseract-OCR"
```

4. Pull required Ollama models:
```bash
ollama pull nomic-embed-text
ollama pull llama3.1:8b
```

5. Create `.env` file in project root:
```bash
# Neo4j
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=password123

# Qdrant
QDRANT_HOST=localhost
QDRANT_PORT=6333

# Ollama
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_EMBEDDING_MODEL=nomic-embed-text
OLLAMA_LLM_MODEL=llama3.1:8b

# Tesseract (Windows)
TESSERACT_PATH=C:\Program Files\Tesseract-OCR\tesseract.exe
```

6. Build pre-populated Neo4j Docker image:
```bash
python scripts/build_neo4j_image.py
```

7. Start all services:
```bash
docker-compose up -d
```

8. Verify services are running:
```bash
# Check Docker containers
docker ps

# Should see: czech-legal-neo4j, czech-legal-qdrant

# Access Neo4j Browser: http://localhost:7474
# Username: neo4j
# Password: password123

# Access Qdrant Dashboard: http://localhost:6333/dashboard
```

## Reference Documents

- https://www.e-sbirka.cz/sb/2012/90?zalozka=text
- https://www.e-sbirka.cz/sb/1993/1?zalozka=text

## Task 1: PDF Processing

Extract and structure legal text from PDF documents:
```bash
# Process full PDF
python src\task_1.py data\pdf\Sb_2012_34_Castka_OZ.pdf
python src\task_1.py data\pdf\Sb_2006_84_Castka_OZ.pdf

# Process first 10 pages only
python src\task_1.py data\pdf\Sb_2012_34_Castka_OZ.pdf --pages=10
python src\task_1.py data\pdf\Sb_2006_84_Castka_OZ.pdf --pages=10
```

Output: Structured JSON files in `output/` directory

## Task 2: Graph Database

Load structured legal data into Neo4j and Qdrant:

### Option A: Pre-populated Image (Recommended)

If you already ran `python scripts/build_neo4j_image.py`, your data is already loaded:
```bash
docker-compose up -d
```

### Option B: Manual Loading
```bash
cd src\task_2
python init_schema.py
python load_graph.py ..\..\output
cd ..\..
```

Verify:
- Neo4j Browser: http://localhost:7474
- Run query: `MATCH (l:Law)-[:HAS_SECTION]->(s:Section) RETURN count(l) as laws, count(s) as sections`

## Task 3: AI Agent

Query the legal database using the ReAct agent:
```bash
# Interactive mode
python -m src.task_3.run_agent

# Single query
python -m src.task_3.run_agent "What are working hour regulations?"

# Run test cases
python -m src.task_3.test_cases
```

The agent will:
1. Retrieve relevant legal sections (vector + graph search)
2. Generate answer using LLM with retrieved context
3. Display reasoning trace

## Task 4: REST API

Start the FastAPI backend:
```bash
uvicorn src.task_4.main:app --reload --host 0.0.0.0 --port 8000
```

Access:
- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

### API Endpoints
```bash
# Health check
curl http://localhost:8000/health

# Database statistics
curl http://localhost:8000/stats

# Query AI agent
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d "{\"question\": \"What are employee rights?\", \"max_sources\": 5}"

# Graph search
curl -X POST http://localhost:8000/search/graph \
  -H "Content-Type: application/json" \
  -d "{\"keyword\": \"employee\", \"limit\": 5}"

# Vector search
curl -X POST http://localhost:8000/search/vector \
  -H "Content-Type: application/json" \
  -d "{\"query\": \"working hours\", \"limit\": 5}"

# Hybrid search
curl -X POST http://localhost:8000/search/hybrid \
  -H "Content-Type: application/json" \
  -d "{\"query\": \"employment contract\", \"limit\": 5}"
```

## Project Structure
```
├── src/
│   ├── task_1.py              # PDF processing
│   ├── task_2/
│   │   ├── init_schema.py     # Neo4j schema setup
│   │   ├── load_graph.py      # Data loader
│   │   └── GRAPH_SCHEMA.md    # Schema documentation
│   ├── task_3/
│   │   ├── agent.py           # ReAct agent
│   │   ├── tools.py           # Search tools
│   │   ├── prompts.py         # LLM prompts
│   │   ├── run_agent.py       # CLI interface
│   │   └── test_cases.py      # Test suite
│   └── task_4/
│       ├── main.py            # FastAPI app
│       ├── models.py          # Pydantic models
│       └── dependencies.py    # Shared dependencies
├── scripts/
│   └── build_neo4j_image.py   # Docker image builder
├── data/
│   └── pdf/                   # Input PDFs
├── output/                     # Processed JSON files
├── docker-compose.yml
├── requirements.txt
├── .env
└── README.md
```

## Troubleshooting

### Ollama Model Crashes

If `llama3.1:8b` keeps crashing:
```bash
# Try smaller model
ollama pull llama3.2:3b

# Update .env
OLLAMA_LLM_MODEL=llama3.2:3b
```

### Neo4j Connection Issues
```bash
# Restart Neo4j
docker-compose restart neo4j

# Check logs
docker logs czech-legal-neo4j
```

### Qdrant Issues
```bash
# Restart Qdrant
docker-compose restart qdrant

# Check logs
docker logs czech-legal-qdrant
```

### Port Conflicts

If ports 7474, 7687, 6333, or 8000 are already in use:
```bash
# Check what's using the port
netstat -ano | findstr :7474

# Kill the process or change ports in docker-compose.yml and .env
```

## Stopping Services
```bash
# Stop all containers
docker-compose down

# Stop and remove volumes (deletes data)
docker-compose down -v
```

## Development

### Adding New PDFs

1. Place PDF in `data/pdf/`
2. Process: `python src\task_1.py data\pdf\your_file.pdf`
3. Load: `python src\task_2\load_graph.py output`

### Rebuilding Neo4j Image

After adding new legal documents:
```bash
python scripts/build_neo4j_image.py
docker-compose up -d --force-recreate
```

## License

This project is for educational and assessment purposes.