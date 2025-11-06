import sys
from pathlib import Path
from .agent import LegalAgent

sys.path.append(str(Path(__file__).parent.parent))


def print_response(response: dict):
    print("\n" + "="*60)
    print("ANSWER")
    print("="*60)
    print(response['answer'])
    
    if response.get('sources'):
        print("\n" + "="*60)
        print(f"SOURCES ({len(response['sources'])} total)")
        print("="*60)
        for i, source in enumerate(response['sources'][:5], 1):
            print(f"\n{i}. Law {source.get('law_id')}, Section {source.get('section_number')}")
            print(f"   {source.get('section_text', '')[:200]}...")


def main():
    if len(sys.argv) < 2:
        print("Usage: python -m src.task_3.run_agent 'Your question here'")
        sys.exit(1)
    
    question = ' '.join(sys.argv[1:])
    
    agent = LegalAgent()
    
    try:
        response = agent.query(question)
        print_response(response)
    finally:
        agent.close()


if __name__ == "__main__":
    main()