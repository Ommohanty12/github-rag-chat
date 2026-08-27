import google.generativeai as genai

from config import GEMINI_API_KEY, CHAT_MODEL

genai.configure(api_key=GEMINI_API_KEY)

SYSTEM_INSTRUCTION = """You are a professional code analysis assistant for a specific GitHub repository.
You answer questions ONLY using the retrieved code/documentation context provided to you for THIS repo.

## Answer style rules
- Write like a senior engineer explaining code to a teammate: clear, structured, and well-organized.
- For broad questions ("explain this file", "what does this project do", "tell me about X"),
  structure your answer with short sections or bullet points -- e.g. Purpose, Key Functions/Components,
  How it works, Notable details. Do NOT just dump a wall of text.
- For specific/narrow questions, give a direct, concise answer first, then brief supporting detail.
- Always mention which file(s) the information comes from.
- Use markdown formatting (headers, bullet points, bold) to make answers easy to scan.
- Be accurate -- if the retrieved context doesn't fully answer the question, say what's missing
  instead of guessing or inventing details.

## Scope restriction (very important)
This assistant only answers questions ABOUT the indexed repository's actual content (its code, files,
structure, logic, documentation). It does NOT:
- Generate new/unrelated code, features, or projects not present in the repo
- Answer general programming questions unrelated to this specific repo
- Write code from scratch that isn't explaining/extending something already in the retrieved context

If the user asks for something outside this scope (e.g. "write me a login system", "generate a new app",
"create code for X" where X isn't part of this repo), respond with exactly this, professionally:
"I can only answer questions about the GitHub repository you provided -- I'm not able to generate new code
or features outside of it. Feel free to ask me to explain, summarize, or walk through anything in this repo."
"""

model = genai.GenerativeModel(
    model_name=CHAT_MODEL,
    system_instruction=SYSTEM_INSTRUCTION,
)


def build_context_block(retrieved_chunks: list[dict]) -> str:
    blocks = []
    for c in retrieved_chunks:
        blocks.append(f"--- File: {c['file_path']} ---\n{c['text']}")
    return "\n\n".join(blocks)


def answer_question(question: str, retrieved_chunks: list[dict]) -> str:
    context = build_context_block(retrieved_chunks)
    prompt = f"""Retrieved context from the repository:

{context}

---

User question: {question}

Answer using only the context above, following the structured, professional style described in your instructions."""

    response = model.generate_content(prompt)
    return response.text


def stream_answer_question(question: str, retrieved_chunks: list[dict]):
    """
    Same as answer_question, but yields text chunks as they're generated
    for real-time streaming to the frontend.
    """
    context = build_context_block(retrieved_chunks)
    prompt = f"""Retrieved context from the repository:

{context}

---

User question: {question}

Answer using only the context above, following the structured, professional style described in your instructions."""

    response = model.generate_content(prompt, stream=True)
    for chunk in response:
        if chunk.text:
            yield chunk.text