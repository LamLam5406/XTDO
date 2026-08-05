# Công Nghệ Sử Dụng & Workflow Dự Án AI Agent Tiểu Đường

Dự án xây dựng **AI Agent Giáo dục Sức khỏe Tiểu đường Cá nhân hóa** truy xuất kiến thức y khoa từ **Vinmec**. Tài liệu này mô tả chi tiết danh mục công nghệ (Tech Stack) và quy trình hoạt động (Workflow) của toàn bộ hệ thống.

---

## 1. Danh Mục Công Nghệ (Technology Stack)

| Tầng Hệ Thống (Layer) | Công Nghệ | Phiên Bản / Chi Tiết | Lý Do Lựa Chọn & Vai Trò |
| :--- | :--- | :--- | :--- |
| **Backend Framework** | **FastAPI** | Python 3.11+ | Hiệu năng cao (Async/Await), tự động sinh tài liệu Swagger UI, kiểm soát dữ liệu chặt chẽ qua Pydantic. |
| **AI Orchestration** | **LangGraph** | Latest | Khởi tạo mô hình Multi-Agent theo dạng Đồ thị Trạng thái (StateGraph), kiểm soát luồng điều hướng linh hoạt (Conditional Edges) và quản lý State tập trung. |
| **LLM & Embeddings** | **OpenAI GPT-4o-mini / Gemini** | API | Mô hình ngôn ngữ lớn phục vụ suy luận, tổng hợp thông tin và nhúng vector (Embedding) cho dữ liệu văn bản y khoa. |
| **Vector Database** | **Qdrant** | Latest Docker | Cơ sở dữ liệu Vector chuyên dụng hiệu năng cao, hỗ trợ truy vấn tương đồng (Cosine/Euclidean) và lọc dữ liệu nâng cao theo Metadata (Payload filtering). |
| **Relational Database**| **PostgreSQL** | 15+ | Cơ sở dữ liệu quan hệ lưu trữ Hồ sơ sức khỏe người dùng (UserProfile), Lịch sử hội thoại (Chat History) và Nhật ký hệ thống. |
| **Data Processing** | **BeautifulSoup4, HTTPX, LangChain** | Python Libraries | Cào dữ liệu bài viết Vinmec, trích xuất HTML, bóc tách cấu trúc, chia nhỏ đoạn văn (Chunking) theo ngữ nghĩa y học. |
| **Frontend** | **Next.js / React** | Next.js 14+ | Giao diện người dùng hiện đại, tối ưu SEO, hỗ trợ Server-Side Rendering (SSR) và giao diện Chatbot mượt mà. |
| **Containerization** | **Docker & Docker Compose** | Docker Engine | Đóng gói toàn bộ dịch vụ (Backend, Qdrant, Postgres) chạy đồng bộ trong môi trường cô lập, dễ dàng deploy. |

---

## 2. Quy Trình Xử Lý Dữ Liệu Y Khoa (Data Pipeline Workflow)

Dữ liệu y khoa chỉ sử dụng nguồn duy nhất từ **Chuyên trang Sức khỏe Vinmec** (`https://www.vinmec.com/vie/chuyen-trang-suc-khoe/`).

```mermaid
flowchart TD
    A[Vinmec Website<br/>Chuyên trang tiểu đường] -->|Web Crawling<br/>BeautifulSoup4/HTTPX| B[Raw Data Storage<br/>HTML / JSON]
    B -->|HTML Parsing & Cleaning| C[Cleaned Documents<br/>Xóa quảng cáo, script, thẻ rác]
    C -->|Document Structuring| D[Structured Articles<br/>Title, Author, Category, Sections, Content]
    D -->|Semantic Chunking| E[Document Chunks<br/>Chia đoạn theo tiêu đề mục & nội dung y khoa]
    E -->|Embedding Generation| F[Vector Embeddings<br/>text-embedding-3-small / Gemini]
    F -->|Ingestion & Indexing| G[(Qdrant Vector DB<br/>Vectors + Payload Metadata)]
```

### Các tiêu chuẩn lưu trữ dữ liệu:
1. **Dữ liệu thô (Raw Data):** Lưu giữ URL gốc, Tiêu đề, Ngày xuất bản, Tác giả/Bác sĩ kiểm duyệt, Nội dung HTML ban đầu.
2. **Dữ liệu đã xử lý (Processed Data):** Cấu trúc chuẩn hóa bao gồm `title`, `source` (Vinmec), `url`, `category`, `sections`, `content`.
3. **Dữ liệu Chunks (Chunk Data):** Chia theo tiêu đề mục và ranh giới ngữ nghĩa. Mỗi chunk giữ đầy đủ Metadata:
   - `source`: "Vinmec"
   - `article_title`: Tiêu đề bài viết
   - `url`: Link gốc bài viết Vinmec
   - `section`: Tên mục y khoa (Ví dụ: "Biến chứng", "Triệu chứng", "Chế độ ăn")
   - `timestamp`: Thời gian cào/cập nhật dữ liệu

---

## 3. Kiến Trúc Luồng Điều Phối AI Agent (Agent Workflow)

Hệ thống hoạt động theo mô hình **Supervisor Multi-Agent Architecture** sử dụng LangGraph:

```mermaid
graph TD
    User([Người dùng Chat Request]) -->|Gửi tin nhắn + User ID| API[FastAPI Route /api/v1/chat]
    API -->|Nạp User Profile & State| Supervisor[Supervisor Agent<br/>Điều phối chính]
    
    Supervisor -->|Routing Decision| Distribute{Chuyên Mục Khái Niệm?}
    
    Distribute -->|Kiến thức Tiểu đường| MedAgent[Medical Knowledge Agent<br/>Tra cứu Qdrant RAG]
    Distribute -->|Dinh dưỡng & Thực đơn| NutriAgent[Nutrition Agent<br/>Tư vấn chế độ ăn tiểu đường]
    Distribute -->|Vận động & Thói quen| ExerAgent[Exercise Agent<br/>Hướng dẫn tập luyện]
    Distribute -->|Chỉ số cá nhân| PersAgent[Personalization Agent<br/>Phân tích BMI, HbA1c, Đường huyết]
    
    MedAgent --> SafetyAgent[Safety Agent<br/>Kiểm duyệt An toàn Y tế]
    NutriAgent --> SafetyAgent
    ExerAgent --> SafetyAgent
    PersAgent --> SafetyAgent
    
    SafetyAgent -->|Thêm cảnh báo bác sĩ / Cắt hallucination| Finalizer[Tổng hợp câu trả lời cuối]
    Finalizer -->|Trả phản hồi JSON| API
    API -->|Render UI| User
```

### Chi tiết nhiệm vụ các Agent:
1. **Supervisor Agent:** Phân tích intent câu hỏi người dùng, kết hợp với hồ sơ cá nhân để quyết định gọi các Agent chuyên trách phù hợp.
2. **Medical Knowledge Agent:** Sử dụng Qdrant RAG Tool để tìm kiếm các đoạn văn bản Vinmec chuẩn y khoa liên quan nhất.
3. **Nutrition Agent:** Đưa ra tư vấn dinh dưỡng, tháp thức ăn cho bệnh nhân tiểu đường theo chỉ định y khoa.
4. **Exercise Agent:** Đề xuất thói quen vận động phù hợp với độ tuổi và thể trạng người bệnh.
5. **Personalization Agent:** Đọc các chỉ số BMI, HbA1c, chỉ số đường huyết hiện tại từ PostgreSQL để điều chỉnh lời khuyên phù hợp nhất cho từng cá nhân.
6. **Safety Agent (Màng lọc an toàn y tế):**
   - Đảm bảo câu trả lời căn cứ 100% vào nguồn Vinmec (Grounding).
   - Ngăn chặn hoàn toàn việc chẩn đoán bệnh hoặc tự ý thay đổi đơn thuốc.
   - Thêm khuyến cáo tự động đi khám bác sĩ ngay khi phát hiện người dùng có triệu chứng nguy hiểm cấp tính.

---

## 4. Quy Trình Phát Triển & Triển Khai (Development Workflow)

```mermaid
sequenceDiagram
    autonumber
    actor Dev as Developer
    participant Local as Local Environment
    participant Git as GitHub Repository
    participant Docker as Docker Compose Stack
    participant Prod as Cloud Server (Render / VPS)

    Dev->>Local: 1. Phát triển tính năng theo từng Phase (Data -> Core -> Agent -> API)
    Dev->>Local: 2. Chạy kiểm thử pytest trong thư mục tests/
    Dev->>Docker: 3. Chạy docker-compose up --build thử nghiệm toàn bộ Stack
    Dev->>Git: 4. Push code lên GitHub (Auto AI Usage Logging & CI/CD trigger)
    Git->>Prod: 5. Deploy ứng dụng Backend & DB lên Server
```

---

## 5. Bảng Phân Công Nhiệm Vụ Theo Thư Mục

- `scripts/`: Chứa các script cào dữ liệu, xử lý chunking và nạp data vào Qdrant.
- `src/models/`: Định nghĩa Pydantic schemas cho dữ liệu đầu vào/đầu ra và cấu trúc DB.
- `src/services/`: Dịch vụ kết nối database (`postgres_service.py`, `qdrant_service.py`, `llm.py`).
- `src/agents/`: Định nghĩa Graph, Agent State, Supervisor Router và 5 Sub-Agents.
- `src/api/`: Định nghĩa các REST API endpoints kết nối giữa Frontend và Agent Backend.
- `tests/`: Chứa toàn bộ unit test và integration test của hệ thống.
