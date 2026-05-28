"""
utils/document_processor.py
Handles parsing and chunking of .txt, .pdf, .docx, .png, .jpg files
Phase 2: Added image processing + table extraction
"""

import os
import re
import base64
from pathlib import Path


def load_document(file_path: str) -> str:
    ext = Path(file_path).suffix.lower()
    if ext == ".txt":
        return _load_txt(file_path)
    elif ext == ".pdf":
        return _load_pdf(file_path)
    elif ext == ".docx":
        return _load_docx(file_path)
    elif ext in [".png", ".jpg", ".jpeg", ".webp"]:
        return _load_image(file_path)
    else:
        raise ValueError(f"Unsupported file type: {ext}")


def _load_txt(file_path: str) -> str:
    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        return f.read()


def _load_pdf(file_path: str) -> str:
    text = ""
    try:
        import pdfplumber
        with pdfplumber.open(file_path) as pdf:
            for page_num, page in enumerate(pdf.pages):
                # Extract regular text
                page_text = page.extract_text()
                if page_text:
                    text += f"\n[Page {page_num + 1}]\n{page_text}\n"

                # Extract tables
                tables = page.extract_tables()
                for table_num, table in enumerate(tables):
                    if table:
                        text += f"\n[Table {table_num + 1} on Page {page_num + 1}]\n"
                        for row in table:
                            clean_row = [str(cell).strip() if cell else "" for cell in row]
                            text += " | ".join(clean_row) + "\n"
                        text += "\n"
    except Exception as e:
        import PyPDF2
        with open(file_path, "rb") as f:
            reader = PyPDF2.PdfReader(f)
            for page in reader.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n\n"
    return text.strip()


def _load_docx(file_path: str) -> str:
    from docx import Document
    doc = Document(file_path)
    paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
    return "\n\n".join(paragraphs)


def _load_image(file_path: str) -> str:
    """
    Uses Groq Vision API to extract text and description from image.
    Works for photos, charts, graphs, diagrams, screenshots.
    """
    import os
    from groq import Groq
    from dotenv import load_dotenv
    load_dotenv()

    # Convert image to base64
    ext = Path(file_path).suffix.lower().replace(".", "")
    if ext == "jpg":
        ext = "jpeg"

    with open(file_path, "rb") as f:
        img_b64 = base64.b64encode(f.read()).decode()

    client = Groq(api_key=os.getenv("GROQ_API_KEY"))

    response = client.chat.completions.create(
        model="meta-llama/llama-4-scout-17b-16e-instruct",
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/{ext};base64,{img_b64}"
                        }
                    },
                    {
                        "type": "text",
                        "text": (
                            "Analyze this image in detail. "
                            "If it contains text, extract ALL the text exactly. "
                            "If it contains a chart or graph, describe: the title, "
                            "axis labels, data values, trends, and key insights. "
                            "If it contains a table, extract all rows and columns. "
                            "If it is a diagram or photo, describe everything you see in detail. "
                            "Be thorough and structured."
                        )
                    }
                ]
            }
        ],
        max_tokens=1024
    )

    description = response.choices[0].message.content.strip()
    filename = Path(file_path).name
    return f"[Image: {filename}]\n\n{description}"


def chunk_text(text: str, chunk_size: int = 800, chunk_overlap: int = 100) -> list[dict]:
    # Clean text
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r" {2,}", " ", text)
    text = text.strip()

    chunks = []
    start = 0
    chunk_index = 0

    while start < len(text):
        end = start + chunk_size

        if end < len(text):
            search_start = max(start, end - 150)
            search_text = text[search_start:end]
            best_break = -1

            for punct in ["\n\n", "\n", ". ", "? ", "! "]:
                idx = search_text.rfind(punct)
                if idx != -1:
                    best_break = search_start + idx + len(punct)
                    break

            if best_break != -1:
                end = best_break

        chunk_val = text[start:end].strip()
        if chunk_val:
            chunks.append({
                "text": chunk_val,
                "chunk_index": chunk_index,
                "char_start": start
            })
            chunk_index += 1

        start = end - chunk_overlap
        if start <= 0 or start >= len(text):
            break

    return chunks


def get_file_metadata(file_path: str) -> dict:
    stat = os.stat(file_path)
    return {
        "filename": Path(file_path).name,
        "extension": Path(file_path).suffix.lower(),
        "size_kb": round(stat.st_size / 1024, 2),
        "path": file_path
    }