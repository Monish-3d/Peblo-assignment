import os
from dotenv import load_dotenv

load_dotenv()

GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./peblo.db")
FAISS_INDEX_PATH: str = os.getenv("FAISS_INDEX_PATH", "./faiss_index")

if not GEMINI_API_KEY:
    raise ValueError("GEMINI_API_KEY is not set. Please create a .env file from .env.example.")
