import chromadb

client = chromadb.PersistentClient(path="/app/chroma_agentic")
col = client.get_collection("smartcampus_agentic")

print(f"Total chunks: {col.count()}")

results = col.get(limit=200, include=["metadatas", "documents"])

# Documents uniques
docs = set(m["document"] for m in results["metadatas"])
print("\nDocuments dans ChromaDB:")
for d in sorted(docs):
    count = sum(1 for m in results["metadatas"] if m["document"] == d)
    print(f"  - {d} ({count} chunks)")

# Chercher des mots clés financiers
keywords = ["scolarit", "frais", "cout", "coût", "dinar", "TND", "tarif", "annuel", "mensuel"]
print("\nRecherche de mots-clés financiers:")
for kw in keywords:
    found = [doc for doc in results["documents"] if kw.lower() in doc.lower()]
    print(f"  '{kw}': {len(found)} chunks")

# Aperçu de 2 chunks
print("\nAperçu de 2 chunks:")
for doc, meta in zip(results["documents"][:2], results["metadatas"][:2]):
    print(f"  [{meta.get('id')}] {meta.get('titre')}")
    print(f"  {doc[:200]}")
    print()
