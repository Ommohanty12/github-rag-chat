import os
from dotenv import load_dotenv

load_dotenv()

# --- Google Gemini (embeddings + chat) ---
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")

# --- Qdrant vector database ---
QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333")
QDRANT_API_KEY = os.getenv("QDRANT_API_KEY", "")  # leave blank for local Qdrant

# --- Models ---
EMBEDDING_MODEL = "models/gemini-embedding-001"
CHAT_MODEL = "gemini-2.5-flash"

# --- Ingestion limits (keep these to stay inside free tiers) ---
MAX_FILES_PER_REPO = 500
MAX_FILE_SIZE_BYTES = 200_000  # skip files larger than ~200KB
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 150

# File extensions worth indexing
ALLOWED_EXTENSIONS = {
    ".py", ".js", ".ts", ".jsx", ".tsx", ".java", ".go", ".rb", ".php",
    ".c", ".cpp", ".h", ".hpp", ".cs", ".rs", ".swift", ".kt",
    ".md", ".mdx", ".json", ".yaml", ".yml", ".txt", ".toml",".html", ".htm", ".css", ".scss", ".sass", ".vue", ".svelte",
}

# Folders to always skip
IGNORED_DIRS = {
    ".git", "node_modules", "venv", ".venv", "__pycache__",
    "dist", "build", ".next", "target", "vendor", ".idea", ".vscode",
}