import sys
sys.path.insert(0, '/app')

from app.rag_service import rag_answer, is_rag_available, rag_status

print("RAG available:", is_rag_available())
print("Status:", rag_status())
print()

result = rag_answer("Quels sont les frais de scolarité pour le cycle ingénieur à l'IIT Sfax ?", language="fr")
print("Reply:", result.get("reply"))
print("Sources:", len(result.get("sources", [])))
for s in result.get("sources", []):
    print(f"  - [{s['id']}] {s['titre']}")
print("Steps:", result.get("steps"))
