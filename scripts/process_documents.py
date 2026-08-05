#!/usr/bin/env python3
"""
scripts/process_documents.py — Vinmec Medical HTML Parser & Normalizer

Mục tiêu: Chuyển đổi dữ liệu HTML thô thành dữ liệu y khoa có cấu trúc chuẩn.
Đầu vào: data/v1/raw/vinmec_html/*.json
Đầu ra: data/v1/processed/documents.json
Logging: logs/processing.log
"""

import argparse
import json
import logging
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from bs4 import BeautifulSoup, Tag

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
except Exception:
    DATA_DIR = ROOT_DIR / "data" / "v1"
    LOG_DIR = ROOT_DIR / "logs"

RAW_DIR = DATA_DIR / "raw" / "vinmec_html"
PROCESSED_DIR = DATA_DIR / "processed"
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)

logger = logging.getLogger("process_documents")
logger.setLevel(logging.INFO)
file_handler = logging.FileHandler(LOG_DIR / "processing.log", encoding="utf-8")
file_handler.setFormatter(logging.Formatter("[%(asctime)s] [%(levelname)s] %(message)s"))
console_handler = logging.StreamHandler(sys.stdout)
console_handler.setFormatter(logging.Formatter("[process] %(levelname)s: %(message)s"))
logger.addHandler(file_handler)
logger.addHandler(console_handler)

UNWANTED_TAGS = ["script", "style", "nav", "footer", "header", "iframe", "noscript", "aside", "form"]


def clean_soup(soup: BeautifulSoup) -> BeautifulSoup:
    """Loại bỏ thẻ rác, quảng cáo, script, nav, footer."""
    for tag in soup.find_all(UNWANTED_TAGS):
        tag.decompose()
    for ad_class in ["ads", "advertisement", "social-share", "related-articles", "footer-content"]:
        for tag in soup.find_all(class_=ad_class):
            tag.decompose()
    return soup


def extract_author(soup: BeautifulSoup) -> str:
    """Bóc tách thông tin tác giả / bác sĩ tham vấn y khoa."""
    author_elem = soup.find(class_=lambda c: c and "author" in str(c).lower())
    if author_elem:
        return author_elem.get_text(strip=True)
    text = soup.get_text()
    if "Tham vấn y khoa:" in text:
        for line in text.splitlines():
            if "Tham vấn y khoa:" in line:
                return line.strip()
    return "Bác sĩ Chuyên khoa Vinmec"


BOILERPLATE_KEYWORDS = [
    "hotline", "cskh", "đặt lịch", "tải ngay", "gửi yêu cầu",
    "tư vấn dịch vụ", "trung tâm y học tái tạo", "dịch vụ khách hàng",
    "content not available", "lỗi", "không tìm thấy dữ liệu"
]


def is_boilerplate_section(heading: str, content: str) -> bool:
    """Kiểm tra xem section có phải là rác chân trang (Hotline, Booking App, Ads) hay không."""
    heading_lower = heading.lower()
    content_lower = content.lower()
    for kw in BOILERPLATE_KEYWORDS:
        if kw in heading_lower:
            return True
    # Nếu nội dung chứa số điện thoại hotline tổng đài liên tiếp
    if "times city" in content_lower and "central park" in content_lower:
        return True
    if "tải ngay" in content_lower and "myvinmec" in content_lower:
        return True
    return False


def extract_sections(soup: BeautifulSoup) -> List[Dict[str, str]]:
    """Phân tách các section y khoa linh hoạt và lọc triệt để rác chân trang."""
    sections: List[Dict[str, str]] = []
    
    # Tìm vùng chứa nội dung chính bài viết
    main_container = (
        soup.find("article")
        or soup.find(class_=lambda c: c and any(k in str(c).lower() for k in ["content", "detail", "article", "post"]))
        or soup.body
        or soup
    )

    headings = main_container.find_all(["h2", "h3", "h4"])
    
    if not headings:
        # Nếu bài viết dùng thẻ p, div bôi đậm làm tiêu đề
        headings = [
            elem for elem in main_container.find_all(["strong", "b"])
            if 5 < len(elem.get_text(strip=True)) < 120
        ]

    if headings:
        seen_headings = set()
        for heading in headings:
            heading_title = heading.get_text(strip=True)
            if heading_title in seen_headings or is_boilerplate_section(heading_title, ""):
                continue
            seen_headings.add(heading_title)

            content_parts = []
            # Lấy tất cả các thẻ p/div/li nằm dưới tiêu đề này cho đến khi gặp tiêu đề kế tiếp
            for sibling in heading.find_all_next(["p", "ul", "ol", "div"]):
                if sibling.name in ["h2", "h3", "h4"]:
                    break
                text = sibling.get_text(strip=True)
                if len(text) > 30 and not is_boilerplate_section("", text):
                    if text not in content_parts:
                        content_parts.append(text)
                if len("\n".join(content_parts)) > 1500:
                    break

            content_str = "\n".join(content_parts)
            if len(content_str) > 30 and not is_boilerplate_section(heading_title, content_str):
                sections.append({
                    "heading": heading_title,
                    "content": content_str
                })

    # Fallback nếu bài viết không có thẻ heading rõ ràng
    if not sections:
        paragraphs = []
        for p in main_container.find_all(["p", "div"]):
            text = p.get_text(strip=True)
            if len(text) > 40 and not is_boilerplate_section("", text):
                if text not in paragraphs:
                    paragraphs.append(text)
        if paragraphs:
            sections.append({
                "heading": "Tổng quan y khoa Vinmec",
                "content": "\n".join(paragraphs[:8])
            })

    return sections


def calculate_confidence_score(sections: List[Dict[str, str]], author: str) -> float:
    """Tính chỉ số tin cậy (confidence score) của dữ liệu đã parse."""
    if not sections:
        return 0.0
    score = 0.5
    if len(sections) >= 3:
        score += 0.3
    if author and "Bác sĩ" in author:
        score += 0.2
    return min(1.0, round(score, 2))


def process_all_documents(pipeline_id: str) -> int:
    """Đọc tất cả file JSON thô trong raw/ và trích xuất dữ liệu cấu trúc."""
    logger.info(f"[{pipeline_id}] Bắt đầu Process Documents HTML...")
    start_time = time.time()
    raw_files = list(RAW_DIR.glob("*.json"))
    processed_list: List[Dict[str, Any]] = []
    success_count = 0
    failed_count = 0

    if not raw_files:
        logger.warning(f"[{pipeline_id}] Không tìm thấy file JSON thô trong {RAW_DIR}")
        return 0

    for file_path in raw_files:
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                raw_data = json.load(f)

            html_content = raw_data.get("html_content", "")
            url = raw_data.get("url", "")
            title = raw_data.get("title", "")
            category = raw_data.get("category", "")
            content_hash = raw_data.get("content_hash", file_path.stem)

            soup = BeautifulSoup(html_content, "html.parser")
            soup = clean_soup(soup)

            author = extract_author(soup)
            sections = extract_sections(soup)
            confidence = calculate_confidence_score(sections, author)

            doc_entry = {
                "doc_id": f"doc_{content_hash[:12]}",
                "content_hash": content_hash,
                "title": title,
                "author": author,
                "source": "Vinmec",
                "url": url,
                "category": category,
                "confidence_score": confidence,
                "processed_time": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "pipeline_id": pipeline_id,
                "sections": sections
            }

            processed_list.append(doc_entry)
            success_count += 1
            logger.info(f"[{pipeline_id}] Parse thành công bài: '{title[:40]}...' ({len(sections)} sections, score={confidence})")
        except Exception as e:
            failed_count += 1
            logger.error(f"[{pipeline_id}] Lỗi khi parse file {file_path.name}: {e}")

    out_file = PROCESSED_DIR / "documents.json"
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(processed_list, f, ensure_ascii=False, indent=2)

    elapsed = time.time() - start_time
    logger.info(f"[{pipeline_id}] Hoàn thành Process: {success_count} bài thành công, {failed_count} lỗi. Lưu tại {out_file} ({elapsed:.2f}s)")
    return success_count


def main():
    parser = argparse.ArgumentParser(description="Vinmec HTML Normalizer & Section Parser")
    parser.add_argument("--pipeline-id", type=str, default=None, help="Pipeline Execution ID")
    args = parser.parse_args()

    pipeline_id = args.pipeline_id or f"pipe_{time.strftime('%Y%m%d_%H%M%S')}"
    process_all_documents(pipeline_id=pipeline_id)


if __name__ == "__main__":
    main()
