#!/usr/bin/env python3
"""
scripts/ingest_qdrant.py — Qdrant Vector Database Ingestion

Mục tiêu: Nạp Chunks + Vectors (1536 dim) + Payload Metadata vào Collection Qdrant `diabetes_medical_kb_v1`.
Đầu vào: data/v1/chunks/chunks.json
Đầu ra: Qdrant Collection diabetes_medical_kb_v1
Logging: logs/ingestion.log
"""

import argparse
import json
import logging
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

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
    get_settings.cache_clear()
    settings = get_settings()
    DATA_DIR = Path(settings.data_dir)
    LOG_DIR = Path(settings.log_dir)
    QDRANT_HOST = settings.qdrant_host
    QDRANT_PORT = settings.qdrant_port
    QDRANT_API_KEY = settings.qdrant_api_key
    COLLECTION_NAME = getattr(settings, "qdrant_collection", "diabetes_medical_kb_v1")
except Exception:
    DATA_DIR = ROOT_DIR / "data" / "v1"
    LOG_DIR = ROOT_DIR / "logs"
    QDRANT_HOST = "localhost"
    QDRANT_PORT = 6333
    QDRANT_API_KEY = ""
    COLLECTION_NAME = "diabetes_medical_kb_v1"

CHUNKS_FILE = DATA_DIR / "chunks" / "chunks.json"
LOG_DIR.mkdir(parents=True, exist_ok=True)

logger = logging.getLogger("ingest_qdrant")
logger.setLevel(logging.INFO)
file_handler = logging.FileHandler(LOG_DIR / "ingestion.log", encoding="utf-8")
file_handler.setFormatter(logging.Formatter("[%(asctime)s] [%(levelname)s] %(message)s"))
console_handler = logging.StreamHandler(sys.stdout)
console_handler.setFormatter(logging.Formatter("[ingest] %(levelname)s: %(message)s"))
logger.addHandler(file_handler)
logger.addHandler(console_handler)

VECTOR_SIZE = 1536


def get_qdrant_client():
    """Khởi tạo QdrantClient."""
    from qdrant_client import QdrantClient
    if QDRANT_API_KEY:
        return QdrantClient(host=QDRANT_HOST, port=QDRANT_PORT, api_key=QDRANT_API_KEY)
    return QdrantClient(host=QDRANT_HOST, port=QDRANT_PORT)


def setup_qdrant_collection(client, collection_name: str, recreate: bool = True) -> None:
    """Tạo hoặc tái lập Qdrant collection với 1536 dim và Cosine distance."""
    from qdrant_client.http import models

    collections = [c.name for c in client.get_collections().collections]
    if collection_name in collections:
        if recreate:
            logger.info(f"Xóa và tái tạo lại Qdrant Collection '{collection_name}' để làm sạch dữ liệu cũ...")
            client.delete_collection(collection_name=collection_name)
            client.create_collection(
                collection_name=collection_name,
                vectors_config=models.VectorParams(
                    size=VECTOR_SIZE,
                    distance=models.Distance.COSINE
                )
            )
        else:
            logger.info(f"Collection '{collection_name}' đã tồn tại.")
    else:
        logger.info(f"Tạo mới Qdrant Collection '{collection_name}' (Dim: {VECTOR_SIZE}, Distance: Cosine)...")
        client.create_collection(
            collection_name=collection_name,
            vectors_config=models.VectorParams(
                size=VECTOR_SIZE,
                distance=models.Distance.COSINE
            )
        )

    # Đánh Payload Indexes cho các trường để tối ưu lọc tìm kiếm (Filtering)
    index_fields = ["source", "category", "section", "article_title", "url", "timestamp", "embedding_model", "chunk_id"]
    for field in index_fields:
        try:
            client.create_payload_index(
                collection_name=collection_name,
                field_name=field,
                field_schema=models.PayloadSchemaType.KEYWORD
            )
            logger.info(f"Đã tạo Payload Index cho field: '{field}'")
        except Exception:
            pass


def ingest_chunks_to_qdrant(pipeline_id: str) -> int:
    """Nạp tất cả chunks và vectors vào Qdrant."""
    logger.info(f"[{pipeline_id}] Bắt đầu Nạp dữ liệu vào Qdrant DB ({QDRANT_HOST}:{QDRANT_PORT})...")
    start_time = time.time()

    if not CHUNKS_FILE.exists():
        logger.error(f"[{pipeline_id}] Không tìm thấy file {CHUNKS_FILE}")
        return 0

    with open(CHUNKS_FILE, "r", encoding="utf-8") as f:
        chunks = json.load(f)

    if not chunks:
        logger.warning(f"[{pipeline_id}] File chunks rỗng.")
        return 0

    try:
        collection_name = get_settings().qdrant_collection
        client = get_qdrant_client()
        setup_qdrant_collection(client, collection_name)

        from qdrant_client.http import models

        points: List[models.PointStruct] = []
        for c in chunks:
            chunk_id = c["chunk_id"]
            vector = c["vector"]
            payload = c["metadata"].copy()
            payload["text"] = c["text"]
            payload["pipeline_id"] = pipeline_id

            points.append(
                models.PointStruct(
                    id=chunk_id,
                    vector=vector,
                    payload=payload
                )
            )

        # Batch upsert (Mỗi batch 100 points)
        batch_size = 100
        for i in range(0, len(points), batch_size):
            batch = points[i : i + batch_size]
            client.upsert(
                collection_name=collection_name,
                points=batch
            )
            logger.info(f"[{pipeline_id}] Upserted batch {i // batch_size + 1} ({len(batch)} points).")

        elapsed = time.time() - start_time
        logger.info(f"[{pipeline_id}] Hoàn thành Ingestion: Nạp thành công {len(points)} points vào Qdrant Collection '{collection_name}' ({elapsed:.2f}s)")
        return len(points)
    except Exception as e:
        logger.error(f"[{pipeline_id}] Lỗi khi nạp dữ liệu vào Qdrant: {e}")
        return 0


def main():
    parser = argparse.ArgumentParser(description="Qdrant Vector Database Ingestion")
    parser.add_argument("--pipeline-id", type=str, default=None, help="Pipeline Execution ID")
    args = parser.parse_args()

    pipeline_id = args.pipeline_id or f"pipe_{time.strftime('%Y%m%d_%H%M%S')}"
    ingest_chunks_to_qdrant(pipeline_id=pipeline_id)


if __name__ == "__main__":
    main()
