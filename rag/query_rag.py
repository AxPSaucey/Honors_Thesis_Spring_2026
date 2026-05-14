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
GEN_MODEL = "gpt-4.1-mini"

def load_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]

def embed_query(q: str) -> np.ndarray:
    resp = client.embeddings.create(model=EMBED_MODEL, input=[q])
    v = np.array([resp.data[0].embedding], dtype=np.float32)
    faiss.normalize_L2(v)
    return v

def retrieve(query: str, top_k: int = 5):
    index = faiss.read_index(str(INDEX_DIR / "faiss.index"))
    docs = load_jsonl(INDEX_DIR / "docs.jsonl")
    meta = load_jsonl(INDEX_DIR / "meta.jsonl")

    qv = embed_query(query)
    scores, idxs = index.search(qv, top_k)

    results = []
    for score, i in zip(scores[0], idxs[0]):
        if i == -1:
            continue
        results.append({
            "score": float(score),
            "meta": meta[i],
            "text": docs[i]["text"]
        })
    return results

def build_context(retrieved):
    parts = []
    for j, item in enumerate(retrieved, start=1):
        parts.append(
            f"[RETRIEVED ITEM {j}]\n"
            f"score: {item['score']:.4f}\n"
            f"metadata: {item['meta']}\n"
            f"{item['text']}"
        )
    return "\n\n".join(parts)

def generate_question(query: str, retrieved):
    context = build_context(retrieved)

    prompt = f"""
You are helping generate misconception-focused multiple-choice questions
for a software engineering course.

Use ONLY the retrieved context below.

Task:
Create 1 new multiple-choice question that is conceptually similar to the retrieved items,
but not copied verbatim.

Requirements:
- The question must target a realistic student misconception.
- Provide exactly 4 answer choices labeled A-D.
- Include exactly 1 correct answer.
- Include at least 1 plausible misconception-based distractor.
- Keep the distractors realistic and similar in tone to course quiz questions.
- After the question, provide:
  1. Correct answer letter
  2. Short explanation (2-4 sentences)
  3. Misconception targeted (1 sentence)

User query:
{query}

Retrieved context:
{context}
"""

    resp = client.responses.create(
        model=GEN_MODEL,
        input=prompt
    )
    return resp.output_text

def main():
    query = input("Query: ").strip()
    retrieved = retrieve(query, top_k=5)

    print("\n--- Top Retrieved ---")
    for item in retrieved:
        print(f"\nScore: {item['score']:.4f} | {item['meta']}")
        print(item["text"][:500], "...\n")

    do_generate = input("Generate new misconception question from these results? (y/n): ").strip().lower()
    if do_generate == "y":
        output = generate_question(query, retrieved)
        print("\n--- Generated Question ---\n")
        print(output)

if __name__ == "__main__":
    main()