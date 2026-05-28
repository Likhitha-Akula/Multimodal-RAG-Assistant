"""
utils/vector_store.py
Manages embeddings (SentenceTransformers) and ChromaDB vector store.
Handles: add documents, search, delete, list collections.
"""

import os
import uuid
import chromadb
from sentence_transformers import SentenceTransformer
from chromadb.config import Settings


# ── Singleton embedding model (loaded once) ──────────────────────────────────
_embedding_model = None

def get_embedding_model(model_name: str = "all-MiniLM-L6-v2") -> SentenceTransformer:
    global _embedding_model
    if _embedding_model is None:
        print(f"[VectorStore] Loading embedding model: {model_name}")
        _embedding_model = SentenceTransformer(model_name)
        print("[VectorStore] Embedding model loaded.")
    return _embedding_model


# ── ChromaDB client (persistent) ─────────────────────────────────────────────
_chroma_client = None

def get_chroma_client(persist_dir: str = "./vectorstore") -> chromadb.Client:
    global _chroma_client
    if _chroma_client is None:
        os.makedirs(persist_dir, exist_ok=True)
        _chroma_client = chromadb.PersistentClient(
            path=persist_dir,
            settings=Settings(anonymized_telemetry=False)
        )
    return _chroma_client


# ── Main VectorStore class ────────────────────────────────────────────────────
class VectorStore:
    """
    Wraps ChromaDB + SentenceTransformers.
    Each uploaded document gets its own collection (or you can use one global collection).
    We use one global collection 'rag_documents' here.
    """

    COLLECTION_NAME = "rag_documents"

    def __init__(self, persist_dir: str = "./vectorstore", model_name: str = "all-MiniLM-L6-v2"):
        self.embed_model = get_embedding_model(model_name)
        self.client = get_chroma_client(persist_dir)
        self.collection = self.client.get_or_create_collection(
            name=self.COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"}   # cosine similarity
        )

    def add_document(self, chunks: list[dict], doc_id: str, filename: str) -> int:
        """
        Embed and store chunks of a document.

        Args:
            chunks: List of {'text':..., 'chunk_index':..., 'char_start':...}
            doc_id: Unique identifier for this document
            filename: Original filename (stored as metadata)

        Returns:
            Number of chunks added
        """
        if not chunks:
            return 0

        texts = [c["text"] for c in chunks]

        print(f"[VectorStore] Embedding {len(texts)} chunks for '{filename}'...")
        embeddings = self.embed_model.encode(texts, show_progress_bar=False).tolist()

        ids = [f"{doc_id}_chunk_{c['chunk_index']}" for c in chunks]

        metadatas = [
            {
                "doc_id": doc_id,
                "filename": filename,
                "chunk_index": c["chunk_index"],
                "char_start": c["char_start"]
            }
            for c in chunks
        ]

        # ChromaDB upsert (safe to re-add)
        self.collection.upsert(
            ids=ids,
            embeddings=embeddings,
            documents=texts,
            metadatas=metadatas
        )

        print(f"[VectorStore] Stored {len(texts)} chunks.")
        return len(texts)

    def search(self, query: str, top_k: int = 4, doc_ids: list = None) -> list[dict]:
        """
        Semantic search: embed query, find top-k similar chunks.

        Args:
            query: User's question
            top_k: Number of chunks to retrieve
            doc_ids: Optional list of doc_ids to restrict search to

        Returns:
            List of dicts with: text, filename, doc_id, chunk_index, score
        """
        query_embedding = self.embed_model.encode([query]).tolist()

        where_filter = None
        if doc_ids:
            if len(doc_ids) == 1:
                where_filter = {"doc_id": {"$eq": doc_ids[0]}}
            else:
                where_filter = {"doc_id": {"$in": doc_ids}}

        results = self.collection.query(
            query_embeddings=query_embedding,
            n_results=min(top_k, self.collection.count() or 1),
            where=where_filter,
            include=["documents", "metadatas", "distances"]
        )

        retrieved = []
        if results and results["documents"]:
            for doc, meta, dist in zip(
                results["documents"][0],
                results["metadatas"][0],
                results["distances"][0]
            ):
                retrieved.append({
                    "text": doc,
                    "filename": meta.get("filename", "unknown"),
                    "doc_id": meta.get("doc_id", ""),
                    "chunk_index": meta.get("chunk_index", 0),
                    "score": round(1 - dist, 4)   # convert distance → similarity
                })

        return retrieved

    def delete_document(self, doc_id: str) -> bool:
        """Delete all chunks belonging to a document."""
        try:
            results = self.collection.get(where={"doc_id": {"$eq": doc_id}})
            if results and results["ids"]:
                self.collection.delete(ids=results["ids"])
                print(f"[VectorStore] Deleted {len(results['ids'])} chunks for doc_id={doc_id}")
            return True
        except Exception as e:
            print(f"[VectorStore] Delete error: {e}")
            return False

    def list_documents(self) -> list[dict]:
        """Return a list of unique documents stored."""
        try:
            results = self.collection.get(include=["metadatas"])
            seen = {}
            for meta in results["metadatas"]:
                doc_id = meta.get("doc_id")
                if doc_id and doc_id not in seen:
                    seen[doc_id] = {
                        "doc_id": doc_id,
                        "filename": meta.get("filename", "unknown")
                    }
            return list(seen.values())
        except Exception:
            return []

    def get_all_chunks(self, doc_ids: list = None) -> list[dict]:
        """Return all chunks for BM25 indexing."""
        try:
            if doc_ids:
                if len(doc_ids) == 1:
                    results = self.collection.get(
                        where={"doc_id": {"$eq": doc_ids[0]}},
                        include=["documents", "metadatas"]
                    )
                else:
                    results = self.collection.get(
                        where={"doc_id": {"$in": doc_ids}},
                        include=["documents", "metadatas"]
                    )
            else:
                results = self.collection.get(
                    include=["documents", "metadatas"]
                )

            chunks = []
            for doc, meta in zip(results["documents"], results["metadatas"]):
                chunks.append({
                    "text": doc,
                    "filename": meta.get("filename", "unknown"),
                    "doc_id": meta.get("doc_id", ""),
                    "chunk_index": meta.get("chunk_index", 0)
                })
            return chunks
        except Exception as e:
            print(f"[VectorStore] get_all_chunks error: {e}")
            return []

    def total_chunks(self) -> int:
        return self.collection.count()


