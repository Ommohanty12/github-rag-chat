import time
import google.generativeai as genai

from config import GEMINI_API_KEY, EMBEDDING_MODEL

genai.configure(api_key=GEMINI_API_KEY)

BATCH_SIZE = 90              # bigger batches = fewer API requests = less likely to hit rate limit
SLEEP_BETWEEN_BATCHES = 1.0  # seconds -- keeps us safely under 100 requests/minute
RETRY_DELAY_SECONDS = 25     # Google's free tier typically asks you to wait ~20s on a 429
MAX_RETRIES = 5


def embed_texts(texts: list[str], task_type: str = "retrieval_document") -> list[list[float]]:
    """
    Embeds a list of strings using Gemini's embedding model.
    task_type: "retrieval_document" when storing chunks,
               "retrieval_query" when embedding a user question.
    """
    all_embeddings = []

    for i in range(0, len(texts), BATCH_SIZE):
        batch = texts[i:i + BATCH_SIZE]

        for attempt in range(MAX_RETRIES):
            try:
                result = genai.embed_content(
                    model=EMBEDDING_MODEL,
                    content=batch,
                    task_type=task_type,
                    output_dimensionality=768,
                )
                all_embeddings.extend(result["embedding"])
                break
            except Exception as e:
                is_rate_limit = "429" in str(e) or "quota" in str(e).lower()
                if attempt == MAX_RETRIES - 1:
                    raise RuntimeError(f"Embedding failed after retries: {e}")
                wait_time = RETRY_DELAY_SECONDS if is_rate_limit else 5
                print(f"Embedding batch failed (attempt {attempt + 1}/{MAX_RETRIES}), "
                      f"waiting {wait_time}s before retry... ({e})")
                time.sleep(wait_time)

        # Small pause between successful batches too, so we don't creep up to the limit
        # on repos with many chunks.
        if i + BATCH_SIZE < len(texts):
            time.sleep(SLEEP_BETWEEN_BATCHES)

    return all_embeddings


def embed_query(text: str) -> list[float]:
    for attempt in range(MAX_RETRIES):
        try:
            result = genai.embed_content(
                model=EMBEDDING_MODEL,
                content=text,
                task_type="retrieval_query",
                output_dimensionality=768,
            )
            return result["embedding"]
        except Exception as e:
            is_rate_limit = "429" in str(e) or "quota" in str(e).lower()
            if attempt == MAX_RETRIES - 1:
                raise
            wait_time = RETRY_DELAY_SECONDS if is_rate_limit else 5
            time.sleep(wait_time)