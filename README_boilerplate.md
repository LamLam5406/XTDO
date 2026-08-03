# [Tên Dự Án]

> Tóm tắt 1 câu: [Vấn đề] → [Giải pháp AI] cho [Target User]

## Vấn đề (Problem)

Mô tả pain point cụ thể với data/số liệu:
- Ai đang gặp vấn đề?
   Bệnh nhân 
- Vấn đề tốn bao nhiêu thời gian/tiền?
    Từ 30 phút đến 1 tiếng
- Tại sao các giải pháp hiện tại chưa đủ?
    Dễ gặp tin sai lệch, không phù hợp tình trạng cá nhân; nội dung giáo dục của bệnh viện dạng chung, ít cá nhân hóa.
## Giải pháp (Solution)

Sản phẩm giải quyết vấn đề như thế nào bằng AI:
- Feature 1: **Q&A Grounded & Cá nhân hóa**: Hệ thống truy xuất thông tin từ thư viện y khoa đã kiểm duyệt (RAG) và trả lời có trích nguồn rõ ràng, được điều chỉnh theo hồ sơ bệnh nhân (tuổi, bệnh nền, mối quan tâm).
- Feature 2: **Lộ trình học tập chuyên biệt**: Tự động xây dựng lộ trình học kiến thức theo chủ đề (dinh dưỡng, phòng bệnh, chăm sóc bệnh mạn tính), có đánh giá kiến thức (quiz) và theo dõi tiến độ.
- Feature 3: **Guardrails & An toàn Y tế**: Phát hiện dấu hiệu nguy hiểm trong câu hỏi để khuyến cáo đi cấp cứu/gặp bác sĩ; tự động từ chối các yêu cầu chẩn đoán, kê đơn hoặc câu hỏi ngoài phạm vi; bảo mật thông tin PII.

## Target User

- Primary: **Bệnh nhân** (Người dùng cuối cần tra cứu, hỏi đáp thông tin giáo dục sức khỏe an toàn, cá nhân hóa).
- Secondary: **Biên tập viên y khoa** (Sử dụng cơ chế Human-in-the-Loop - HITL để thêm, kiểm duyệt nội dung mới vào thư viện).


## Tech Stack

| Layer | Technology |
|-------|-----------|
| AI Agent | LangGraph + [LLM] |
| Backend | FastAPI + Python 3.11+ |
| Frontend | React/Next.js + TypeScript |
| Database | PostgreSQL / SQLite |
| DevOps | Docker + GitHub Actions |

## Quick Start

```bash
# 1. Clone repo
git clone https://github.com/a20-ai-thuc-chien/A20-App-XXX.git
cd A20-App-XXX

# 2. Setup environment
cp .env.example .env
# Edit .env with your API keys

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run development server
uvicorn src.main:app --reload
```

## Project Structure

```
├── src/
│   ├── agents/          # LangGraph agent definitions
│   │   ├── graph.py     # Main graph (nodes + edges)
│   │   ├── state.py     # State schema
│   │   ├── nodes/       # Individual nodes
│   │   └── tools/       # Agent tools
│   ├── api/             # FastAPI routes
│   ├── models/          # Pydantic schemas
│   ├── services/        # Business logic
│   ├── config.py        # Settings
│   └── main.py          # App entry point
├── tests/               # Test suite
├── docs/                # Documentation
├── eval/                # Evaluation results
├── presentation/        # Demo materials
├── Dockerfile           # Multi-stage build
├── docker-compose.yml   # Full stack
└── .github/workflows/   # CI/CD pipelines
```

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | /health | Health check |
| POST | /api/v1/chat | Chat with agent |
| POST | /api/v1/analyze | Analyze input |

## Deliverables Checklist

- [x] Source Code (GitHub)
- [x] README.md
- [x] Architecture Diagram (`docs/architecture_diagram.md`)
- [x] AI Logs (auto-collected)
- [ ] Live URL / Deploy
- [ ] Video Demo
- [ ] Pitch Deck (`presentation/`)
- [x] Weekly Journal (`JOURNAL.md`)
- [x] Worklog (`WORKLOG.md`)
- [ ] Evaluation Evidence (`eval/results/`)

## Team

| Member | Role | Student ID |
|--------|------|-----------|
| Lâm Vũ | Backend | 2A202601914 |
| Xuân Thế Độ | Backend | 2A202601847 |
| Vũ Minh Quang | Data | 2A202601418 |
| Mai Văn Phương | Frontend | 2A01418
## License

MIT
