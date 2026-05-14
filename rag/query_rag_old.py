import json
from pathlib import Path

import numpy as np
import faiss
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()
client = OpenAI()

INDEX_DIR = Path(__file__).resolve().parent / "index"
EMBED_MODEL = "text-embedding-3-small"

def load_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]

def embed_query(q: str) -> np.ndarray:
    resp = client.embeddings.create(model=EMBED_MODEL, input=[q])
    v = np.array([resp.data[0].embedding], dtype=np.float32)
    faiss.normalize_L2(v)
    return v

def main():
    index = faiss.read_index(str(INDEX_DIR / "faiss.index"))
    docs = load_jsonl(INDEX_DIR / "docs.jsonl")
    meta = load_jsonl(INDEX_DIR / "meta.jsonl")

    query = input("Query: ").strip()
    top_k = 6

    qv = embed_query(query)
    scores, idxs = index.search(qv, top_k)
    
    #Checks
    print("FAISS ntotal loaded:", index.ntotal)
    print("Docs loaded:", len(docs))
    print("Meta loaded:", len(meta))

    print("\n--- Top Retrieved ---")
    for score, i in zip(scores[0], idxs[0]):
        m = meta[i]
        print(f"\nScore: {float(score):.3f} | {m}")
        print(docs[i]["text"][:700], "...\n")
        
    print("idxs:", idxs[0])

if __name__ == "__main__":
    main()