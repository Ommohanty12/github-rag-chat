from langchain_text_splitters import (
    RecursiveCharacterTextSplitter,
    Language,
)

from config import CHUNK_SIZE, CHUNK_OVERLAP

# Map file extensions to LangChain's language enum for smarter splitting
EXT_TO_LANGUAGE = {
    ".py": Language.PYTHON,
    ".js": Language.JS,
    ".jsx": Language.JS,
    ".ts": Language.TS,
    ".tsx": Language.TS,
    ".java": Language.JAVA,
    ".go": Language.GO,
    ".rb": Language.RUBY,
    ".php": Language.PHP,
    ".c": Language.C if hasattr(Language, "C") else None,
    ".cpp": Language.CPP,
    ".rs": Language.RUST,
    ".kt": Language.KOTLIN,
    ".swift": Language.SWIFT,
    ".md": Language.MARKDOWN,
    ".mdx": Language.MARKDOWN,
}


def get_splitter(extension: str):
    language = EXT_TO_LANGUAGE.get(extension)
    if language:
        try:
            return RecursiveCharacterTextSplitter.from_language(
                language=language,
                chunk_size=CHUNK_SIZE,
                chunk_overlap=CHUNK_OVERLAP,
            )
        except Exception:
            pass  # fall back to plain splitter below

    # Plain text fallback for configs, json, txt, or unsupported languages
    return RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
    )


def chunk_file(file_dict: dict, repo_name: str) -> list[dict]:
    """
    Splits one file's content into chunks with attached metadata.
    file_dict = {"rel_path", "content", "extension"}
    Returns list of {"text", "metadata": {...}}
    """
    splitter = get_splitter(file_dict["extension"])
    raw_chunks = splitter.split_text(file_dict["content"])

    chunks = []
    for idx, chunk_text in enumerate(raw_chunks):
        chunks.append({
            "text": chunk_text,
            "metadata": {
                "repo": repo_name,
                "file_path": file_dict["rel_path"],
                "chunk_index": idx,
                "extension": file_dict["extension"],
            },
        })
    return chunks


def chunk_repo_files(files: list[dict], repo_name: str) -> list[dict]:
    """Chunks every file in the repo and returns a flat list of chunks."""
    all_chunks = []
    for f in files:
        all_chunks.extend(chunk_file(f, repo_name))
    return all_chunks
