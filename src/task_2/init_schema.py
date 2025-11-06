import os
import sys
from pathlib import Path
from neo4j import GraphDatabase
from dotenv import load_dotenv

sys.path.append(str(Path(__file__).parent.parent))
load_dotenv()


class SchemaInitializer:
    
    def __init__(self):
        uri = os.getenv('NEO4J_URI', 'bolt://localhost:7687')
        user = os.getenv('NEO4J_USER', 'neo4j')
        password = os.getenv('NEO4J_PASSWORD', 'password123')
        
        self.driver = GraphDatabase.driver(uri, auth=(user, password))
    
    def close(self):
        self.driver.close()
    
    def clear_database(self):
        print("Clearing existing data")
        with self.driver.session() as session:
            session.run("MATCH (n) DETACH DELETE n")
        print("Database cleared")
    
    def create_constraints(self):
        print("Creating constraints")
        with self.driver.session() as session:
            constraints = [
                "CREATE CONSTRAINT law_id IF NOT EXISTS FOR (l:Law) REQUIRE l.id IS UNIQUE",
                "CREATE CONSTRAINT section_id IF NOT EXISTS FOR (s:Section) REQUIRE s.id IS UNIQUE"
            ]
            
            for constraint in constraints:
                try:
                    session.run(constraint)
                    print(f"  Constraint created")
                except Exception:
                    print(f"  Constraint already exists")
    
    def create_indexes(self):
        print("Creating indexes")
        with self.driver.session() as session:
            indexes = [
                "CREATE INDEX law_title IF NOT EXISTS FOR (l:Law) ON (l.title)",
                "CREATE INDEX law_date IF NOT EXISTS FOR (l:Law) ON (l.effective_date)"
            ]
            
            for index in indexes:
                try:
                    session.run(index)
                    print(f"  Index created")
                except Exception:
                    print(f"  Index already exists")
    
    def verify_schema(self):
        print("Verifying schema")
        with self.driver.session() as session:
            result = session.run("SHOW CONSTRAINTS")
            constraints = list(result)
            print(f"  Constraints: {len(constraints)}")
            
            result = session.run("SHOW INDEXES")
            indexes = list(result)
            print(f"  Indexes: {len(indexes)}")
    
    def initialize(self, clear_existing=False):
        print("Initializing Neo4j schema\n")
        
        if clear_existing:
            self.clear_database()
            print()
        
        self.create_constraints()
        print()
        self.create_indexes()
        print()
        self.verify_schema()
        
        print("\nSchema initialization complete")


def main():
    clear = "--clear" in sys.argv
    
    if clear:
        confirm = input("Delete all existing data? (yes/no): ")
        if confirm.lower() != "yes":
            print("Cancelled")
            return
    
    initializer = SchemaInitializer()
    try:
        initializer.initialize(clear_existing=clear)
    finally:
        initializer.close()


if __name__ == "__main__":
    main()