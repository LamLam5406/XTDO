#!/usr/bin/env python3
"""
scripts/chunk_and_embed.py — Semantic Chunking & Vector Embedding Generator

Mục tiêu: Thực hiện Semantic Chunking (Article -> Section -> Paragraph), tính Deterministic Chunk ID, 
tạo Vector Embeddings (1536 dimensions) với OpenAI text-embedding-3-small (hoặc fallback).
Đầu vào: data/v1/processed/documents.json
Đầu ra: data/v1/chunks/chunks.json
Logging: logs/embedding.log
"""

import argparse
import json
import logging
import sys
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT_DIR = Path(__file__).resolve().parent.parent
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

try:
    from src.config import get_settings
    settings = get_settings()
    DATA_DIR = Path(settings.data_dir)
    LOG_DIR = Path(settings.log_dir)
    OPENAI_API_KEY = settings.openai_api_key
    EMBEDDING_MODEL = settings.embedding_model_name
except Exception:
    DATA_DIR = ROOT_DIR / "data" / "v1"
    LOG_DIR = ROOT_DIR / "logs"
    OPENAI_API_KEY = ""
    EMBEDDING_MODEL = "text-embedding-3-small"

PROCESSED_FILE = DATA_DIR / "processed" / "documents.json"
CHUNKS_DIR = DATA_DIR / "chunks"
CHUNKS_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)

logger = logging.getLogger("chunk_and_embed")
logger.setLevel(logging.INFO)
file_handler = logging.FileHandler(LOG_DIR / "embedding.log", encoding="utf-8")
file_handler.setFormatter(logging.Formatter("[%(asctime)s] [%(levelname)s] %(message)s"))
console_handler = logging.StreamHandler(sys.stdout)
console_handler.setFormatter(logging.Formatter("[embed] %(levelname)s: %(message)s"))
logger.addHandler(file_handler)
logger.addHandler(console_handler)

EMBEDDING_DIM = 1536


def generate_deterministic_chunk_id(url: str, section: str, index: int) -> str:
    """Tạo Deterministic UUIDv5 cho chunk_id dựa trên url, section và index."""
    name_str = f"{url}#{section}#{index}"
    return str(uuid.uuid5(uuid.NAMESPACE_URL, name_str))


def generate_mock_embedding(text: str, dim: int = EMBEDDING_DIM) -> List[float]:
    """Tạo deterministic vector 1536 chiều từ hash văn bản (Fallback khi không có API key)."""
    seed = sum(ord(c) for c in text)
    import random
    rng = random.Random(seed)
    vec = [rng.uniform(-1.0, 1.0) for _ in range(dim)]
    # Normalize vector L2 norm
    norm = sum(x * x for x in vec) ** 0.5
    return [round(x / norm, 6) for x in vec]


def get_openai_embeddings(texts: List[str]) -> List[List[float]]:
    """Gọi API OpenAI text-embedding-3-small để sinh embeddings."""
    if not OPENAI_API_KEY or OPENAI_API_KEY.startswith("sk-your"):
        logger.info("OPENAI_API_KEY chưa cấu hình. Sử dụng Fallback Embedding Generator (1536 dim).")
        return [generate_mock_embedding(t) for t in texts]

    try:
        from langchain_openai import OpenAIEmbeddings
        embeddings = OpenAIEmbeddings(model=EMBEDDING_MODEL, openai_api_key=OPENAI_API_KEY)
        return embeddings.embed_documents(texts)
    except Exception as e:
        logger.warning(f"Không thể gọi OpenAI API ({e}). Chuyển sang Fallback Embedding Generator.")
        return [generate_mock_embedding(t) for t in texts]


def perform_semantic_chunking(doc: Dict[str, Any], pipeline_id: str) -> List[Dict[str, Any]]:
    """Thực hiện Semantic Chunking theo Article -> Section -> Paragraph."""
    chunks: List[Dict[str, Any]] = []
    title = doc.get("title", "")
    url = doc.get("url", "")
    category = doc.get("category", "")
    sections = doc.get("sections", [])
    processed_time = doc.get("processed_time", "")

    chunk_counter = 0
    for sec in sections:
        heading = sec.get("heading", "Tổng quan")
        content = sec.get("content", "").strip()
        if not content:
            continue

        # Tách nhỏ nội dung section thành các paragraph theo ngắt dòng hoặc dấu câu y khoa
        paragraphs = [p.strip() for p in content.split("\n") if len(p.strip()) > 30]
        if not paragraphs:
            paragraphs = [content]

        # Gom nhóm paragraph khoảng 200-400 từ
        current_chunk_text = ""
        for p in paragraphs:
            if len(current_chunk_text) + len(p) < 800:
                current_chunk_text += (" " + p if current_chunk_text else p)
            else:
                chunk_counter += 1
                cid = generate_deterministic_chunk_id(url, heading, chunk_counter)
                full_text = f"Tiêu đề: {title}\nMục: {heading}\nNội dung: {current_chunk_text}"
                chunks.append({
                    "chunk_id": cid,
                    "text": full_text,
                    "metadata": {
                        "chunk_id": cid,
                        "source": "Vinmec",
                        "article_title": title,
                        "section": heading,
                        "category": category,
                        "url": url,
                        "timestamp": processed_time,
                        "chunk_index": chunk_counter,
                        "pipeline_id": pipeline_id,
                        "embedding_model": EMBEDDING_MODEL
                    }
                })
                current_chunk_text = p

        if current_chunk_text:
            chunk_counter += 1
            cid = generate_deterministic_chunk_id(url, heading, chunk_counter)
            full_text = f"Tiêu đề: {title}\nMục: {heading}\nNội dung: {current_chunk_text}"
            chunks.append({
                "chunk_id": cid,
                "text": full_text,
                "metadata": {
                    "chunk_id": cid,
                    "source": "Vinmec",
                    "article_title": title,
                    "section": heading,
                    "category": category,
                    "url": url,
                    "timestamp": processed_time,
                    "chunk_index": chunk_counter,
                    "pipeline_id": pipeline_id,
                    "embedding_model": EMBEDDING_MODEL
                }
            })

    return chunks


def chunk_and_embed_all(pipeline_id: str) -> int:
    """Đọc documents.json, chia chunk, sinh vector embeddings và lưu chunks.json."""
    logger.info(f"[{pipeline_id}] Bắt đầu Chunking & Embedding...")
    start_time = time.time()

    if not PROCESSED_FILE.exists():
        logger.error(f"[{pipeline_id}] Không tìm thấy file {PROCESSED_FILE}")
        return 0

    with open(PROCESSED_FILE, "r", encoding="utf-8") as f:
        docs = json.load(f)

    all_chunks: List[Dict[str, Any]] = []
    for doc in docs:
        doc_chunks = perform_semantic_chunking(doc, pipeline_id)
        all_chunks.extend(doc_chunks)

    logger.info(f"[{pipeline_id}] Tổng cộng {len(all_chunks)} chunks được tạo từ {len(docs)} bài viết.")

    # Sinh Vectors cho tất cả Chunks
    texts_to_embed = [c["text"] for c in all_chunks]
    logger.info(f"[{pipeline_id}] Đang sinh Embeddings cho {len(texts_to_embed)} chunks (Model: {EMBEDDING_MODEL})...")
    vectors = get_openai_embeddings(texts_to_embed)

    for i, c in enumerate(all_chunks):
        c["vector"] = vectors[i]

    out_file = CHUNKS_DIR / "chunks.json"
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(all_chunks, f, ensure_ascii=False, indent=2)

    elapsed = time.time() - start_time
    logger.info(f"[{pipeline_id}] Hoàn thành Chunking & Embedding: {len(all_chunks)} chunks (Dim: {len(vectors[0])}). Lưu tại {out_file} ({elapsed:.2f}s)")
    return len(all_chunks)


def main():
    parser = argparse.ArgumentParser(description="Semantic Chunking & Vector Embedding Generator")
    parser.add_argument("--pipeline-id", type=str, default=None, help="Pipeline Execution ID")
    args = parser.parse_args()

    pipeline_id = args.pipeline_id or f"pipe_{time.strftime('%Y%m%d_%H%M%S')}"
    chunk_and_embed_all(pipeline_id=pipeline_id)


if __name__ == "__main__":
    main()
