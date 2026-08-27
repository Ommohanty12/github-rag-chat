# Chat With Any GitHub Repo (RAG)

Paste a public GitHub repo URL, it gets cloned, chunked, and embedded into a vector
database. Then you can ask natural-language questions about the codebase and get
answers grounded in the actual code, with file citations.

## Folder structure

```
github-rag-chat/
├── backend/
│   ├── main.py                 # FastAPI app (API endpoints)
│   ├── config.py                # settings & limits
│   ├── requirements.txt
│   ├── .env.example              # rename to .env and fill in your keys
│   └── services/
│       ├── repo_loader.py        # clones repo + filters files
│       ├── chunker.py            # language-aware code chunking
│       ├── embeddings.py         # Gemini embeddings wrapper
│       ├── vector_store.py       # Qdrant wrapper
│       └── llm.py                # Gemini chat wrapper
└── frontend/
    ├── index.html
    ├── style.css
    └── script.js
```

## What YOU need to get/install yourself

### 1. API Keys (free)

| Key | Where to get it | Cost |
|---|---|---|
| `GEMINI_API_KEY` | https://aistudio.google.com/apikey — sign in with any Google account, click "Create API Key" | Free tier, rate-limited |
| `QDRANT_URL` + `QDRANT_API_KEY` | Option A: run Qdrant locally with Docker (no key needed). Option B: free cluster at https://cloud.qdrant.io | Free |

Put these into `backend/.env` (copy `.env.example` and rename it — never commit the real `.env` to GitHub).

### 2. Local software to install

- **Python 3.10+** — https://www.python.org/downloads/
- **Git** — https://git-scm.com/downloads (needed so the backend can clone repos)
- **Docker Desktop** (only if you want Qdrant running locally instead of Qdrant Cloud) — https://www.docker.com/products/docker-desktop/

## Setup steps

### Step 1 — Backend

```bash
cd backend
python -m venv venv
source venv/bin/activate      # on Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env          # then edit .env and paste your real keys
```

If using local Qdrant instead of Qdrant Cloud, start it with Docker first:

```bash
docker run -p 6333:6333 qdrant/qdrant
```

Then run the backend:

```bash
uvicorn main:app --reload --port 8000
```

Visit `http://localhost:8000` — you should see `{"status": "ok"}`.

### Step 2 — Frontend

The frontend is plain HTML/CSS/JS, no build step needed. Just open
`frontend/index.html` directly in your browser, OR serve it locally:

```bash
cd frontend
python -m http.server 5500
```

Then visit `http://localhost:5500`.

**Important:** in `frontend/script.js`, the `API_BASE_URL` constant points to
`http://localhost:8000` by default. Update this to your deployed backend URL
once you host it online.

### Step 3 — Try it

1. Paste a small public repo URL (start small, e.g. a repo with <200 files) into the input box.
2. Click "Index Repo" — wait for it to finish cloning + embedding.
3. Ask a question like "What does the main.py file do?" or "How is authentication handled?"

## Deploying for free

| Part | Where | Notes |
|---|---|---|
| Backend (FastAPI) | Render free web service | Uses `requirements.txt` automatically; set env vars (`GEMINI_API_KEY`, `QDRANT_URL`, `QDRANT_API_KEY`) in Render's dashboard, not in a committed `.env` file |
| Vector DB | Qdrant Cloud free tier | Swap `QDRANT_URL`/`QDRANT_API_KEY` in your Render env vars to the cloud cluster's values |
| Frontend | Vercel or Netlify free tier | Just drag-and-drop the `frontend` folder, or connect your GitHub repo |

Remember to update `API_BASE_URL` in `script.js` to your live Render backend
URL before deploying the frontend, and update the CORS `allow_origins` in
`main.py` from `"*"` to your actual frontend URL once it's live.

## Known limitations (v1)

- Public repos only (no GitHub OAuth for private repos yet).
- Repos capped at 500 indexable files by default (`MAX_FILES_PER_REPO` in `config.py`) to avoid blowing through free-tier rate limits — raise this later if needed.
- No caching by commit hash yet — re-indexing the same repo re-embeds everything. Fine for a demo, worth adding before real use.
- Render's free tier sleeps after 15 minutes idle — first request after inactivity will be slow bro.
