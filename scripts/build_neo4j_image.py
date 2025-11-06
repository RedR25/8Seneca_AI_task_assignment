import os
import sys
import time
import subprocess
from pathlib import Path
from neo4j import GraphDatabase
from dotenv import load_dotenv

load_dotenv()

class Neo4jImageBuilder:
    
    def __init__(self):
        self.temp_container = "czech-legal-neo4j-builder"
        self.image_name = "czech-legal-neo4j:preloaded"
    
    def run_command(self, cmd: list, check=True, capture=True):
        if capture:
            result = subprocess.run(cmd, check=check, capture_output=True, text=True)
            if result.returncode != 0 and check:
                print(f"Error: {result.stderr}")
            return result
        else:
            return subprocess.run(cmd, check=check)
    
    def ensure_qdrant_running(self):
        print("\nChecking Qdrant...")
        result = subprocess.run(
            ["docker", "ps", "--filter", "name=czech-legal-qdrant", "--format", "{{.Names}}"],
            capture_output=True,
            text=True
        )
        
        if "czech-legal-qdrant" in result.stdout:
            print("Qdrant is running")
            return
        
        print("Starting Qdrant...")
        self.run_command(["docker-compose", "up", "-d", "qdrant"], check=False)
        time.sleep(10)
    
    def stop_neo4j_if_running(self):
        print("\nChecking existing Neo4j...")
        result = subprocess.run(
            ["docker", "ps", "--filter", "name=czech-legal-neo4j", "--format", "{{.Names}}"],
            capture_output=True,
            text=True
        )
        
        if "czech-legal-neo4j" in result.stdout:
            print("Stopping existing Neo4j...")
            self.run_command(["docker-compose", "stop", "neo4j"], check=False)
            self.run_command(["docker-compose", "rm", "-f", "neo4j"], check=False)
            time.sleep(3)
    
    def build(self):
        self.ensure_qdrant_running()
        self.stop_neo4j_if_running()
        
        print("\nCleaning up old builder container...")
        subprocess.run(
            ["docker", "rm", "-f", self.temp_container], 
            stderr=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL
        )
        
        print("\nStarting temporary Neo4j...")
        result = self.run_command([
            "docker", "run", "-d",
            "--name", self.temp_container,
            "--network", "8_seneca_legal-ai-network",
            "-p", "7687:7687",
            "-p", "7474:7474",
            "-e", "NEO4J_AUTH=neo4j/password123",
            "-e", 'NEO4J_PLUGINS=["apoc"]',
            "neo4j:5.14.0"
        ])
        
        if result.returncode != 0:
            raise Exception("Failed to start Neo4j container")
        
        print("Container started")
        
        print("\nWaiting for Neo4j (40 seconds)...")
        time.sleep(40)
        
        print("Verifying Neo4j connection...")
        connected = False
        for attempt in range(6):
            try:
                driver = GraphDatabase.driver(
                    "bolt://localhost:7687",
                    auth=("neo4j", "password123")
                )
                driver.verify_connectivity()
                driver.close()
                print("Neo4j ready")
                connected = True
                break
            except Exception:
                if attempt < 5:
                    time.sleep(5)
        
        if not connected:
            raise Exception("Neo4j connection failed")
        
        print("\nInitializing schema...")
        sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
        from task_2.init_schema import SchemaInitializer
        
        initializer = SchemaInitializer()
        try:
            initializer.initialize(clear_existing=False)
        finally:
            initializer.close()
        
        print("\nLoading data...")
        from task_2.load_graph import GraphLoader
        
        output_dir = Path(__file__).parent.parent / "output"
        if not output_dir.exists():
            raise Exception(f"Output directory not found: {output_dir}")
        
        json_files = list(output_dir.glob("*.json"))
        if not json_files:
            raise Exception(f"No JSON files in {output_dir}")
        
        loader = GraphLoader()
        try:
            loader.load_from_directory(str(output_dir))
        finally:
            loader.close()
        
        print("\nVerifying data...")
        driver = GraphDatabase.driver(
            "bolt://localhost:7687",
            auth=("neo4j", "password123")
        )
        
        with driver.session() as session:
            stats = session.run("""
                MATCH (l:Law)
                OPTIONAL MATCH (l)-[:HAS_SECTION]->(s:Section)
                RETURN count(DISTINCT l) as laws, count(DISTINCT s) as sections
            """).single()
            
            print(f"Laws: {stats['laws']}, Sections: {stats['sections']}")
            
            if stats['laws'] == 0:
                raise Exception("No data loaded")
        
        driver.close()
        
        print("\nStopping container...")
        self.run_command(["docker", "stop", self.temp_container], capture=False)
        
        print("\nCreating image...")
        self.run_command([
            "docker", "commit",
            self.temp_container,
            self.image_name
        ])
        
        print("\nCleaning up...")
        self.run_command(["docker", "rm", self.temp_container])
        
        print(f"\nImage created: {self.image_name}")
        print("\nNext: docker-compose up -d")

def main():
    print("Neo4j Image Builder - Pre-populated with Legal Data\n")
    print("Requirements:")
    print("- Docker running")
    print("- JSON files in output/")
    print("- Ollama running\n")
    
    confirm = input("Continue? (yes/no): ")
    if confirm.lower() != "yes":
        return
    
    builder = Neo4jImageBuilder()
    try:
        builder.build()
        print("\nBuild completed successfully")
    except Exception as e:
        print(f"\nBuild failed: {e}")
        subprocess.run(
            ["docker", "rm", "-f", builder.temp_container],
            stderr=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL
        )
        sys.exit(1)

if __name__ == "__main__":
    main()