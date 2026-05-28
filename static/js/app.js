// app.js — RAG Assistant frontend

const messagesEl = document.getElementById("messages");
const questionInput = document.getElementById("questionInput");
const sendBtn = document.getElementById("sendBtn");
const docsList = document.getElementById("docsList");
const docCount = document.getElementById("docCount");
const uploadZone = document.getElementById("uploadZone");
const fileInput = document.getElementById("fileInput");
const uploadProgress = document.getElementById("uploadProgress");
const progressFill = document.getElementById("progressFill");
const uploadStatus = document.getElementById("uploadStatus");
const statusDot = document.getElementById("statusDot");
const statusText = document.getElementById("statusText");
const chatSubtitle = document.getElementById("chatSubtitle");

let chatHistory = [];           // {role, content}[]
let uploadedDocs = {};          // doc_id → {filename, chunks, ...}

// ── Auto-resize textarea ─────────────────────────────────────────
questionInput.addEventListener("input", () => {
  questionInput.style.height = "auto";
  questionInput.style.height = Math.min(questionInput.scrollHeight, 160) + "px";
});

function handleKeydown(e) {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    sendQuestion();
  }
}

// ── Drag & drop ──────────────────────────────────────────────────
uploadZone.addEventListener("dragover", (e) => {
  e.preventDefault();
  uploadZone.classList.add("dragover");
});

uploadZone.addEventListener("dragleave", () => {
  uploadZone.classList.remove("dragover");
});

uploadZone.addEventListener("drop", (e) => {
  e.preventDefault();
  uploadZone.classList.remove("dragover");
  const files = Array.from(e.dataTransfer.files);
  files.forEach(uploadFile);
});

uploadZone.addEventListener("click", () => {
  fileInput.click();
});

fileInput.addEventListener("change", () => {
  Array.from(fileInput.files).forEach(uploadFile);
  fileInput.value = "";
});

// ── Upload a file ─────────────────────────────────────────────────
async function uploadFile(file) {
  const allowedTypes = ["text/plain", "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"];
  const allowedExts = [".txt", ".pdf", ".docx", ".png", ".jpg", ".jpeg", ".webp"];
  const ext = "." + file.name.split(".").pop().toLowerCase();

  if (!allowedExts.includes(ext)) {
    showToast(`❌ Unsupported file type: ${ext}. Use TXT, PDF, or DOCX.`, "error");
    return;
  }

  // Show progress
  uploadProgress.classList.remove("hidden");
  progressFill.style.width = "30%";
  uploadStatus.textContent = `Uploading ${file.name}...`;

  // Show skeleton in docs list
  const skeletonId = `skeleton-${Date.now()}`;
  const skeletonEl = document.createElement("div");
  skeletonEl.className = "skeleton-item";
  skeletonEl.id = skeletonId;
  skeletonEl.innerHTML = `
    <div class="skeleton-line long"></div>
    <div class="skeleton-line short"></div>
  `;
  const emptyMsg = docsList.querySelector(".empty-msg");
  if (emptyMsg) emptyMsg.remove();
  docsList.appendChild(skeletonEl);

  const formData = new FormData();
  formData.append("file", file);

  try {
    progressFill.style.width = "60%";

    const res = await fetch("/api/upload", {
      method: "POST",
      body: formData
    });

    progressFill.style.width = "90%";
    const data = await res.json();

    if (!res.ok || data.error) {
      throw new Error(data.error || "Upload failed");
    }

    progressFill.style.width = "100%";
    uploadStatus.textContent = `✓ ${file.name} ready (${data.num_chunks} chunks)`;

    // Remove skeleton
    document.getElementById(skeletonId)?.remove();

    // Store in local registry
    uploadedDocs[data.doc_id] = data;

    // Update sidebar
    addDocToSidebar(data);
    updateDocCount();
    updateChatSubtitle();

    // Show summary in chat
    addSystemMessage(`📄 **${file.name}** uploaded and indexed!\n\n*Summary:* ${data.summary}`);

    setTimeout(() => {
      uploadProgress.classList.add("hidden");
      progressFill.style.width = "0";
    }, 2000);

  } catch (err) {
    uploadProgress.classList.add("hidden");
    progressFill.style.width = "0";
    showToast(`Upload failed: ${err.message}`, "error");
    console.error("Upload error:", err);
  }
}

// ── Add doc to sidebar ────────────────────────────────────────────
function addDocToSidebar(doc) {
  // Remove empty message
  const emptyMsg = docsList.querySelector(".empty-msg");
  if (emptyMsg) emptyMsg.remove();

  const ext = doc.filename.split(".").pop().toLowerCase();
  const iconLabel = ["png", "jpg", "jpeg", "webp"].includes(ext) ? "IMG" : ext.toUpperCase();

  const item = document.createElement("div");
  item.className = "doc-item";
  item.id = `doc-${doc.doc_id}`;
  item.innerHTML = `
    <div class="doc-icon ${["png","jpg","jpeg","webp"].includes(ext) ? "img" : ext}">${iconLabel}</div>
    <div class="doc-info">
      <div class="doc-name" title="${doc.filename}">${doc.filename}</div>
      <div class="doc-meta">${doc.num_chunks} chunks · ${(doc.word_count || 0).toLocaleString()} words</div>
    </div>
    <button class="doc-delete" onclick="deleteDoc('${doc.doc_id}')" title="Remove document">
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
        <polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14H6L5 6"/>
        <path d="M10 11v6"/><path d="M14 11v6"/><path d="M9 6V4h6v2"/>
      </svg>
    </button>
  `;

  docsList.appendChild(item);
}

function updateDocCount() {
  const count = Object.keys(uploadedDocs).length;
  docCount.textContent = count;
}

function updateChatSubtitle() {
  const count = Object.keys(uploadedDocs).length;
  if (count === 0) {
    chatSubtitle.textContent = "Upload a document to get started.";
  } else {
    const names = Object.values(uploadedDocs).map(d => d.filename).join(", ");
    chatSubtitle.textContent = `${count} document${count > 1 ? "s" : ""}: ${names.length > 60 ? names.slice(0, 60) + "…" : names}`;
  }
}

// ── Delete document ───────────────────────────────────────────────
async function deleteDoc(docId) {
  try {
    const res = await fetch(`/api/documents/${docId}`, { method: "DELETE" });
    const data = await res.json();

    if (data.success) {
      document.getElementById(`doc-${docId}`)?.remove();
      delete uploadedDocs[docId];
      updateDocCount();
      updateChatSubtitle();

      if (Object.keys(uploadedDocs).length === 0) {
        docsList.innerHTML = '<p class="empty-msg">No documents yet.</p>';
      }

      showToast("Document removed.", "info");
    }
  } catch (err) {
    showToast("Failed to delete document.", "error");
  }
}

// ── Send question ─────────────────────────────────────────────────
async function sendQuestion() {
  const question = questionInput.value.trim();
  if (!question) return;

  // Add user message
  addMessage("user", question);
  chatHistory.push({ role: "user", content: question });

  questionInput.value = "";
  questionInput.style.height = "auto";
  sendBtn.disabled = true;

  // Typing indicator
  const typingEl = addTypingIndicator();

  try {
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        question,
        chat_history: chatHistory.slice(-10),  // last 10 turns
        doc_ids: null   // null = search all docs
      })
    });

    const data = await res.json();
    typingEl.remove();

    if (!res.ok || data.error) {
      addMessage("assistant", `⚠️ Error: ${data.error}`, [], null);
    } else {
      addMessageWithTyping("assistant", data.answer, data.sources || [], data);
      chatHistory.push({ role: "assistant", content: data.answer });
    }

  } catch (err) {
    typingEl.remove();
    addMessage("assistant", "⚠️ Network error. Make sure the server is running.", [], null);
  } finally {
    sendBtn.disabled = false;
    questionInput.focus();
  }
}

// ── Render messages ───────────────────────────────────────────────
function addMessage(role, text, sources = [], meta = null) {
  // Remove welcome message on first real message
  const welcome = document.querySelector(".welcome-msg");
  if (welcome) welcome.remove();

  const msgDiv = document.createElement("div");
  msgDiv.className = `msg ${role}`;

  const label = role === "user" ? "You" : "Assistant";
  let html = `<div class="msg-label">${label}</div>`;
  html += `<div class="msg-bubble" id="bubble-${Date.now()}">${escapeHtml(text)}</div>`;

  // Add copy button only for assistant messages
  if (role === "assistant") {
    const bubbleId = `bubble-${Date.now()}`;
    html += `
      <button class="copy-btn" onclick="copyAnswer(this)" title="Copy answer">
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>
        </svg>
        Copy
      </button>`;
  }
  // Sources
  if (sources && sources.length > 0) {
    html += `
      <div class="sources">
        <button class="sources-toggle" onclick="toggleSources(this)">
          📎 ${sources.length} source${sources.length > 1 ? "s" : ""} used — click to view
        </button>
        <div class="sources-list">
          ${sources.map(s => `
            <div class="source-item">
              <div class="source-header">
                <span class="source-file">📄 ${escapeHtml(s.filename)} (chunk ${s.chunk_index})</span>
                <span class="source-score">relevance: ${(s.score * 100).toFixed(0)}%</span>
              </div>
              <div class="source-preview">${escapeHtml(s.preview)}</div>
            </div>
          `).join("")}
        </div>
      </div>`;
  }

  // Token info
  if (meta && meta.tokens && meta.tokens.input) {
    html += `<div class="token-info">🔡 ${meta.tokens.input} in · ${meta.tokens.output} out · ${meta.model}</div>`;
  }

  msgDiv.innerHTML = html;
  messagesEl.appendChild(msgDiv);
  scrollToBottom();
}

function addSystemMessage(text) {
  const welcome = document.querySelector(".welcome-msg");
  if (welcome) welcome.remove();

  const msgDiv = document.createElement("div");
  msgDiv.className = "msg assistant";
  msgDiv.innerHTML = `
    <div class="msg-label">System</div>
    <div class="msg-bubble" style="border-color:rgba(99,102,241,0.3); font-size:13px;">${escapeHtml(text)}</div>
  `;
  messagesEl.appendChild(msgDiv);
  scrollToBottom();
}

function addTypingIndicator() {
  const el = document.createElement("div");
  el.className = "msg assistant";
  el.innerHTML = `
    <div class="msg-label">Assistant</div>
    <div class="typing-indicator">
      <div class="typing-dot"></div>
      <div class="typing-dot"></div>
      <div class="typing-dot"></div>
    </div>`;
  messagesEl.appendChild(el);
  scrollToBottom();
  return el;
}

function toggleSources(btn) {
  const list = btn.nextElementSibling;
  list.classList.toggle("open");
  btn.textContent = list.classList.contains("open")
    ? btn.textContent.replace("click to view", "click to hide")
    : btn.textContent.replace("click to hide", "click to view");
}

function scrollToBottom() {
  messagesEl.scrollTop = messagesEl.scrollHeight;
}

// ── Toast notification ────────────────────────────────────────────
function showToast(message, type = "info") {
  const toast = document.createElement("div");
  const colors = { info: "#6366f1", error: "#ef4444", success: "#22c55e" };
  toast.style.cssText = `
    position:fixed; bottom:24px; right:24px; z-index:9999;
    background:${colors[type] || colors.info}; color:white;
    padding:10px 16px; border-radius:8px; font-size:13px;
    box-shadow:0 4px 16px rgba(0,0,0,0.3);
    animation: slideIn 0.2s ease;
    max-width: 320px;
  `;
  toast.textContent = message;

  const style = document.createElement("style");
  style.textContent = `@keyframes slideIn { from { transform:translateY(12px); opacity:0; } to { transform:translateY(0); opacity:1; } }`;
  document.head.appendChild(style);

  document.body.appendChild(toast);
  setTimeout(() => toast.remove(), 3500);
}

// ── Escape HTML ───────────────────────────────────────────────────
function escapeHtml(text) {
  return String(text)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/\n/g, "<br>");
}

// ── System status check ───────────────────────────────────────────
async function checkStatus() {
  try {
    const res = await fetch("/api/status");
    const data = await res.json();

    if (data.groq_key_set) {
      statusDot.className = "status-dot ok";
      statusText.textContent = `${data.llm_model} · ${data.total_chunks} chunks indexed`;
    } else {
      statusDot.className = "status-dot error";
      statusText.textContent = "⚠ Set GROQ_API_KEY in .env";
    }

    // Pre-populate docs if server restarted
    if (data.total_documents > 0 && Object.keys(uploadedDocs).length === 0) {
      loadExistingDocs();
    }

  } catch {
    statusDot.className = "status-dot error";
    statusText.textContent = "Server not reachable";
  }
}

async function loadExistingDocs() {
  try {
    const res = await fetch("/api/documents");
    const data = await res.json();
    if (data.documents) {
      data.documents.forEach(doc => {
        if (!uploadedDocs[doc.doc_id]) {
          uploadedDocs[doc.doc_id] = doc;
          addDocToSidebar(doc);
        }
      });
      updateDocCount();
      updateChatSubtitle();
    }
  } catch {}
}

// ── Init ──────────────────────────────────────────────────────────
checkStatus();
setInterval(checkStatus, 30000);  // refresh status every 30s
questionInput.focus();

async function clearAllDocs() {
  if (!confirm("Delete all uploaded documents? This cannot be undone.")) return;

  try {
    const res = await fetch("/api/clear", { method: "DELETE" });
    const data = await res.json();

    if (data.success) {
      // Clear local state
      uploadedDocs = {};
      chatHistory = [];
      updateDocCount();
      updateChatSubtitle();

      // Clear docs list
      docsList.innerHTML = '<p class="empty-msg">No documents yet.</p>';

      // Clear chat messages
      messagesEl.innerHTML = `
        <div class="welcome-msg">
          <div class="welcome-icon">💡</div>
          <h3>How it works</h3>
          <ol>
            <li>Upload a <strong>PDF, TXT, or DOCX</strong> file</li>
            <li>Type your question in the box below</li>
            <li>Get an AI answer <strong>based on your document</strong></li>
          </ol>
        </div>`;

      showToast("All documents cleared.", "success");
    }
  } catch (err) {
    showToast("Failed to clear documents.", "error");
  }
}
// ── Theme toggle ──────────────────────────────────────────────────
function toggleTheme() {
  const isLight = document.body.classList.toggle("light");
  document.getElementById("themeToggle").textContent = isLight ? "🌞" : "🌙";
  localStorage.setItem("rag_theme", isLight ? "light" : "dark");
}

// Apply saved theme on load
(function() {
  const saved = localStorage.getItem("rag_theme");
  if (saved === "light") {
    document.body.classList.add("light");
    document.getElementById("themeToggle").textContent = "🌞";
  }
})();
// ── Copy answer ───────────────────────────────────────────────────
function copyAnswer(btn) {
  const bubble = btn.previousElementSibling;
  const text = bubble.innerText;
  navigator.clipboard.writeText(text).then(() => {
    btn.innerHTML = `✅ Copied!`;
    setTimeout(() => {
      btn.innerHTML = `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
        <rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>
      </svg> Copy`;
    }, 2000);
  });
}

// ── Typing animation ──────────────────────────────────────────────
function addMessageWithTyping(role, text, sources = [], meta = null) {
  // Remove welcome message
  const welcome = document.querySelector(".welcome-msg");
  if (welcome) welcome.remove();

  const msgDiv = document.createElement("div");
  msgDiv.className = `msg ${role}`;

  const bubbleId = `bubble-${Date.now()}`;
  let html = `<div class="msg-label">Assistant</div>`;
  html += `<div class="msg-bubble" id="${bubbleId}"></div>`;
  msgDiv.innerHTML = html;
  messagesEl.appendChild(msgDiv);
  scrollToBottom();

  // Type text letter by letter
  const bubble = document.getElementById(bubbleId);
  let i = 0;
  const speed = 8; // ms per character (lower = faster)

  function typeNext() {
    if (i < text.length) {
      bubble.innerHTML = escapeHtml(text.slice(0, i + 1));
      i++;
      scrollToBottom();
      setTimeout(typeNext, speed);
    } else {
      // Typing done — add copy button, sources, token info
      const copyBtn = document.createElement("button");
      copyBtn.className = "copy-btn";
      copyBtn.onclick = function() { copyAnswer(this); };
      copyBtn.innerHTML = `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
        <rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>
      </svg> Copy`;
      msgDiv.appendChild(copyBtn);

      // Sources
      if (sources && sources.length > 0) {
        const sourcesDiv = document.createElement("div");
        sourcesDiv.className = "sources";
        sourcesDiv.innerHTML = `
          <button class="sources-toggle" onclick="toggleSources(this)">
            📎 ${sources.length} source${sources.length > 1 ? "s" : ""} used — click to view
          </button>
          <div class="sources-list">
            ${sources.map(s => `
              <div class="source-item">
                <div class="source-header">
                  <span class="source-file">📄 ${escapeHtml(s.filename)} (chunk ${s.chunk_index})</span>
                  <span class="source-score">relevance: ${(s.score * 100).toFixed(0)}%</span>
                </div>
                <div class="source-preview">${escapeHtml(s.preview)}</div>
              </div>
            `).join("")}
          </div>`;
        msgDiv.appendChild(sourcesDiv);
      }

      // Token info
      if (meta && meta.tokens && meta.tokens.input) {
        const tokenDiv = document.createElement("div");
        tokenDiv.className = "token-info";
        tokenDiv.textContent = `🔡 ${meta.tokens.input} in · ${meta.tokens.output} out · ${meta.model}`;
        msgDiv.appendChild(tokenDiv);
      }

      scrollToBottom();
    }
  }

  typeNext();
}