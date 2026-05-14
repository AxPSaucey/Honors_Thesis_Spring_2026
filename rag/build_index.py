import json
from pathlib import Path

import numpy as np
import pandas as pd
import faiss
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()
client = OpenAI()

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
OUT_DIR = Path(__file__).resolve().parent / "index"
OUT_DIR.mkdir(parents=True, exist_ok=True)

QUIZZES_CSV = DATA_DIR / "quizzes.csv"

EMBED_MODEL = "text-embedding-3-small"  
def row_to_text(row: pd.Series) -> str:
    
    return "\n".join([
        "TYPE: QUIZ_ITEM",
        f"ITEM_ID: {row.get('item_id','')}",
        f"TOPIC: {row.get('topic','')}",
        f"MODULE: {row.get('module','')}",
        f"QUESTION_TYPE: {row.get('question_type','')}",
        f"QUESTION: {row.get('question_text','')}",
        f"OPTIONS:\n{row.get('options','')}",
        f"CORRECT_ANSWER: {row.get('correct_answer','')}",
    ]).strip()

def embed_texts(texts: list[str]) -> np.ndarray:
    resp = client.embeddings.create(model=EMBED_MODEL, input=texts)  
    vecs = np.array([d.embedding for d in resp.data], dtype=np.float32)
    faiss.normalize_L2(vecs)  
    return vecs

def main():
    df = pd.read_csv(QUIZZES_CSV)

    docs = [row_to_text(r) for _, r in df.iterrows()]
    meta = [{
        "source": "quizzes",
        "item_id": df.loc[i, "item_id"] if "item_id" in df.columns else "",
        "topic": df.loc[i, "topic"] if "topic" in df.columns else "",
        "module": df.loc[i, "module"] if "module" in df.columns else "",
        "question_type": df.loc[i, "question_type"] if "question_type" in df.columns else "",
    } for i in range(len(df))]

    # Embed in batches
    BATCH = 64
    vec_list = []
    for i in range(0, len(docs), BATCH):
        vec_list.append(embed_texts(docs[i:i+BATCH]))
    vectors = np.vstack(vec_list)

    dim = vectors.shape[1]
    index = faiss.IndexFlatIP(dim) 
    
    index.add(vectors)
    
    #Checks
    print("Vectors shape:", vectors.shape)
    print("FAISS ntotal after add:", index.ntotal)
    print("First doc preview:\n", docs[0][:500])


    faiss.write_index(index, str(OUT_DIR / "faiss.index"))
    (OUT_DIR / "docs.jsonl").write_text("\n".join(json.dumps({"text": t}) for t in docs), encoding="utf-8")
    (OUT_DIR / "meta.jsonl").write_text("\n".join(json.dumps(m) for m in meta), encoding="utf-8")

    print(f"✅ Indexed {len(docs)} quiz items → {OUT_DIR}")

if __name__ == "__main__":
    main()