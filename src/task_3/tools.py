import os
from typing import List, Dict, Any
from neo4j import GraphDatabase
from qdrant_client import QdrantClient
import requests
from dotenv import load_dotenv

load_dotenv()


class SearchTools:
    
    def __init__(self):
        neo4j_uri = os.getenv('NEO4J_URI', 'bolt://localhost:7687')
        neo4j_user = os.getenv('NEO4J_USER', 'neo4j')
        neo4j_password = os.getenv('NEO4J_PASSWORD', 'password123')
        self.neo4j_driver = GraphDatabase.driver(neo4j_uri, auth=(neo4j_user, neo4j_password))
        
        qdrant_host = os.getenv('QDRANT_HOST', 'localhost')
        qdrant_port = int(os.getenv('QDRANT_PORT', '6333'))
        self.qdrant = QdrantClient(host=qdrant_host, port=qdrant_port)
        
        self.ollama_url = os.getenv('OLLAMA_BASE_URL', 'http://localhost:11434')
        self.embedding_model = os.getenv('OLLAMA_EMBEDDING_MODEL', 'nomic-embed-text')
    
    def close(self):
        self.neo4j_driver.close()
    
    def generate_embedding(self, text: str) -> List[float]:
        try:
            response = requests.post(
                f"{self.ollama_url}/api/embeddings",
                json={"model": self.embedding_model, "prompt": text},
                timeout=60
            )
            if response.status_code == 200:
                return response.json()['embedding']
        except Exception as e:
            print(f"Embedding error: {e}")
        return []
    
    def graph_search(self, law_id: str = None, section_number: str = None, 
                     keyword: str = None, limit: int = 5) -> List[Dict[str, Any]]:
        """Search using Cypher queries on Neo4j graph structure"""
        
        with self.neo4j_driver.session() as session:
            if law_id and section_number:
                query = """
                    MATCH (l:Law {id: $law_id})-[:HAS_SECTION]->(s:Section {number: $section_number})
                    RETURN l.id as law_id, l.title as law_title, 
                           s.number as section_number, s.text as section_text
                """
                result = session.run(query, law_id=law_id, section_number=section_number)
            
            elif law_id:
                query = """
                    MATCH (l:Law {id: $law_id})-[:HAS_SECTION]->(s:Section)
                    RETURN l.id as law_id, l.title as law_title,
                           s.number as section_number, s.text as section_text
                    LIMIT $limit
                """
                result = session.run(query, law_id=law_id, limit=limit)
            
            elif keyword:
                query = """
                    MATCH (l:Law)-[:HAS_SECTION]->(s:Section)
                    WHERE toLower(s.text) CONTAINS toLower($keyword)
                       OR toLower(l.title) CONTAINS toLower($keyword)
                    RETURN l.id as law_id, l.title as law_title,
                           s.number as section_number, s.text as section_text
                    LIMIT $limit
                """
                result = session.run(query, keyword=keyword, limit=limit)
            
            else:
                query = """
                    MATCH (l:Law)-[:HAS_SECTION]->(s:Section)
                    RETURN l.id as law_id, l.title as law_title,
                           s.number as section_number, s.text as section_text
                    LIMIT $limit
                """
                result = session.run(query, limit=limit)
            
            results = []
            for record in result:
                results.append({
                    'law_id': record['law_id'],
                    'law_title': record['law_title'],
                    'section_number': record['section_number'],
                    'section_text': record['section_text'],
                    'source': 'graph'
                })
            
            return results
    
    def vector_search(self, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        """Search using vector similarity in Qdrant"""
        
        query_vector = self.generate_embedding(query)
        if not query_vector:
            return []
        
        try:
            search_result = self.qdrant.search(
                collection_name="legal_texts",
                query_vector=query_vector,
                limit=limit
            )
            
            results = []
            for hit in search_result:
                results.append({
                    'law_id': hit.payload.get('law_id'),
                    'section_number': hit.payload.get('number'),
                    'section_text': hit.payload.get('text'),
                    'score': hit.score,
                    'source': 'vector'
                })
            
            return results
        
        except Exception as e:
            print(f"Vector search error: {e}")
            return []
    
    def hybrid_search(self, query: str, law_id: str = None, 
                      limit: int = 5) -> List[Dict[str, Any]]:
        """Combine graph and vector search results"""
        
        vector_results = self.vector_search(query, limit=limit)
        
        graph_results = []
        if law_id:
            graph_results = self.graph_search(law_id=law_id, limit=limit)
        else:
            keywords = query.split()[:3]
            for keyword in keywords:
                graph_results.extend(self.graph_search(keyword=keyword, limit=2))
        
        seen = set()
        combined = []
        
        for result in vector_results:
            key = (result.get('law_id'), result.get('section_number'))
            if key not in seen:
                seen.add(key)
                result['source'] = 'hybrid_vector'
                combined.append(result)
        
        for result in graph_results:
            key = (result.get('law_id'), result.get('section_number'))
            if key not in seen:
                seen.add(key)
                result['source'] = 'hybrid_graph'
                combined.append(result)
        
        return combined[:limit]