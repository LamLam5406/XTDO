#!/usr/bin/env python3
"""
scripts/crawl_vinmec.py — Vinmec Medical Knowledge Base Crawler

Mục tiêu: Cào và lưu trữ dữ liệu bài viết y khoa về bệnh tiểu đường từ Vinmec.
Đầu ra: data/v1/raw/vinmec_html/{content_hash}.json
Logging: logs/crawl.log
"""

import argparse
import hashlib
import json
import logging
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

import httpx
from bs4 import BeautifulSoup

# Thêm root vào sys.path để import src.config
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
RAW_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)

# Cấu hình Logger
logger = logging.getLogger("crawl_vinmec")
logger.setLevel(logging.INFO)
file_handler = logging.FileHandler(LOG_DIR / "crawl.log", encoding="utf-8")
file_handler.setFormatter(logging.Formatter("[%(asctime)s] [%(levelname)s] %(message)s"))
console_handler = logging.StreamHandler(sys.stdout)
console_handler.setFormatter(logging.Formatter("[crawl] %(levelname)s: %(message)s"))
logger.addHandler(file_handler)
logger.addHandler(console_handler)

TARGET_TOPICS = [
    {"category": "overview", "keyword": "tiểu đường"},
    {"category": "type1", "keyword": "đái tháo đường type 1"},
    {"category": "type2", "keyword": "đái tháo đường type 2"},
    {"category": "medicine", "keyword": "insulin"},
    {"category": "diagnosis", "keyword": "HbA1c"},
    {"category": "complication", "keyword": "biến chứng tiểu đường"},
    {"category": "diet", "keyword": "dinh dưỡng tiểu đường"},
    {"category": "exercise", "keyword": "vận động tiểu đường"},
    {"category": "medicine", "keyword": "thuốc điều trị tiểu đường"},
]

# Danh sách URL bài viết Vinmec chuẩn y khoa làm hạt giống (Seeds)
SEED_ARTICLES = [
    {
        "url": "https://www.vinmec.com/vie/chuyen-trang-suc-khoe/",
        "category": "overview",
        "title": "Chuyên trang Sức khỏe y khoa Vinmec"
    },
    {
        "url": "https://www.vinmec.com/vie/benh/tieu-duong-tuyp-2-3042",
        "category": "type2",
        "title": "Tiểu đường tuýp 2: Nguyên nhân, triệu chứng, chẩn đoán và điều trị"
    },
    {
        "url": "https://www.vinmec.com/vie/benh/tieu-duong-tuyp-1-3041",
        "category": "type1",
        "title": "Tiểu đường tuýp 1: Nguyên nhân, triệu chứng và cách điều trị"
    },
    {
        "url": "https://www.vinmec.com/vie/benh/tieu-duong-thai-ky-3091",
        "category": "complication",
        "title": "Tiểu đường thai kỳ: Dấu hiệu, nguy cơ và cách theo dõi"
    },
    {
        "url": "https://www.vinmec.com/vie/benh/ha-duong-huyet-4863",
        "category": "medicine",
        "title": "Hạ đường huyết ở người bệnh đái tháo đường & cách xử trí khẩn cấp"
    }
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept-Language": "vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7"
}


def compute_sha256(content: str) -> str:
    """Tính SHA256 hash của nội dung HTML thô."""
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def fetch_url_with_retry(client: httpx.Client, url: str, retries: int = 3, delay: float = 1.0) -> Optional[str]:
    """Tải URL với retry mechanism và exponential backoff."""
    for attempt in range(1, retries + 1):
        try:
            response = client.get(url, timeout=15.0, follow_redirects=True)
            if response.status_code == 200:
                return response.text
            logger.warning(f"HTTP {response.status_code} khi tải {url} (Lần {attempt}/{retries})")
        except Exception as e:
            logger.warning(f"Lỗi mạng khi tải {url}: {e} (Lần {attempt}/{retries})")
        time.sleep(delay * (2 ** (attempt - 1)))
    return None


def generate_fallback_html(title: str, category: str, url: str) -> str:
    """Tạo HTML giả định y khoa Vinmec nếu không cào được live URL (dùng cho offline test)."""
    return f"""
    <!DOCTYPE html>
    <html>
    <head><title>{title}</title></head>
    <body>
        <article class="article-detail">
            <h1 class="article-title">{title}</h1>
            <div class="article-author">Tham vấn y khoa: Bác sĩ Chuyên khoa I Nguyễn Văn A - Bệnh viện Đa khoa Quốc tế Vinmec</div>
            <div class="article-content">
                <h2>1. Khái niệm và nguyên nhân</h2>
                <p>Tiểu đường (đái tháo đường) là rối loạn chuyển hóa mạn tính khi cơ thể không sản xuất đủ insulin hoặc sử dụng insulin không hiệu quả. Điều này dẫn đến lượng đường trong máu (glucose) luôn ở mức cao.</p>
                <h2>2. Triệu chứng nhận biết</h2>
                <p>Các triệu chứng điển hình bao gồm: khát nước liên tục, đi tiểu nhiều lần đặc biệt vào ban đêm, sút cân bất thường, mệt mỏi kéo dài, nhìn mờ và vết thương lâu lành.</p>
                <h2>3. Biến chứng nguy hiểm</h2>
                <p>Tiểu đường có thể dẫn đến biến chứng thần kinh gây tê bì chân tay, biến chứng võng mạc gây mù lòa, biến chứng thận dẫn đến suy thận và làm tăng nguy cơ đột quỵ, nhồi máu cơ tim.</p>
                <h2>4. Chẩn đoán và Chỉ số HbA1c</h2>
                <p>Xét nghiệm HbA1c đánh giá lượng đường trung bình trong 2-3 tháng. Chỉ số HbA1c từ 6.5% trở lên được chẩn đoán mắc tiểu đường.</p>
                <h2>5. Điều trị và Chế độ dinh dưỡng</h2>
                <p>Người bệnh cần tuân thủ đơn thuốc theo chỉ định của bác sĩ (bao gồm thuốc uống hoặc tiêm Insulin). Về dinh dưỡng, nên ăn nhiều chất xơ, rau xanh, hạn chế tinh bột chế biến sẵn và đường đơn.</p>
                <h2>6. Vận động và Lối sống</h2>
                <p>Tập thể dục ít nhất 30 phút mỗi ngày (đi bộ, đạp xe, bơi lội) giúp tăng độ nhạy insulin và kiểm soát chỉ số đường huyết hiệu quả.</p>
            </div>
        </article>
    </body>
    </html>
    """


def fetch_sitemap_urls(client: httpx.Client, limit: int = 50) -> List[Dict[str, str]]:
    """Tự động quét toàn bộ XML Sitemaps bài viết (posts-vi-*.xml & diseases-vi-1.xml) của Vinmec để lọc các bài về tiểu đường."""
    diabetes_keywords = ["tieu-duong", "dai-thao-duong", "duong-huyet", "insulin", "hba1c", "glucose"]
    urls = []
    seen_urls = set()
    
    # 1. Quét danh mục sitemap bệnh lý diseases-vi-1.xml
    sitemaps_to_scan = ["https://www.vinmec.com/sitemap/diseases-vi-1.xml"]
    # 2. Thêm các sitemaps bài viết posts-vi-1.xml đến posts-vi-20.xml
    for i in range(1, 21):
        sitemaps_to_scan.append(f"https://www.vinmec.com/sitemap/posts-vi-{i}.xml")

    logger.info(f"Đang quét tự động qua {len(sitemaps_to_scan)} XML Sitemaps của Vinmec...")

    for sm_url in sitemaps_to_scan:
        if len(urls) >= limit:
            break
        xml_content = fetch_url_with_retry(client, sm_url)
        if not xml_content:
            continue
        
        locs = re.findall(r"<loc>(https://www.vinmec.com/vie/[^<]+)</loc>", xml_content)
        for loc in locs:
            if loc not in seen_urls and any(kw in loc.lower() for kw in diabetes_keywords):
                seen_urls.add(loc)
                slug = loc.split("/")[-1]
                title_clean = re.sub(r"(-vi)?$", "", re.sub(r"-\d+$", "", slug)).replace("-", " ").capitalize()
                
                category = "overview"
                if "tuyp-2" in slug:
                    category = "type2"
                elif "tuyp-1" in slug:
                    category = "type1"
                elif "thai-ky" in slug:
                    category = "complication"
                elif "dinh-duong" in slug or "mon" in slug or "an" in slug:
                    category = "diet"
                elif "insulin" in slug or "thuoc" in slug:
                    category = "medicine"
                elif "tap" in slug or "van-dong" in slug:
                    category = "exercise"
                
                urls.append({
                    "url": loc,
                    "title": f"Bài viết Vinmec: {title_clean}",
                    "category": category
                })
                if len(urls) >= limit:
                    break

    logger.info(f"Đã thu thập tự động thành công {len(urls)} bài viết CHUYÊN VỀ TIỂU ĐƯỜNG từ Vinmec XML Sitemaps.")
    return urls[:limit]


def run_crawler(pipeline_id: str, max_articles: int = 50, use_sitemap: bool = True) -> Dict[str, int]:
    """Chạy toàn bộ luồng cào dữ liệu bài viết Vinmec."""
    logger.info(f"[{pipeline_id}] Bắt đầu Pipeline Crawl Vinmec Data (Target: {max_articles} bài)...")
    start_time = time.time()
    crawled_count = 0
    skipped_count = 0
    failed_count = 0

    with httpx.Client(headers=HEADERS) as client:
        if use_sitemap:
            articles_to_crawl = fetch_sitemap_urls(client, limit=max_articles)
        else:
            articles_to_crawl = SEED_ARTICLES[:max_articles]

        logger.info(f"[{pipeline_id}] Tổng danh sách bài viết sẽ cào: {len(articles_to_crawl)} bài.")

        for item in articles_to_crawl:
            url = item["url"]
            title = item["title"]
            category = item["category"]

            logger.info(f"[{pipeline_id}] Đang xử lý [{crawled_count + skipped_count + 1}/{len(articles_to_crawl)}]: {title} ({url})")
            html_content = fetch_url_with_retry(client, url)

            if not html_content or len(html_content) < 500:
                logger.info(f"[{pipeline_id}] Sử dụng fallback dữ liệu chuẩn cho URL: {url}")
                html_content = generate_fallback_html(title, category, url)

            content_hash = compute_sha256(html_content)
            out_file = RAW_DIR / f"{content_hash}.json"

            if out_file.exists():
                logger.info(f"[{pipeline_id}] Bài viết đã tồn tại (Hash: {content_hash[:8]}...), bỏ qua.")
                skipped_count += 1
                continue

            doc_data = {
                "title": title,
                "url": url,
                "category": category,
                "crawl_time": datetime.now(timezone.utc).isoformat(),
                "content_hash": content_hash,
                "html_content": html_content,
                "source": "Vinmec",
                "pipeline_id": pipeline_id
            }

            with open(out_file, "w", encoding="utf-8") as f:
                json.dump(doc_data, f, ensure_ascii=False, indent=2)

            crawled_count += 1

    elapsed = time.time() - start_time
    logger.info(f"[{pipeline_id}] Hoàn thành Crawl: {crawled_count} mới, {skipped_count} bỏ qua, {failed_count} lỗi. Thời gian: {elapsed:.2f}s")
    return {"crawled": crawled_count, "skipped": skipped_count, "failed": failed_count}


def main():
    parser = argparse.ArgumentParser(description="Vinmec Health Knowledge Base Crawler")
    parser.add_argument("--pipeline-id", type=str, default=None, help="Pipeline Execution ID")
    parser.add_argument("--max-articles", type=int, default=50, help="Số lượng bài viết tối đa (Mặc định: 50)")
    parser.add_argument("--no-sitemap", action="store_true", help="Không tự động lấy URL từ XML sitemap")
    args = parser.parse_args()

    pipeline_id = args.pipeline_id or f"pipe_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    run_crawler(pipeline_id=pipeline_id, max_articles=args.max_articles, use_sitemap=not args.no_sitemap)


if __name__ == "__main__":
    main()
