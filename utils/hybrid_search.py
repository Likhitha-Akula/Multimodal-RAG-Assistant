"""
utils/hybrid_search.py
Hybrid search = Semantic search (ChromaDB) + Keyword search (BM25)
Combines both scores for better retrieval accuracy.
"""

from rank_bm25 import BM25Okapi
import re


def tokenize(text: str) -> list[str]:
    """Simple tokenizer: lowercase, remove punctuation, split by space."""
    text = text.lower()
    text = re.sub(r'[^a-z0-9\s]', ' ', text)
    return [t for t in text.split() if len(t) > 1]


def hybrid_search(
    query: str,
    semantic_results: list[dict],
    all_chunks: list[dict],
    top_k: int = 4,
    semantic_weight: float = 0.6,
    bm25_weight: float = 0.4
) -> list[dict]:
    """
    Combines semantic search results with BM25 keyword search.

    Args:
        query: User's question
        semantic_results: Results from ChromaDB vector search
        all_chunks: All chunks from vector store for BM25 indexing
        top_k: Number of results to return
        semantic_weight: Weight for semantic score (0-1)
        bm25_weight: Weight for BM25 score (0-1)

    Returns:
        Re-ranked list of chunks
    """
    if not all_chunks:
        return semantic_results

    # ── BM25 Search ───────────────────────────────────────────────
    # Tokenize all chunks
    corpus = [tokenize(c["text"]) for c in all_chunks]
    bm25 = BM25Okapi(corpus)

    # Get BM25 scores for query
    query_tokens = tokenize(query)
    bm25_scores = bm25.get_scores(query_tokens)

    # Normalize BM25 scores to 0-1
    max_bm25 = max(bm25_scores) if max(bm25_scores) > 0 else 1
    bm25_scores_norm = [s / max_bm25 for s in bm25_scores]

    # ── Build combined scores ─────────────────────────────────────
    # Map semantic results by text for quick lookup
    semantic_map = {}
    for r in semantic_results:
        semantic_map[r["text"]] = r["score"]

    # Combine scores for all chunks
    combined = []
    for i, chunk in enumerate(all_chunks):
        semantic_score = semantic_map.get(chunk["text"], 0.0)
        bm25_score = bm25_scores_norm[i]

        # Weighted combination
        final_score = (semantic_weight * semantic_score) + (bm25_weight * bm25_score)

        combined.append({
            "text": chunk["text"],
            "filename": chunk.get("filename", "unknown"),
            "doc_id": chunk.get("doc_id", ""),
            "chunk_index": chunk.get("chunk_index", i),
            "score": round(final_score, 4),
            "semantic_score": round(semantic_score, 4),
            "bm25_score": round(bm25_score, 4)
        })

    # Sort by combined score and return top_k
    combined.sort(key=lambda x: x["score"], reverse=True)
    return combined[:top_k]