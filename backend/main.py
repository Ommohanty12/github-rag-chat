from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from services.repo_loader import clone_repo, collect_files, cleanup_repo
from services.chunker import chunk_repo_files
from services.embeddings import embed_texts, embed_query
from services.vector_store import (
    collection_name_for_repo,
    collection_exists,
    create_collection,
    upsert_chunks,
    search,
    list_indexed_files,
    get_chunks_for_files,
)
from services.llm import answer_question, stream_answer_question

app = FastAPI(title="GitHub RAG Chat API")

# Allow your frontend (adjust origin when you deploy) to call this API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # tighten this to your frontend's real URL in production
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Sources"],
)


class IndexRequest(BaseModel):
    github_url: str


class AskRequest(BaseModel):
    github_url: str
    question: str


@app.get("/")
def health_check():
    return {"status": "ok", "message": "GitHub RAG Chat API is running"}


@app.post("/index-repo")
def index_repo(req: IndexRequest):
    """
    Clones a public GitHub repo, chunks its files, embeds them,
    and stores the vectors in a dedicated Qdrant collection.
    """
    collection = collection_name_for_repo(req.github_url)

    if collection_exists(collection):
        return {"status": "already_indexed", "collection": collection}

    repo_path = None
    try:
        repo_path = clone_repo(req.github_url)
        files = collect_files(repo_path)

        if not files:
            raise HTTPException(status_code=400, detail="No indexable files found in this repo.")

        chunks = chunk_repo_files(files, repo_name=req.github_url)
        texts = [c["text"] for c in chunks]

        vectors = embed_texts(texts, task_type="retrieval_document")

        create_collection(collection)
        upsert_chunks(collection, chunks, vectors)

        return {
            "status": "indexed",
            "collection": collection,
            "files_indexed": len(files),
            "chunks_created": len(chunks),
        }
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Indexing failed: {e}")
    finally:
        if repo_path:
            cleanup_repo(repo_path)


@app.post("/ask")
def ask(req: AskRequest):
    """
    Answers a question about a previously indexed repo.
    """
    collection = collection_name_for_repo(req.github_url)

    if not collection_exists(collection):
        raise HTTPException(
            status_code=404,
            detail="This repo hasn't been indexed yet. Call /index-repo first.",
        )

    try:
        indexed_files = list_indexed_files(collection)

        question_lower = req.question.lower()
        matched_files = [
            f for f in indexed_files
            if f.lower() in question_lower or f.split("/")[-1].lower() in question_lower
        ]

        if not matched_files:
            ext_keywords = {".html": "html", ".css": "css", ".js": "javascript",
                             ".py": "python", ".md": "readme"}
            for ext, keyword in ext_keywords.items():
                if keyword in question_lower:
                    matched_files.extend([f for f in indexed_files if f.lower().endswith(ext)])

        if matched_files:
            retrieved_chunks = get_chunks_for_files(collection, matched_files)
        else:
            query_vector = embed_query(req.question)
            retrieved_chunks = search(collection, query_vector, top_k=8)

        if not retrieved_chunks:
            return {"answer": "I couldn't find anything relevant in the repo for that question.", "sources": []}

        answer = answer_question(req.question, retrieved_chunks)
        sources = list({c["file_path"] for c in retrieved_chunks})

        return {"answer": answer, "sources": sources}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Query failed: {e}")


def _resolve_retrieved_chunks(collection: str, question: str) -> list[dict]:
    """Shared retrieval logic used by both /ask and /ask-stream."""
    indexed_files = list_indexed_files(collection)
    question_lower = question.lower()

    matched_files = [
        f for f in indexed_files
        if f.lower() in question_lower or f.split("/")[-1].lower() in question_lower
    ]

    if not matched_files:
        ext_keywords = {".html": "html", ".css": "css", ".js": "javascript",
                         ".py": "python", ".md": "readme"}
        for ext, keyword in ext_keywords.items():
            if keyword in question_lower:
                matched_files.extend([f for f in indexed_files if f.lower().endswith(ext)])

    if matched_files:
        return get_chunks_for_files(collection, matched_files)
    else:
        query_vector = embed_query(question)
        return search(collection, query_vector, top_k=8)


@app.post("/ask-stream")
def ask_stream(req: AskRequest):
    """
    Same as /ask, but streams the answer token-by-token as it's generated.
    Sources are sent back in the X-Sources response header (comma-separated file paths),
    available to the frontend as soon as the stream starts.
    """
    collection = collection_name_for_repo(req.github_url)

    if not collection_exists(collection):
        raise HTTPException(
            status_code=404,
            detail="This repo hasn't been indexed yet. Call /index-repo first.",
        )

    try:
        retrieved_chunks = _resolve_retrieved_chunks(collection, req.question)

        if not retrieved_chunks:
            def empty_gen():
                yield "I couldn't find anything relevant in the repo for that question."
            return StreamingResponse(empty_gen(), media_type="text/plain")

        sources = list({c["file_path"] for c in retrieved_chunks})
        sources_header = ",".join(sources)

        def token_gen():
            for token in stream_answer_question(req.question, retrieved_chunks):
                yield token

        return StreamingResponse(
            token_gen(),
            media_type="text/plain",
            headers={"X-Sources": sources_header},
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Query failed: {e}")


# Run locally with: uvicorn main:app --reload --port 8000