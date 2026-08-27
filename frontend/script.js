// Change this to your deployed backend URL once you deploy (e.g. Render)
const API_BASE_URL = "https://github-rag-chat-1.onrender.com";

const repoUrlInput = document.getElementById("repoUrl");
const indexBtn = document.getElementById("indexBtn");
const indexStatus = document.getElementById("indexStatus");
const chatSection = document.getElementById("chatSection");
const chatWindow = document.getElementById("chatWindow");
const questionInput = document.getElementById("questionInput");
const askBtn = document.getElementById("askBtn");

let currentRepoUrl = "";

const INDEXING_MESSAGES = [
  "Cloning repository...",
  "Scanning files...",
  "Analyzing code structure...",
  "Chunking content...",
  "Generating embeddings...",
  "Almost there...",
];

function startCyclingStatus(el, messages, intervalMs = 2200) {
  let i = 0;
  el.innerHTML = `<span class="spinner"></span><span>${messages[0]}</span>`;
  const timer = setInterval(() => {
    i = (i + 1) % messages.length;
    const textSpan = el.querySelector("span:last-child");
    if (textSpan) textSpan.textContent = messages[i];
  }, intervalMs);
  return timer;
}

function stopCyclingStatus(timer) {
  clearInterval(timer);
}

function renderMarkdown(text) {
  let html = text
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");

  html = html.replace(/```([\s\S]*?)```/g, (_, code) => `<pre><code>${code.trim()}</code></pre>`);
  html = html.replace(/`([^`]+)`/g, "<code>$1</code>");
  html = html.replace(/^### (.*$)/gim, "<h3>$1</h3>");
  html = html.replace(/^## (.*$)/gim, "<h2>$1</h2>");
  html = html.replace(/^# (.*$)/gim, "<h1>$1</h1>");
  html = html.replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>");
  html = html.replace(/^\s*[-*]\s+(.*)$/gim, "<li>$1</li>");
  html = html.replace(/(<li>.*<\/li>)/gis, "<ul>$1</ul>");
  html = html.replace(/\n{2,}/g, "</p><p>");
  html = html.replace(/\n/g, "<br>");
  return `<p>${html}</p>`;
}

// ---------- Indexing ----------
indexBtn.addEventListener("click", async () => {
  const url = repoUrlInput.value.trim();
  if (!url) return;

  currentRepoUrl = url;
  indexBtn.disabled = true;
  indexStatus.classList.remove("error");
  const timer = startCyclingStatus(indexStatus, INDEXING_MESSAGES);

  try {
    const res = await fetch(`${API_BASE_URL}/index-repo`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ github_url: url }),
    });

    const data = await res.json();
    stopCyclingStatus(timer);

    if (!res.ok) throw new Error(data.detail || "Indexing failed");

    if (data.status === "already_indexed") {
      indexStatus.innerHTML = `<span>This repo was already indexed. You can start asking questions.</span>`;
    } else {
      indexStatus.innerHTML = `<span>Indexed ${data.files_indexed} files into ${data.chunks_created} chunks. Ready!</span>`;
    }

    chatSection.classList.remove("hidden");
    questionInput.focus();
  } catch (err) {
    stopCyclingStatus(timer);
    indexStatus.classList.add("error");
    indexStatus.innerHTML = `<span>Error: ${err.message}</span>`;
  } finally {
    indexBtn.disabled = false;
  }
});

// ---------- Asking (streaming) ----------
askBtn.addEventListener("click", askQuestion);
questionInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter") askQuestion();
});

async function askQuestion() {
  const question = questionInput.value.trim();
  if (!question || !currentRepoUrl) return;

  addUserMessage(question);
  questionInput.value = "";
  askBtn.disabled = true;

  const { wrapper, body } = addBotMessageShell();
  body.innerHTML = `<span class="stream-cursor"></span>`;

  try {
    const res = await fetch(`${API_BASE_URL}/ask-stream`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ github_url: currentRepoUrl, question }),
    });

    if (!res.ok) {
      const errData = await res.json().catch(() => ({}));
      throw new Error(errData.detail || "Failed to get answer");
    }

    const sourcesHeader = res.headers.get("X-Sources") || "";
    const sources = sourcesHeader ? sourcesHeader.split(",").filter(Boolean) : [];

    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let fullText = "";

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      fullText += decoder.decode(value, { stream: true });
      body.innerHTML = renderMarkdown(fullText) + `<span class="stream-cursor"></span>`;
      chatWindow.scrollTop = chatWindow.scrollHeight;
    }

    // Final render without the blinking cursor, plus sources
    body.innerHTML = renderMarkdown(fullText);
    if (sources.length > 0) {
      const sourcesEl = document.createElement("span");
      sourcesEl.className = "sources";
      sourcesEl.textContent = "Sources: " + sources.join(", ");
      wrapper.appendChild(sourcesEl);
    }
    chatWindow.scrollTop = chatWindow.scrollHeight;
  } catch (err) {
    body.innerHTML = renderMarkdown(`Error: ${err.message}`);
  } finally {
    askBtn.disabled = false;
  }
}

function addUserMessage(text) {
  const row = document.createElement("div");
  row.className = "msg-row user";

  const bubble = document.createElement("div");
  bubble.className = "msg user";

  const label = document.createElement("span");
  label.className = "msg-label";
  label.textContent = "You";
  bubble.appendChild(label);

  const body = document.createElement("div");
  body.className = "msg-body";
  body.innerHTML = renderMarkdown(text);
  bubble.appendChild(body);

  row.appendChild(bubble);
  chatWindow.appendChild(row);
  chatWindow.scrollTop = chatWindow.scrollHeight;
}

function addBotMessageShell() {
  const row = document.createElement("div");
  row.className = "msg-row bot";

  const wrapper = document.createElement("div");
  wrapper.className = "msg bot";

  const label = document.createElement("span");
  label.className = "msg-label";
  label.textContent = "RepoMind";
  wrapper.appendChild(label);

  const body = document.createElement("div");
  body.className = "msg-body";
  wrapper.appendChild(body);

  row.appendChild(wrapper);
  chatWindow.appendChild(row);
  chatWindow.scrollTop = chatWindow.scrollHeight;

  return { wrapper, body };
}