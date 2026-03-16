import os

import faiss
import numpy as np
from langchain_google_genai import GoogleGenerativeAIEmbeddings

from app.config import GEMINI_API_KEY, FAISS_INDEX_PATH

embedder = GoogleGenerativeAIEmbeddings(
    model="models/gemini-embedding-001",
    google_api_key=GEMINI_API_KEY,
)

EMBEDDING_DIM = 3072
SIMILARITY_THRESHOLD = 0.85

INDEX_FILE = os.path.join(FAISS_INDEX_PATH, "questions.index")
IDS_FILE = os.path.join(FAISS_INDEX_PATH, "question_ids.npy")


def load_or_create_index():
    os.makedirs(FAISS_INDEX_PATH, exist_ok=True)
    if os.path.exists(INDEX_FILE) and os.path.exists(IDS_FILE):
        try:
            index = faiss.read_index(INDEX_FILE)
            if index.d != EMBEDDING_DIM:
                raise ValueError("wrong dimensions")
            ids = list(np.load(IDS_FILE, allow_pickle=True))
            return index, ids
        except Exception:
            pass
    return faiss.IndexFlatIP(EMBEDDING_DIM), []


faiss_index, question_ids = load_or_create_index()


def save_index():
    faiss.write_index(faiss_index, INDEX_FILE)
    np.save(IDS_FILE, np.array(question_ids, dtype=object))


def embed(text: str) -> np.ndarray:
    vec = np.array(embedder.embed_query(text), dtype=np.float32)
    norm = np.linalg.norm(vec)
    if norm > 0:
        vec /= norm
    return vec


def is_duplicate_question(question_text: str) -> bool:
    if faiss_index.ntotal == 0:
        return False
    vec = embed(question_text).reshape(1,-1)
    distances, _ = faiss_index.search(vec, min(3, faiss_index.ntotal))
    return float(distances[0][0]) >= SIMILARITY_THRESHOLD


def add_question_to_index(question_id: str, question_text: str):
    vec = embed(question_text).reshape(1, -1)
    faiss_index.add(vec)
    question_ids.append(question_id)
    save_index()
