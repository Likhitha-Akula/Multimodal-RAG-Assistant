"""
app.py  —  RAG Assistant (Basic: Text + PDF + DOCX)
Run with:  python app.py
"""

import os
import uuid
import json
from pathlib import Path

from flask import Flask, request, jsonify, render_template, session
from flask_cors import CORS
from werkzeug.utils import secure_filename
from dotenv import load_dotenv

load_dotenv()

from utils.document_processor import load_document, chunk_text, get_file_metadata
from utils.vector_store import VectorStore
from utils.llm_handler import generate_answer, summarize_document
from utils.hybrid_search import hybrid_search

# ── Flask app setup ────────────────────────────────────────────────────────────
app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "rag-secret-key-change-me")
CORS(app)

UPLOAD_FOLDER = "./uploads"
ALLOWED_EXTENSIONS = {"txt", "pdf", "docx", "png", "jpg", "jpeg", "webp"}
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_SIZE_MB", 50))
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_MB * 1024 * 1024

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# ── Vector store (singleton) ──────────────────────────────────────────────────
vector_store = VectorStore(
    persist_dir="./vectorstore",
    model_name=os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
)

# ── In-memory document registry (doc_id → metadata) ──────────────────────────
# In a real app you'd persist this to a database
document_registry: dict[str, dict] = {}


def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


# ── Routes ─────────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/upload", methods=["POST"])
def upload_document():
    """
    Upload and process a document (txt / pdf / docx).
    Steps: save → extract text → chunk → embed → store in ChromaDB
    """
    if "file" not in request.files:
        return jsonify({"error": "No file provided"}), 400

    file = request.files["file"]
    if not file.filename:
        return jsonify({"error": "Empty filename"}), 400

    if not allowed_file(file.filename):
        return jsonify({
            "error": f"Unsupported file type. Allowed: {', '.join(ALLOWED_EXTENSIONS)}"
        }), 400

    # Save file
    filename = secure_filename(file.filename)
    doc_id = str(uuid.uuid4())[:8]   # short unique ID
    save_path = os.path.join(UPLOAD_FOLDER, f"{doc_id}_{filename}")
    file.save(save_path)

    try:
        # 1. Extract text
        raw_text = load_document(save_path)
        if not raw_text.strip():
            os.remove(save_path)
            return jsonify({"error": "Could not extract text from this file."}), 400

        word_count = len(raw_text.split())

        # 2. Chunk text
        chunk_size = int(os.getenv("CHUNK_SIZE", 500))
        chunk_overlap = int(os.getenv("CHUNK_OVERLAP", 50))
        chunks = chunk_text(raw_text, chunk_size=chunk_size, chunk_overlap=chunk_overlap)

        # 3. Embed & store in vector DB
        num_chunks = vector_store.add_document(chunks, doc_id=doc_id, filename=filename)

        # 4. Generate short summary
        try:
            summary = summarize_document(raw_text, filename)
        except Exception:
            summary = f"Document with {word_count} words and {num_chunks} chunks."

        # 5. Register document
        doc_meta = {
            "doc_id": doc_id,
            "filename": filename,
            "path": save_path,
            "word_count": word_count,
            "num_chunks": num_chunks,
            "summary": summary
        }
        document_registry[doc_id] = doc_meta

        return jsonify({
            "success": True,
            "doc_id": doc_id,
            "filename": filename,
            "word_count": word_count,
            "num_chunks": num_chunks,
            "summary": summary
        })

    except Exception as e:
        if os.path.exists(save_path):
            os.remove(save_path)
        return jsonify({"error": str(e)}), 500


@app.route("/api/documents", methods=["GET"])
def list_documents():
    """Return all uploaded documents."""
    docs = list(document_registry.values())
    # Also include any docs stored in vector DB but not in registry (e.g. after restart)
    if not docs:
        docs = vector_store.list_documents()
    return jsonify({"documents": docs, "total": len(docs)})


@app.route("/api/documents/<doc_id>", methods=["DELETE"])
def delete_document(doc_id):
    """Delete a document from the vector store and registry."""
    # Remove from vector store
    success = vector_store.delete_document(doc_id)

    # Remove from registry
    if doc_id in document_registry:
        meta = document_registry.pop(doc_id)
        # Also remove uploaded file
        if os.path.exists(meta.get("path", "")):
            os.remove(meta["path"])

    if success:
        return jsonify({"success": True, "message": f"Document {doc_id} deleted."})
    else:
        return jsonify({"error": "Document not found"}), 404


@app.route("/api/chat", methods=["POST"])
def chat():
    """
    Main chat endpoint.
    1. Embed user question
    2. Retrieve top-k relevant chunks
    3. Send to LLM with context
    4. Return answer + sources
    """
    data = request.get_json()
    if not data or "question" not in data:
        return jsonify({"error": "No question provided"}), 400

    question = data["question"].strip()
    if not question:
        return jsonify({"error": "Question is empty"}), 400

    # Optional: restrict to specific documents
    doc_ids = data.get("doc_ids", None)   # list of doc_ids or None (search all)

    # Chat history for multi-turn (list of {role, content} dicts)
    chat_history = data.get("chat_history", [])

    # Check if any documents are uploaded
    if vector_store.total_chunks() == 0:
        return jsonify({
            "answer": "Please upload at least one document before asking questions.",
            "sources": [],
            "model": "",
            "tokens": {}
        })

    # 1. Retrieve relevant chunks using Hybrid Search
    top_k = int(os.getenv("TOP_K_RESULTS", 4))

    # Semantic search
    semantic_results = vector_store.search(question, top_k=top_k * 2, doc_ids=doc_ids)

    # Get all chunks for BM25
    all_chunks = vector_store.get_all_chunks(doc_ids=doc_ids)

    # Combine semantic + BM25
    context_chunks = hybrid_search(
        query=question,
        semantic_results=semantic_results,
        all_chunks=all_chunks,
        top_k=top_k,
        semantic_weight=0.6,
        bm25_weight=0.4
    )

    # 2. Generate answer
    result = generate_answer(
        question=question,
        context_chunks=context_chunks,
        chat_history=chat_history,
        model=os.getenv("LLM_MODEL", "llama3-8b-8192")
    )

    # 3. Format sources for response
    sources = [
        {
            "filename": c["filename"],
            "chunk_index": c["chunk_index"],
            "score": c["score"],
            "preview": c["text"][:200] + "..." if len(c["text"]) > 200 else c["text"]
        }
        for c in context_chunks
    ]

    return jsonify({
        "answer": result["answer"],
        "sources": sources,
        "model": result["model"],
        "tokens": {
            "input": result["input_tokens"],
            "output": result["output_tokens"]
        }
    })


@app.route("/api/status", methods=["GET"])
def status():
    """Health check + system info."""
    return jsonify({
        "status": "running",
        "total_documents": len(document_registry),
        "total_chunks": vector_store.total_chunks(),
        "llm_model": os.getenv("LLM_MODEL", "llama3-8b-8192"),
        "embedding_model": os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2"),
        "groq_key_set": bool(os.getenv("GROQ_API_KEY", ""))
    })

@app.route("/api/clear", methods=["DELETE"])
def clear_all():
    """Delete all documents and reset vector store."""
    try:
        # Delete all files in uploads folder
        for f in os.listdir(UPLOAD_FOLDER):
            file_path = os.path.join(UPLOAD_FOLDER, f)
            if os.path.isfile(file_path):
                os.remove(file_path)

        # Delete all chunks from vector store
        collection = vector_store.collection
        all_ids = collection.get()["ids"]
        if all_ids:
            collection.delete(ids=all_ids)

        # Clear registry
        document_registry.clear()

        return jsonify({"success": True, "message": "All documents cleared."})
    except Exception as e:
        return jsonify({"error": str(e)}), 500
if __name__ == "__main__":
    print("\n" + "=" * 50)
    print("  RAG Assistant starting...")
    print("  Open: http://localhost:5000")
    print("=" * 50 + "\n")
    app.run(debug=os.getenv("FLASK_DEBUG", "True") == "True", port=5000)
