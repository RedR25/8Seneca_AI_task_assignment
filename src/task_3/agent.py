import os
import json
from typing import Dict, List, Any
import requests
from dotenv import load_dotenv
from .tools import SearchTools

load_dotenv()


class LegalAgent:
    
    def __init__(self):
        self.tools = SearchTools()
        self.ollama_url = os.getenv('OLLAMA_BASE_URL', 'http://localhost:11434')
        self.llm_model = os.getenv('OLLAMA_LLM_MODEL', 'llama3.1:8b')
        self.reasoning_trace = []
    
    def close(self):
        self.tools.close()
    
    def log(self, step: str, content: str):
        print(f"\n[{step}]")
        print(content)
        print("-" * 60)
        self.reasoning_trace.append({'step': step, 'content': content})
    
    def retrieve(self, question: str) -> List[Dict[str, Any]]:
        self.log("STEP 1: Retrieval", f"Question: {question}")
        
        self.log("Trying Vector Search", "Semantic search for relevant sections")
        vector_results = self.tools.vector_search(question, limit=5)
        
        self.log("Trying Graph Search", "Keyword-based search")
        graph_results = self.tools.graph_search(keyword=question, limit=5)
        
        seen = set()
        combined = []
        
        for result in vector_results:
            key = (result.get('law_id'), result.get('section_number'))
            if key not in seen:
                seen.add(key)
                combined.append(result)
        
        for result in graph_results:
            key = (result.get('law_id'), result.get('section_number'))
            if key not in seen:
                seen.add(key)
                combined.append(result)
        
        self.log("Retrieved Results", f"Found {len(combined)} unique sections")
        
        if combined:
            preview = ""
            for i, r in enumerate(combined[:3], 1):
                preview += f"\n{i}. Law {r.get('law_id')}, Section {r.get('section_number')}\n"
                preview += f"   {r.get('section_text', '')[:150]}...\n"
            self.log("Top Results Preview", preview)
        
        return combined
    
    def generate(self, question: str, context: List[Dict[str, Any]]) -> str:
        self.log("STEP 2: Generation", "Generating answer with LLM")
        
        if not context:
            return "No relevant information found in the Czech legal database."
        
        context_text = ""
        for i, doc in enumerate(context[:5], 1):
            context_text += f"\n[{i}] Law {doc.get('law_id')}, Section {doc.get('section_number')}:\n"
            context_text += f"{doc.get('section_text', '')}\n"
        
        prompt = f"""You are a Czech legal assistant. Answer the question based ONLY on the provided legal text.

Question: {question}

Legal Context:
{context_text}

Instructions:
- Answer in clear, concise language
- Cite sources using format [Law ID, Section X]
- If the context doesn't contain the answer, say so
- Do not make up information

Answer:"""
        
        try:
            response = requests.post(
                f"{self.ollama_url}/api/generate",
                json={
                    "model": self.llm_model,
                    "prompt": prompt,
                    "stream": False,
                    "options": {
                        "temperature": 0.3,
                        "num_predict": 500
                    }
                },
                timeout=120
            )
            
            if response.status_code == 200:
                answer = response.json().get('response', '')
                self.log("LLM Response", answer[:300] + "..." if len(answer) > 300 else answer)
                return answer
            else:
                error = f"LLM error: HTTP {response.status_code}"
                self.log("LLM Error", error)
                return self.fallback_answer(context)
        
        except Exception as e:
            self.log("LLM Error", str(e))
            return self.fallback_answer(context)
    
    def fallback_answer(self, context: List[Dict[str, Any]]) -> str:
        answer = "Based on Czech legal documents:\n\n"
        for i, doc in enumerate(context[:3], 1):
            answer += f"{i}. Law {doc.get('law_id')}, Section {doc.get('section_number')}:\n"
            answer += f"{doc.get('section_text', '')[:400]}...\n\n"
        return answer
    
    def query(self, question: str) -> Dict[str, Any]:
        self.reasoning_trace = []
        
        print("\n" + "="*60)
        print("REASONING TRACE")
        print("="*60)
        
        self.log("Query Start", question)
        
        context = self.retrieve(question)
        
        answer = self.generate(question, context)
        
        self.log("Query Complete", f"Generated {len(answer)} character response")
        
        return {
            'answer': answer,
            'sources': context,
            'reasoning_trace': self.reasoning_trace
        }