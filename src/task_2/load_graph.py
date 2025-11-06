import os
import sys
import json
from pathlib import Path
from typing import Dict, List
from neo4j import GraphDatabase
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
from dotenv import load_dotenv
import requests

sys.path.append(str(Path(__file__).parent.parent))
load_dotenv()


class EmbeddingGenerator:
    
    def __init__(self):
        self.ollama_url = os.getenv('OLLAMA_BASE_URL', 'http://localhost:11434')
        self.model = os.getenv('OLLAMA_EMBEDDING_MODEL', 'nomic-embed-text')
    
    def generate(self, text: str) -> List[float]:
        if not text:
            return [0.0] * 768
        
        try:
            response = requests.post(
                f"{self.ollama_url}/api/embeddings",
                json={"model": self.model, "prompt": text},
                timeout=60
            )
            
            if response.status_code == 200:
                return response.json()['embedding']
            else:
                print(f"      Embedding failed: {response.status_code}")
                return [0.0] * 768
        except Exception as e:
            print(f"      Embedding error: {e}")
            return [0.0] * 768


class GraphLoader:
    
    def __init__(self):
        neo4j_uri = os.getenv('NEO4J_URI', 'bolt://localhost:7687')
        neo4j_user = os.getenv('NEO4J_USER', 'neo4j')
        neo4j_password = os.getenv('NEO4J_PASSWORD', 'password123')
        
        self.neo4j_driver = GraphDatabase.driver(neo4j_uri, auth=(neo4j_user, neo4j_password))
        
        qdrant_host = os.getenv('QDRANT_HOST', 'localhost')
        qdrant_port = int(os.getenv('QDRANT_PORT', '6333'))
        
        self.qdrant = QdrantClient(host=qdrant_host, port=qdrant_port)
        self.embedder = EmbeddingGenerator()
        
        self.setup_qdrant_collection()
    
    def close(self):
        self.neo4j_driver.close()
    
    def setup_qdrant_collection(self):
        collection_name = "legal_texts"
        
        try:
            self.qdrant.get_collection(collection_name)
            print(f"Qdrant collection exists\n")
        except:
            self.qdrant.create_collection(
                collection_name=collection_name,
                vectors_config=VectorParams(size=768, distance=Distance.COSINE)
            )
            print(f"Created Qdrant collection\n")
    
    def load_law(self, law_data: Dict):
        law_id = law_data['law_id']
        print(f"Loading law: {law_id}")
        print(f"  Title: {law_data['title']}")
        
        with self.neo4j_driver.session() as session:
            session.run("""
                MERGE (l:Law {id: $law_id})
                SET l.title = $title,
                    l.effective_date = $effective_date,
                    l.source_file = $source_file,
                    l.total_characters = $total_characters,
                    l.total_sections = $total_sections
            """, 
                law_id=law_id,
                title=law_data['title'],
                effective_date=law_data.get('effective_date'),
                source_file=law_data['metadata']['source_file'],
                total_characters=law_data['metadata']['total_characters'],
                total_sections=law_data['metadata']['total_sections']
            )
        
        self.load_sections(law_id, law_data.get('sections', []))
        print()
    
    def load_sections(self, law_id: str, sections: List[Dict]):
        vector_points = []
        point_id_start = self.get_next_point_id()
        
        for i, section in enumerate(sections):
            section_id = f"{law_id}_s{section['number']}"
            section_text = section['text']
            
            print(f"  Section {section['number']}: {len(section_text)} chars", end='')
            
            embedding = self.embedder.generate(section_text)
            
            with self.neo4j_driver.session() as session:
                session.run("""
                    MATCH (l:Law {id: $law_id})
                    MERGE (s:Section {id: $section_id})
                    SET s.number = $number,
                        s.text = $text
                    MERGE (l)-[:HAS_SECTION]->(s)
                """, 
                    law_id=law_id,
                    section_id=section_id,
                    number=section['number'],
                    text=section_text
                )
            
            vector_points.append(PointStruct(
                id=point_id_start + i,
                vector=embedding,
                payload={
                    "id": section_id,
                    "law_id": law_id,
                    "type": "section",
                    "number": section['number'],
                    "text": section_text
                }
            ))
            
            print(" - embedded")
        
        if vector_points:
            self.qdrant.upsert(
                collection_name="legal_texts",
                points=vector_points
            )
        
        print(f"  Loaded {len(sections)} sections")
    
    def get_next_point_id(self) -> int:
        try:
            collection_info = self.qdrant.get_collection("legal_texts")
            return collection_info.points_count
        except:
            return 0
    
    def load_from_directory(self, json_dir: str):
        json_path = Path(json_dir)
        json_files = list(json_path.glob('*.json'))
        
        print(f"Found {len(json_files)} JSON files\n")
        
        for json_file in json_files:
            try:
                with open(json_file, 'r', encoding='utf-8') as f:
                    law_data = json.load(f)
                
                self.load_law(law_data)
            except Exception as e:
                print(f"Error loading {json_file.name}: {e}\n")
        
        print("Loading complete")
        self.print_statistics()
    
    def print_statistics(self):
        with self.neo4j_driver.session() as session:
            stats = session.run("""
                MATCH (l:Law) 
                OPTIONAL MATCH (l)-[:HAS_SECTION]->(s:Section)
                RETURN 
                    COUNT(DISTINCT l) as laws,
                    COUNT(DISTINCT s) as sections
            """).single()
            
            print("\nGraph Statistics:")
            print(f"  Laws: {stats['laws']}")
            print(f"  Sections: {stats['sections']}")
            
            collection_info = self.qdrant.get_collection("legal_texts")
            print(f"  Vector embeddings: {collection_info.points_count}")


def main():
    if len(sys.argv) < 2:
        print("Usage: python load_graph.py <json_directory>")
        print("\nExample:")
        print("  python load_graph.py ../../output/")
        sys.exit(1)
    
    json_dir = sys.argv[1]
    
    if not Path(json_dir).exists():
        print(f"Error: Directory not found: {json_dir}")
        sys.exit(1)
    
    loader = GraphLoader()
    try:
        loader.load_from_directory(json_dir)
    finally:
        loader.close()


if __name__ == "__main__":
    main()