"""
utils/llm_handler.py
Sends retrieved context + user question to Groq LLM and returns the answer.
Groq gives free, fast access to Llama3, Mixtral, etc.
"""

import os
from groq import Groq


def get_llm_client() -> Groq:
    api_key = os.getenv("GROQ_API_KEY", "")
    if not api_key or api_key == "your_groq_api_key_here":
        raise ValueError(
            "GROQ_API_KEY not set. Get a free key at https://console.groq.com "
            "and add it to your .env file."
        )
    return Groq(api_key=api_key)


def build_prompt(question: str, context_chunks: list[dict]) -> list[dict]:
    """
    Builds the message list for the LLM:
    - System prompt: instructs the model to answer only from context
    - User message: context blocks + question
    """

    # Format retrieved chunks
    context_text = ""
    for i, chunk in enumerate(context_chunks, 1):
        context_text += f"\n--- Source {i}: {chunk['filename']} (chunk {chunk['chunk_index']}) ---\n"
        context_text += chunk["text"].strip()
        context_text += "\n"

    system_prompt = (
        "You are a helpful assistant that answers questions based ONLY on the provided document context. "
        "If the answer is not found in the context, say 'I could not find relevant information in the uploaded documents.' "
        "Always mention which source/document you are referencing in your answer. "
        "Be concise and accurate."
    )

    user_message = (
        f"Context from uploaded documents:\n{context_text}\n\n"
        f"Question: {question}\n\n"
        f"Answer based on the context above:"
    )

    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_message}
    ]


def generate_answer(
    question: str,
    context_chunks: list[dict],
    chat_history: list[dict] = None,
    model: str = None
) -> dict:
    """
    Generate an answer using the LLM.

    Args:
        question: User's question
        context_chunks: Retrieved chunks from vector store
        chat_history: Previous messages for multi-turn context (optional)
        model: LLM model name (defaults to env var)

    Returns:
        dict with keys: answer, model, input_tokens, output_tokens
    """
    client = get_llm_client()
    model = model or os.getenv("LLM_MODEL", "llama3-8b-8192")

    if not context_chunks:
        return {
            "answer": "No relevant documents found. Please upload documents first and then ask your question.",
            "model": model,
            "input_tokens": 0,
            "output_tokens": 0
        }

    messages = build_prompt(question, context_chunks)

    # Inject chat history (last 6 turns) for multi-turn conversations
    if chat_history:
        recent_history = chat_history[-6:]
        messages = [messages[0]] + recent_history + [messages[1]]

    response = client.chat.completions.create(
        model=model,
        messages=messages,
        temperature=0.2,          # Low temperature = factual, focused answers
        max_tokens=1024,
    )

    answer = response.choices[0].message.content.strip()
    usage = response.usage

    return {
        "answer": answer,
        "model": model,
        "input_tokens": usage.prompt_tokens,
        "output_tokens": usage.completion_tokens
    }


def summarize_document(text_sample: str, filename: str, model: str = None) -> str:
    """Generate a short summary of the uploaded document."""
    client = get_llm_client()
    model = model or os.getenv("LLM_MODEL", "llama3-8b-8192")

    # Use first 3000 chars as sample
    sample = text_sample[:3000]

    response = client.chat.completions.create(
        model=model,
        messages=[
            {
                "role": "user",
                "content": (
                    f"Give a 2-3 sentence summary of this document '{filename}':\n\n{sample}\n\n"
                    "Summary:"
                )
            }
        ],
        temperature=0.3,
        max_tokens=200
    )

    return response.choices[0].message.content.strip()
