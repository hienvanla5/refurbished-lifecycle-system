# Đặc tả Mô-đun AI Chatbot Hỗ trợ Kỹ thuật (`AIAssistantService`)

> Nguồn: Báo cáo ĐATN Mục 3.4 (Bảng 3.10, Hình 3.7), `FR-04`, `NFR-07`, `TR-09`.
> Kết quả thử nghiệm Spike Tuần 4 (`AI-003`) & chính sách model Free Tier: [04b-ai-spike-report.md](./04b-ai-spike-report.md).

---

## 1. Kiến trúc, Bảo mật & Cấu hình Runtime (`config.py`)

- Android App tuyệt đối **không** gọi trực tiếp LLM API; toàn bộ yêu cầu đi qua `POST /api/v1/ai/diagnose` (RBAC: `TECHNICIAN`) tại Backend FastAPI.
- API Key (`GEMINI_API_KEY` / `OPENAI_API_KEY`) và cấu hình provider chỉ đọc từ biến môi trường `.env` phía Backend qua `pydantic-settings`.
- Theo kết quả Spike Tuần 4 (`AI-003`), gói miễn phí Gemini (không cần thẻ) gồm các dòng **Gemini Flash** (`3.8 Flash`, `3.6 Flash`), **Flash-Lite** (`3.5 Flash-Lite`, `3.1 Flash-Lite`), **Gemma 4**, model âm thanh & embedding. Provider mặc định đã chốt là **`gemini-3.5-flash-lite`** (bật `thinkingLevel: "minimal"`, HTTP keep-alive, ép luồng tool `ANY -> NONE` và `LLM_MAX_OUTPUT_TOKENS = 260`, `LLM_TEMPERATURE = 0.2` để đạt `~2.70–3.88s < 5.0s`).
- Hỗ trợ tùy chọn OpenAI-compatible gateway (như `OPENAI_API_BASE_URL`, `OPENAI_DISABLE_THINKING = true`). Biến `LLM_DEV_GATEWAY_TIMEOUT_SECONDS` chỉ có hiệu lực ở môi trường không phải production; khi `APP_ENV = production`, timeout hiệu lực luôn khóa cứng `<= LLM_TIMEOUT_SECONDS (5.0s)`.

---

## 2. System Prompt chuẩn (Khớp 100% `ai_context_service.py` — ~116 từ)

```text
Bạn là kỹ sư chẩn đoán phần cứng Smartphone/Tablet (hỗ trợ SIM).
Thiết bị: {model_name} (model_id: {model_id}); lỗi BM-02: {failed_criteria_list}.
Nhiệm vụ:
1. Nêu ngắn nguyên nhân đúng triệu chứng đang hỏi và 3 bước đo kiểm nhanh (điện áp, tổng trở, dòng tiêu thụ).
2. BẮT BUỘC gọi đúng 1 lần search_compatible_spare_parts (không viết lời dẫn), truyền model_id và đúng category theo triệu chứng; không tra hay đề xuất nhóm khác.
Ràng buộc:
- Chỉ dùng part_code, tên và đơn giá từ search_compatible_spare_parts; không tự bịa mã ngoài CSDL.
- Nếu stock_quantity = 0, cảnh báo rõ HẾT HÀNG để báo quản lý nhập bổ sung.
- Trả lời thuần văn bản tiếng Việt 60-95 từ (tối đa 250 từ), không Markdown rườm rà.
```

---

## 3. Payload yêu cầu (`AIDiagnoseRequest`) & Lọc nhóm linh kiện 4 tầng

**Endpoint `POST /api/v1/ai/diagnose` nhận các trường:**
- `device_id` (`string`, required): UUID thiết bị đang kiểm định (Backend tự nạp `model_id`, `full_model_name`, **0 PII**).
- `symptom` (`string`, `3..1000` ký tự, required): Mô tả triệu chứng lỗi phần cứng hoặc mã lỗi IC/Mainboard.
- `failed_criteria` (`list[FailedCriterionInput]`, optional): Danh sách hạng mục `BM-02` đang chấm `DEGRADED`/`FAIL_REPLACE` trên checklist Android; Backend tự hợp nhất với phiếu kiểm định gần nhất trong DB nếu có.
- `focus_criteria_id` (`string`, optional): Mã tiêu chí `BM-02` kỹ thuật viên đang mở khung chat (vd `CK08`, `CK10`) để gắn nhanh `suggested_part_id`.
- `preferred_category` (`AIPartCategory`, optional): Lọc trực tiếp một trong 6 nhóm linh kiện chuẩn (`PIN`, `MAN_HINH`, `CAMERA`, `IC_BO_MACH`, `CONG_SAC`, `AM_THANH`).

**Thứ tự ưu tiên xác định nhóm linh kiện mục tiêu (`resolve_target_categories`):**
1. Nếu có `preferred_category` → khóa cứng theo đúng nhóm này.
2. Nếu có `focus_criteria_id` → ánh xạ theo bảng tiêu chí `CK04–CK25` kết hợp từ khóa triệu chứng.
3. Suy luận trực tiếp từ từ khóa triệu chứng (`_SYMPTOM_CATEGORY_HINTS`, dùng ranh giới từ cho mã ngắn như `ic`, `u2`, `cam`).
4. Chỉ dùng toàn bộ `context.failed_criteria` khi cả 3 nguồn trên đều rỗng (câu hỏi tổng quát).

---

## 4. Tool Calling Schema (`search_compatible_spare_parts`) & Phòng vệ

| Thuộc tính | Đặc tả chi tiết |
|---|---|
| **Function Name** | `search_compatible_spare_parts` |
| **Mục đích** | Truy vấn danh sách linh kiện thay thế tương thích với dòng máy đang kiểm định kèm tồn kho thực tế và đơn giá (`FR-04`, `FR-06`, `NFR-07`). |
| **Parameters JSON Schema** | - `model_id` (`string`, required): UUID dòng máy từ bảng `device_models`.<br>- `category` (`string`, optional, enum): `PIN`, `MAN_HINH`, `CAMERA`, `IC_BO_MACH`, `CONG_SAC`, `AM_THANH`.<br>- `keyword` (`string`, optional): Từ khóa tên linh kiện hoặc mã IC cần tìm (tối đa `100` ký tự). |
| **Phòng vệ Prompt Injection (`locked_model_id`)** | `SparePartsToolExecutor` luôn ép sử dụng `locked_model_id` lấy từ `DeviceDiagnosticContext.model_id` trong DB; nếu LLM truyền `model_id` của dòng máy khác sẽ bị ghi đè và gắn cờ `model_id_overridden = true`. |
| **Tối ưu truy vấn kho** | `JOIN spare_parts` với `part_compatibilities` theo `model_id = :model_id` (chỉ mục `idx_part_compat_model`); tự áp `default_category` nếu LLM bỏ trống cả `category` và `keyword`; hỗ trợ `relax_keyword_within_category` khi `keyword` quá hẹp trả `0` kết quả; sắp xếp `stock_quantity > 0` lên trước. |
| **Return Payload** | `part_id`, `part_code`, `part_name`, `category`, `stock_quantity`, `unit_price`, `technical_note`, `out_of_stock_warning` (và chuỗi `stock_warning` khi `stock_quantity = 0`). |

```json
{
  "type": "function",
  "function": {
    "name": "search_compatible_spare_parts",
    "description": "Truy vấn danh sách linh kiện tương thích với dòng máy hiện tại trong kho cùng tồn kho thực tế và đơn giá.",
    "parameters": {
      "type": "object",
      "properties": {
        "model_id": {
          "type": "string",
          "description": "UUID của dòng máy trong bảng device_models"
        },
        "category": {
          "type": "string",
          "enum": ["PIN", "MAN_HINH", "CAMERA", "IC_BO_MACH", "CONG_SAC", "AM_THANH"],
          "description": "Nhóm linh kiện mục tiêu theo triệu chứng đang hỏi"
        },
        "keyword": {
          "type": "string",
          "description": "Từ khóa tên linh kiện hoặc mã IC"
        }
      },
      "required": ["model_id"]
    }
  }
}
```

---

## 5. Luồng xử lý 6 bước, Hậu kiểm Regex & Cơ chế Fallback cứng 5 giây (`NFR-07`, `TR-09`)

1. Android gửi `AIDiagnoseRequest` tới `POST /api/v1/ai/diagnose`.
2. Backend truy vấn PostgreSQL lấy `model_id`, `full_model_name` và hợp nhất hạng mục `BM-02` lỗi (`DEGRADED` / `FAIL_REPLACE`), hoàn toàn **0 PII**.
3. Nạp ngữ cảnh vào System Prompt (~116 từ) và gửi kèm định nghĩa tool `search_compatible_spare_parts` tới LLM API với `MonotonicDeadline` (**timeout cứng `5.0s`** ở production).
4. Khi LLM yêu cầu gọi tool, `SparePartsToolExecutor` thực thi truy vấn kho có chỉ mục `idx_part_compat_model` với `locked_model_id`.
5. **Hậu kiểm chống bịa mã & lọc kết quả (`_sanitize_diagnosis_text`, `_select_relevant_parts`):**
   - Dùng biểu thức chính quy `_PART_CODE_PATTERN` phát hiện mọi `part_code` do LLM sinh ra không nằm trong tập linh kiện đã truy vấn từ CSDL và tự động thay bằng `[mã chưa có trong kho]`.
   - Kiểm tra bắt buộc có cảnh báo `HẾT HÀNG` nếu bất kỳ linh kiện đề xuất nào có `stock_quantity = 0` (tự nối cảnh báo nếu LLM bỏ sót).
   - Cắt an toàn đảm bảo phản hồi `<= 250` từ tiếng Việt, trả về `is_fallback = false` kèm danh sách thẻ linh kiện `suggested_parts` đã lọc đúng nhóm mục tiêu.
6. **Fallback (`timeout > 5.0s` hoặc lỗi mạng/`503`):** Bắt ngoại lệ ngay, truy vấn trực tiếp `part_compatibilities` + `spare_parts` theo `locked_model_id`, `target_categories` và mã IC trích từ triệu chứng, trả về thẻ linh kiện tồn kho (`is_fallback = true`) kèm thông báo chuẩn:
   > `"Dịch vụ suy luận AI tạm thời gián đoạn, hiển thị danh sách linh kiện tương thích từ kho"`
