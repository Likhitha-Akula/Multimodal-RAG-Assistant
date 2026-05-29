---
title: Multimodal RAG Assistant
emoji: 🤖
colorFrom: indigo
colorTo: purple
sdk: docker
app_port: 7860
pinned: false
---

# 🤖 Multimodal RAG Assistant

> An AI-powered document assistant that lets you upload PDFs, text files, Word documents, images, charts, and tables — then ask questions and get accurate, source-cited answers grounded in YOUR documents.

![Python](https://img.shields.io/badge/Python-3.14-blue?style=flat-square&logo=python)
![Flask](https://img.shields.io/badge/Flask-3.0.3-lightgrey?style=flat-square&logo=flask)
![ChromaDB](https://img.shields.io/badge/ChromaDB-0.5.5-orange?style=flat-square)
![Groq](https://img.shields.io/badge/Groq-LLaMA3.3_70B-green?style=flat-square)
![License](https://img.shields.io/badge/License-MIT-purple?style=flat-square)

---

## 📸 Screenshots

### 🏠 Home Screen — Dark Mode
![Home Screen](screenshots/home.png)

### 📄 PDF Upload & Auto Summary
![PDF Upload](screenshots/upload.png)

### 💬 AI Answer with Source Citations
![AI Answer](screenshots/answer.png)

### 📊 Chart & Graph Understanding
![Chart Understanding](screenshots/chart.png)

### 🗃️ Table Image Understanding
![Table Understanding](screenshots/table.png)

### ☀️ Light Mode
![Light Mode](screenshots/light.png)

---

## ✨ Features

### 📄 Phase 1 — Core RAG
- Upload **PDF, TXT, DOCX** files with drag-and-drop
- Smart chunking with sentence-boundary detection (800 chars, 100 overlap)
- Semantic search using **SentenceTransformers** `all-MiniLM-L6-v2` (runs fully locally, no API needed)
- Persistent vector storage with **ChromaDB** (cosine similarity)
- AI answers grounded in your documents with **source citations** (shows which chunk answered)
- **Multi-document** support — upload multiple files and query across all of them
- **Multi-turn chat** — remembers previous questions for context-aware follow-up
- Document management — upload, delete individual docs, or clear all at once

### 🖼️ Phase 2 — Multimodal Support
- Upload **PNG, JPG, JPEG, WEBP** image files directly
- **Chart & graph** understanding — reads bar charts, pie charts, line graphs (titles, axes, values, trends)
- **Table image** extraction — reads rows, columns, and cell values from table screenshots
- **Screenshot** text extraction — reads any text visible in a screenshot
- **PDF table** extraction — pdfplumber automatically extracts structured tables from PDFs
- All image understanding powered by **Groq Vision API (LLaMA 4 Scout)**

### 🔍 Phase 3 — Advanced Search & UI
- **Hybrid search** — combines BM25 keyword search (40%) with semantic vector search (60%) for better accuracy
- **Typing animation** — AI answers appear letter by letter just like ChatGPT
- **Dark / Light theme** toggle with preference saved in localStorage
- **Copy button** on every AI answer for easy sharing
- **Skeleton loading** animation in sidebar while document is processing
- **Mobile responsive** design — works on phones and tablets
- **Clear All** button to reset the entire knowledge base instantly
- **Token counter** — shows input/output tokens and model used for every answer

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────┐
│                     USER INTERFACE                       │
│     HTML5 + CSS3 + Vanilla JS  (Dark / Light Theme)     │
└───────────────────────┬─────────────────────────────────┘
                        │ HTTP REST API
┌───────────────────────▼─────────────────────────────────┐
│                   FLASK BACKEND (app.py)                 │
│   /api/upload  /api/chat  /api/documents  /api/clear     │
└──────┬──────────────────────────────────────┬───────────┘
       │                                      │
┌──────▼──────────┐                ┌──────────▼──────────┐
│  INGESTION      │                │  QUERY PIPELINE     │
│  PIPELINE       │                │                     │
│                 │                │ 1. Embed question   │
│ PDF→pdfplumber  │                │ 2. Semantic search  │
│ DOCX→python-docx│                │ 3. BM25 keyword     │
│ TXT→built-in    │                │ 4. Hybrid combine   │
│ IMG→Groq Vision │                │ 5. LLM generate     │
│                 │                │ 6. Return + cite    │
└──────┬──────────┘                └──────────┬──────────┘
       │  Embed & Store                        │  Search
┌──────▼──────────────────────────────────────▼──────────┐
│                    CHROMADB                              │
│      Persistent Vector Store  (cosine similarity)       │
└─────────────────────────────────────────────────────────┘
```

---

## 🚀 Quick Start

### Prerequisites
- Python 3.10 or higher (tested on Python 3.14)
- Free Groq API key from [console.groq.com](https://console.groq.com) (no credit card needed)

### Step 1 — Download the project

```bash
cd rag_assistant
```

### Step 2 — Install dependencies

```bash
pip install flask flask-cors python-dotenv
pip install pypdf2 pdfplumber python-docx
pip install numpy --pre
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install sentence-transformers --no-deps
pip install transformers scikit-learn
pip install chromadb
pip install groq werkzeug tiktoken
pip install rank-bm25 Pillow matplotlib
```

> ⏳ First run downloads the embedding model (~90 MB). One time only, cached after that.

### Step 3 — Get a free Groq API key

1. Go to **https://console.groq.com**
2. Sign up for free (no credit card required)
3. Click **API Keys** → **Create API Key**
4. Copy the key (starts with `gsk_...`)

### Step 4 — Create your .env file

```bash
copy .env.example .env
```

Open `.env` and add your key:

```
GROQ_API_KEY=gsk_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
LLM_MODEL=llama-3.3-70b-versatile
```

### Step 5 — Run the app

```bash
python app.py
```

### Step 6 — Open in browser

```
http://localhost:5000
```

---

## 📁 Project Structure

```
rag_assistant/
│
├── app.py                      ← Flask server (all API routes)
│
├── utils/
│   ├── document_processor.py   ← Parse PDF/TXT/DOCX/Images + smart chunking
│   ├── vector_store.py         ← ChromaDB + SentenceTransformers embeddings
│   ├── llm_handler.py          ← Groq LLM API for text generation
│   └── hybrid_search.py        ← BM25 + Semantic hybrid search logic
│
├── templates/
│   └── index.html              ← Main UI (chat interface)
│
├── static/
│   ├── css/style.css           ← Dark/Light theme, animations, responsive
│   └── js/app.js               ← Upload, chat, typing animation, theme toggle
│
├── screenshots/                ← Project screenshots (for README)
│   ├── home.png
│   ├── upload.png
│   ├── answer.png
│   ├── chart.png
│   ├── table.png
│   └── light.png
│
├── uploads/                    ← Uploaded files stored here (auto-created)
├── vectorstore/                ← ChromaDB vector data (auto-created)
│
├── .env                        ← Your API key (never commit this!)
├── .env.example                ← Template for .env
├── requirements.txt            ← All Python dependencies
└── README.md                   ← This file
```

---

## 🔌 API Reference

### Upload a Document
```http
POST /api/upload
Content-Type: multipart/form-data

file: <file>
```

**Response:**
```json
{
  "success": true,
  "doc_id": "abc12345",
  "filename": "report.pdf",
  "word_count": 1200,
  "num_chunks": 8,
  "summary": "This document covers..."
}
```

### Ask a Question
```http
POST /api/chat
Content-Type: application/json

{
  "question": "What are the main findings?",
  "chat_history": [],
  "doc_ids": null
}
```

**Response:**
```json
{
  "answer": "Based on Source 1 (report.pdf, chunk 2)...",
  "sources": [
    {
      "filename": "report.pdf",
      "chunk_index": 2,
      "score": 0.87,
      "preview": "..."
    }
  ],
  "model": "llama-3.3-70b-versatile",
  "tokens": { "input": 450, "output": 120 }
}
```

### List All Documents
```http
GET /api/documents
```

### Delete a Document
```http
DELETE /api/documents/<doc_id>
```

### Clear All Documents
```http
DELETE /api/clear
```

### System Status
```http
GET /api/status
```

---

## ⚙️ Configuration

All settings are in your `.env` file:

| Variable | Default | Description |
|----------|---------|-------------|
| `GROQ_API_KEY` | — | **Required.** Free key from console.groq.com |
| `LLM_MODEL` | `llama-3.3-70b-versatile` | Groq model for text generation |
| `EMBEDDING_MODEL` | `all-MiniLM-L6-v2` | Local embedding model (no API needed) |
| `CHUNK_SIZE` | `800` | Max characters per chunk |
| `CHUNK_OVERLAP` | `100` | Overlap characters between chunks |
| `TOP_K_RESULTS` | `4` | Number of chunks retrieved per query |
| `MAX_UPLOAD_SIZE_MB` | `50` | Maximum upload file size |
| `FLASK_DEBUG` | `True` | Enable/disable debug mode |

---

## 🧠 How It Works

### Document Ingestion (when you upload a file)
```
Upload file (PDF / TXT / DOCX / PNG / JPG)
    ↓
Extract text
    → PDF: pdfplumber extracts text + tables page by page
    → DOCX: python-docx extracts all paragraphs
    → TXT: read directly
    → Image: Groq Vision API (LLaMA 4 Scout) describes content
    ↓
Split into chunks (800 chars, 100 char overlap, breaks at sentences)
    ↓
Embed each chunk → 384-dimensional vector (all-MiniLM-L6-v2)
    ↓
Store vectors + metadata in ChromaDB (persistent on disk)
```

### Query Processing (when you ask a question)
```
User types a question
    ↓
Embed the question → vector
    ↓
Semantic search → ChromaDB finds top-8 similar chunks
    ↓
BM25 keyword search → scores all chunks for exact word matches
    ↓
Hybrid combine → final_score = 60% semantic + 40% BM25
    ↓
Top-4 chunks selected as context
    ↓
Groq LLaMA 3.3 70B generates answer using context + question
    ↓
Answer appears with typing animation + source citations
```

---

## 📊 Supported File Types

| Type | Extensions | How it's processed |
|------|-----------|-------------------|
| PDF | `.pdf` | pdfplumber — extracts text and tables per page |
| Word Document | `.docx` | python-docx — extracts all paragraphs |
| Plain Text | `.txt` | Built-in Python file reader |
| Images / Screenshots | `.png` `.jpg` `.jpeg` `.webp` | Groq Vision API (LLaMA 4 Scout) |

---

## 🛠️ Troubleshooting

**"Model decommissioned" error**
→ Update `LLM_MODEL` in `.env` to `llama-3.3-70b-versatile` and restart

**"Network error" in browser**
→ Make sure `python app.py` is still running in terminal. Check for errors in the terminal.

**Wrong or irrelevant answers**
→ Click **Clear All** in the sidebar, then re-upload your document fresh (avoids stale chunks)

**"No such file: requirements.txt" error**
→ You're in the wrong folder. Run `cd rag_assistant` first, then retry

**Slow first startup**
→ Embedding model downloads once (~90MB) on first run. Cached after that — subsequent starts are fast.

**Port 5000 already in use**
→ Change `port=5000` in `app.py` to `5001` or any free port

**Old data mixing into answers**
→ Always click **Clear All** before starting a new session with different documents

---

## 🔮 Future Roadmap

- [ ] Re-ranking with cross-encoder models for improved result ordering
- [ ] User authentication with personal document spaces per user
- [ ] Excel (`.xlsx`) and PowerPoint (`.pptx`) file support
- [ ] Audio transcription via Groq Whisper API
- [ ] Chat export as PDF with full source citations
- [ ] Docker containerization for easy deployment
- [ ] Database persistence for document registry (SQLite)

---

## 📚 Tech Stack

| Technology | Version | Purpose |
|-----------|---------|---------|
| Python | 3.14 | Backend language |
| Flask | 3.0.3 | Web framework & REST API |
| ChromaDB | 0.5.5 | Persistent vector database |
| SentenceTransformers | 3.3+ | Local text embeddings |
| Groq API | Latest | LLM + Vision AI (cloud) |
| LLaMA 3.3 70B | — | Text answer generation |
| LLaMA 4 Scout | — | Image & chart understanding |
| rank-bm25 | Latest | BM25 keyword search |
| pdfplumber | 0.11.4 | PDF text & table extraction |
| python-docx | 1.1.2 | Word document parsing |
| Pillow | 12.2.0 | Image processing |
| HTML5 + CSS3 + JS | — | Frontend UI |

---

## 👩‍💻 Author

**Likhitha Akula**
- 📧 akulalikhitha123@gmail.com
- 🔗 [LinkedIn](https://www.linkedin.com/in/likhitha-akula)
- 💻 [GitHub](https://github.com/Likhitha-Akula)

---

## 📄 License

This project is licensed under the MIT License.

---

*Built as a Final Year MCA Project — JNTUK University College of Engineering, Kakinada (2025–2027)*
