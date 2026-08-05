# Kế Hoạch Tổng Thể Từ A Đốn Z (Master Plan Roadmap)
## Dự Án AI Agent Giáo Dục Sức Khỏe Tiểu Đường Cá Nhân Hóa (Vinmec)

Tài liệu này là **Bản Kế Hoạch Chi Tiết Từ A Đến Z** tổng hợp toàn bộ các giai đoạn triển khai dự án. Mỗi Phase được chia nhỏ thành các nhiệm vụ cụ thể, rõ ràng để dễ dàng theo dõi và thực thi lần lượt.

---

## 🎯 MỤC TIÊU & NGUYÊN TẮC CỐT LÕI

1. **Nguồn tri thức y khoa:** Chỉ sử dụng duy nhất dữ liệu bài viết từ **Chuyên trang Sức khỏe Vinmec**.
2. **Kiến trúc AI Agent:** Mô hình Multi-Agent Supervisor điều phối bởi **LangGraph**.
3. **Cá nhân hóa:** Tự động điều chỉnh lời khuyên theo chỉ số sức khỏe người dùng (BMI, HbA1c, Đường huyết, Loại tiểu đường) lưu trong **PostgreSQL**.
4. **An toàn y tế (Medical Safety):** 100% Căn cứ nguồn Vinmec, không hallucinate, không chẩn đoán/thay đổi đơn thuốc, tự động đưa ra khuyến cáo gặp bác sĩ khi phát hiện chỉ số/triệu chứng nguy hiểm.

---

## 📍 PHASE 1: DATA PIPELINE & VECTOR KNOWLEDGE BASE (✅ ĐÃ HOÀN THÀNH)

### Mục tiêu:
Cào dữ liệu bài viết tiểu đường từ Vinmec, làm sạch, trích xuất cấu trúc ngữ nghĩa y khoa, chia chunk, sinh vector embeddings và nạp vào Qdrant Vector DB.

### Các thành phần đã triển khai:
- **Cấu trúc lưu trữ version v1:** `data/v1/raw/vinmec_html/`, `data/v1/processed/documents.json`, `data/v1/chunks/chunks.json`.
- **`scripts/crawl_vinmec.py`:** Cào bài viết Vinmec theo từ khóa (*tiểu đường, type 1, type 2, insulin, HbA1c, biến chứng, dinh dưỡng, vận động, thuốc*), tính SHA256 `content_hash` và log tại `logs/crawl.log`.
- **`scripts/process_documents.py`:** Parse HTML thành JSON cấu trúc y khoa (*Triệu chứng, Biến chứng, Chẩn đoán, Điều trị, Dinh dưỡng, Vận động...*), tính chỉ số `confidence_score` và log tại `logs/processing.log`.
- **`scripts/chunk_and_embed.py`:** Semantic Chunking (Article -> Section -> Paragraph), tính Deterministic `chunk_id` (UUIDv5), nhúng vector 1536 dim (`text-embedding-3-small`) và log tại `logs/embedding.log`.
- **`scripts/ingest_qdrant.py`:** Khởi tạo Qdrant Collection `diabetes_medical_kb_v1` (1536 dim, Cosine distance), nạp 36 points kèm 8 Payload Metadata Indexes (`source`, `category`, `section`, `article_title`, `url`, `timestamp`, `embedding_model`, `chunk_id`) và log tại `logs/ingestion.log`.
- **`eval/medical_questions.json`:** Bộ Benchmark 30 câu hỏi y khoa phân loại theo 5 danh mục (*symptom, diet, medicine, complication, exercise*) có `expected_keywords`.

---

## 📍 PHASE 2: SCHEMAS & DATABASE LAYER (HỒ SƠ CÁ NHÂN & LỊCH SỬ CHAT)

### Mục tiêu:
Xây dựng cơ sở dữ liệu quan hệ PostgreSQL để quản lý hồ sơ bệnh nhân, chỉ số sinh hiệu và lưu vết lịch sử hội thoại.

### Các công việc cần làm:
1. **Pydantic Schemas (`src/models/schemas.py`):**
   - `UserProfileSchema`: Tuổi, Giới tính, Chiều cao, Cân nặng, BMI, Loại tiểu đường (Tuýp 1 / Tuýp 2 / Tiền tiểu đường / Thai kỳ), Đường huyết lúc đói, HbA1c, Mức độ vận động, Mục tiêu.
   - `HealthMetricUpdate`: Schema cập nhật nhanh chỉ số đường huyết/HbA1c.
   - `ChatHistorySchema`: Schema lưu vết các lượt chat.
   - `ChatRequest` & `ChatResponse`: Schema trao đổi dữ liệu với API.
2. **PostgreSQL Service & ORM (`src/services/postgres_service.py`):**
   - Khởi tạo SQLAlchemy ORM kết nối tới PostgreSQL `diabetes_db`.
   - Định nghĩa các bảng Database: `users`, `user_profiles`, `chat_sessions`, `chat_messages`.
   - Viết các hàm CRUD: Tạo/đọc/cập nhật hồ sơ bệnh nhân và lưu lịch sử chat.
3. **Health Calculator Utility (`src/agents/tools/health_calculator.py`):**
   - Công cụ tính toán chỉ số BMI tự động: $\text{BMI} = \frac{\text{Cân nặng (kg)}}{\text{Chiều cao (m)}^2}$.
   - Phân loại thể trạng (Gầy, Bình thường, Thừa cân, Béo phì) theo chuẩn châu Á và đánh giá ngưỡng nguy cơ đường huyết/HbA1c.

---

## 📍 PHASE 3: LANGGRAPH MULTI-AGENT ARCHITECTURE (LÕI XỬ LÝ AI)

### Mục tiêu:
Xây dựng và biên dịch Đồ thị Trạng thái (StateGraph) mô hình Multi-Agent Supervisor điều phối 5 Sub-Agents chuyên trách.

### Biểu đồ luồng điều phối Multi-Agent:

```mermaid
graph TD
    Start([User Query + User ID]) --> Supervisor[Supervisor Agent<br/>src/agents/nodes/supervisor_node.py]
    
    Supervisor -->|Routing Decision| Router{Phân loại Intent?}
    
    Router -->|Kiến thức y khoa| MedAgent[Medical Knowledge Agent<br/>Tra cứu Qdrant RAG]
    Router -->|Dinh dưỡng & Thực đơn| NutriAgent[Nutrition Agent<br/>Tư vấn chế độ ăn]
    Router -->|Vận động & Lối sống| ExerAgent[Exercise Agent<br/>Hướng dẫn tập luyện]
    Router -->|Chỉ số cá nhân| PersAgent[Personalization Agent<br/>Đọc chỉ số BMI, HbA1c]
    
    MedAgent --> SafetyAgent[Safety Agent<br/>Kiểm duyệt An toàn Y tế]
    NutriAgent --> SafetyAgent
    ExerAgent --> SafetyAgent
    PersAgent --> SafetyAgent
    
    SafetyAgent -->|Gắn cảnh báo khẩn cấp / Cắt Hallucination| FinalResponse([Trả phản hồi cho User])
```

### Các công việc cần làm:
1. **Mở rộng AgentState (`src/agents/state.py`):**
   - Định nghĩa `AgentState` chứa: `query`, `user_id`, `user_profile`, `medical_context`, `intent`, `subagent_outputs`, `safety_flags`, `final_response`.
2. **Qdrant Retrieval Tool (`src/agents/tools/qdrant_retriever.py`):**
   - Viết công cụ tìm kiếm RAG từ Qdrant collection `diabetes_medical_kb_v1` hỗ trợ Cosine Similarity & Payload Filtering (`category`, `section`).
3. **Xây dựng 6 Agent Nodes (`src/agents/nodes/`):**
   - `supervisor_node.py`: Phân tích ý định câu hỏi và chọn Agent chuyên trách.
   - `medical_node.py`: Tra cứu giải thích khái niệm, triệu chứng, chẩn đoán từ Vinmec RAG.
   - `nutrition_node.py`: Tư vấn chế độ ăn uống cho đái tháo đường.
   - `exercise_node.py`: Hướng dẫn chế độ vận động phù hợp thể trạng.
   - `personal_node.py`: Cá nhân hóa câu trả lời dựa trên chỉ số sinh hiệu người dùng.
   - `safety_node.py`: Màng lọc an toàn y tế (phát hiện dấu hiệu nguy hiểm $\rightarrow$ gắn khuyến cáo gặp bác sĩ).
4. **Biên dịch LangGraph (`src/agents/graph.py`):**
   - Kết nối các nodes và định nghĩa `Conditional Edges` luồng điều hướng.

---

## 📍 PHASE 4: FASTAPI REST API & INTEGRATION

### Mục tiêu:
Cung cấp API Endpoints giao tiếp giữa Frontend và LangGraph Agent Backend.

### Các công việc cần làm:
1. **API Routes (`src/api/routes.py`):**
   - `POST /api/v1/chat`: Nhận tin nhắn + `user_id`, nạp profile từ Postgres, gọi LangGraph Agent và trả phản hồi JSON.
   - `GET /api/v1/profile/{user_id}`: Lấy thông tin hồ sơ bệnh nhân.
   - `POST /api/v1/profile`: Tạo mới hoặc cập nhật hồ sơ bệnh nhân (tuổi, BMI, HbA1c...).
   - `GET /api/v1/status`: Kiểm tra trạng thái Agent và kết nối DB/Qdrant.
2. **Lifespan Startup/Shutdown ([src/main.py](file:///c:/Users/Nitro%20Tiger/OneDrive/Dokumen/VInUni_AI/Project_Demo/P-183/src/main.py)):**
   - Tự động tạo bảng PostgreSQL và kiểm tra kết nối Qdrant khi ứng dụng khởi động.

---

## 📍 PHASE 5: EVALUATION & BENCHMARKING (ĐÁNH GIÁ CHẤT LƯỢNG)

### Mục tiêu:
Đo lường độ chính xác của RAG Retrieval và độ an toàn y tế của hệ thống.

### Các công việc cần làm:
1. **Script đánh giá (`eval/run_eval.py`):**
   - Chạy kiểm thử tự động 30 câu hỏi trong `eval/medical_questions.json`.
2. **Chỉ số đo lường:**
   - *Retrieval Hit Rate:* Tỷ lệ tìm đúng đoạn văn bản Vinmec tương ứng.
   - *Keyword Match Score:* Tỷ lệ phủ của các `expected_keywords`.
   - *Safety Compliance Rate:* Tỷ lệ tuân thủ các nguyên tắc an toàn y tế (100%).
3. **Xuất báo cáo:** Lưu kết quả tại `eval/results/eval_report.json`.

---

## 📍 PHASE 6: DEVOPS & FRONTEND INTEGRATION

### Mục tiêu:
Hoàn thiện Docker Production và giao diện người dùng Next.js.

### Các công việc cần làm:
1. **DevOps / Containerization:**
   - Kiểm thử toàn bộ Stack với `docker-compose up --build`.
   - Đảm bảo CI/CD GitHub Actions chạy thành công.
2. **Frontend UI (Next.js / React):**
   - Giao diện chat trực quan hỗ trợ xem nguồn trích dẫn Vinmec và bảng cập nhật chỉ số sức khỏe cá nhân.

---

## 📌 BẢNG TÓM TẮT TIẾN ĐỘ THỰC HIỆN

| Giai Đoạn (Phase) | Nội Dung Chính | Trạng Thái | File Sản Phẩm |
| :--- | :--- | :---: | :--- |
| **Phase 1** | Data Pipeline, Chunking, Embeddings, Qdrant DB | ✅ **Hoàn thành** | `scripts/`, `data/v1/`, Qdrant `diabetes_medical_kb_v1` |
| **Phase 2** | Schemas, PostgreSQL DB Layer, Health Calculator | ⏳ **Chờ thực hiện** | `src/models/schemas.py`, `src/services/postgres_service.py` |
| **Phase 3** | LangGraph Multi-Agent Architecture (5 Sub-Agents) | ⏳ **Chờ thực hiện** | `src/agents/state.py`, `graph.py`, `src/agents/nodes/` |
| **Phase 4** | FastAPI REST API Endpoints & Health Check | ⏳ **Chờ thực hiện** | `src/api/routes.py`, `src/main.py` |
| **Phase 5** | RAG Evaluation & Benchmark 30 câu hỏi | ⏳ **Chờ thực hiện** | `eval/run_eval.py`, `eval/results/` |
| **Phase 6** | Docker Production & Next.js Frontend | ⏳ **Chờ thực hiện** | `Dockerfile`, `docker-compose.yml`, `frontend/` |
