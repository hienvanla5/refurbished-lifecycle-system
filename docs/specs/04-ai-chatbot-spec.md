# Đặc tả Mô-đun AI Chatbot Hỗ trợ Kỹ thuật (`AIAssistantService`)

> Nguồn: Báo cáo ĐATN Mục 3.4 (Bảng 3.9, Hình 3.7), `FR-04`, `NFR-07`, `TR-09`.
> Kết quả thử nghiệm Spike Tuần 4 (`AI-003`) & chính sách model Free Tier: [04b-ai-spike-report.md](./04b-ai-spike-report.md).

---

## 1. Kiến trúc & Bảo mật
- Android App tuyệt đối **không** gọi trực tiếp LLM API; toàn bộ yêu cầu đi qua `POST /api/v1/ai/diagnose` (RBAC: `TECHNICIAN`) tại Backend FastAPI.
- API Key (`GEMINI_API_KEY` / `OPENAI_API_KEY`, provider config) chỉ đọc từ biến môi trường `.env` qua `pydantic-settings`.
- Theo kết quả Spike Tuần 4 (`AI-003`), gói miễn phí Gemini (không cần thẻ) gồm các dòng **Gemini Flash** (`3.8 Flash`, `3.6 Flash`), **Flash-Lite** (`3.5 Flash-Lite`, `3.1 Flash-Lite`), **Gemma 4**, model âm thanh & embedding (trong khi **Gemini 4 Argon**, tạo ảnh/video chỉ thuộc gói trả phí). Provider mặc định được chốt cho giai đoạn phát triển là **`gemini-3.5-flash-lite`** (bật `thinkingLevel: "minimal"`, HTTP keep-alive, ép luồng tool `ANY -> NONE` và `maxOutputTokens: 260` để đạt `~2.70–3.88s < 5.0s`).

---

## 2. System Prompt chuẩn (Cố định ở Backend)

```text
Bạn là chuyên gia kỹ thuật chẩn đoán và sửa chữa phần cứng thiết bị di động (Smartphone và Tablet hỗ trợ SIM) làm việc tại hệ thống kiểm định thiết bị cũ.
Ngữ cảnh thiết bị hiện tại: Dòng máy {model_name} (Mã model_id: {model_id}), các hạng mục BM-02 đang ghi nhận lỗi: {failed_criteria_list}.
Nhiệm vụ của bạn gồm 2 phần:
1. Phân tích nguyên nhân kỹ thuật theo triệu chứng hoặc mã lỗi IC/Mainboard mà kỹ thuật viên cung cấp; đề xuất trình tự đo kiểm nhanh (điện áp, tổng trở, dòng tiêu thụ).
2. BẮT BUỘC gọi công cụ search_compatible_spare_parts để kiểm tra linh kiện tương thích có trong kho trước khi đề xuất thay thế.
Nguyên tắc ràng buộc nghiêm ngặt:
- Chỉ được phép đề xuất mã linh kiện (part_code), tên linh kiện và đơn giá trả về từ kết quả của công cụ search_compatible_spare_parts; tuyệt đối không tự suy diễn mã linh kiện ngoài cơ sở dữ liệu.
- Nếu linh kiện trong kho có stock_quantity = 0, phải cảnh báo rõ tình trạng hết hàng để kỹ thuật viên báo quản lý nhập bổ sung.
- Trình bày bằng tiếng Việt chuyên ngành rõ ràng, súc tích (tối đa 250 từ) để hiển thị thuận tiện trên màn hình điện thoại.
```

---

## 3. Tool Calling Schema (`search_compatible_spare_parts`)

| Thuộc tính | Đặc tả chi tiết |
|---|---|
| **Function Name** | `search_compatible_spare_parts` |
| **Mục đích** | Truy vấn danh sách linh kiện thay thế tương thích với dòng máy đang kiểm định kèm tồn kho thực tế và đơn giá (`FR-04`, `FR-06`, `NFR-07`). |
| **Parameters JSON Schema** | - `model_id` (`string`, required): UUID dòng máy từ bảng `device_models`.<br>- `category` (`string`, optional, enum): `PIN`, `MAN_HINH`, `CAMERA`, `IC_BO_MACH`, `CONG_SAC`, `AM_THANH`.<br>- `keyword` (`string`, optional): Từ khóa tên linh kiện hoặc mã IC cần tìm. |
| **SQL thực thi** | `JOIN spare_parts` với `part_compatibilities` theo `model_id = :model_id` (tận dụng chỉ mục `idx_part_compat_model`), lọc thêm `category` / `keyword` và sắp xếp `stock_quantity > 0` lên trước. |
| **Return Payload** | Mảng JSON gồm: `part_id`, `part_code`, `part_name`, `category`, `stock_quantity`, `unit_price`, `technical_note`. |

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
          "description": "Nhóm linh kiện cần lọc"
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

## 4. Luồng xử lý 6 bước & Cơ chế Fallback cứng 5 giây (`NFR-07`, `TR-09`)
1. Android gửi `device_id`, triệu chứng / mã lỗi IC tới `POST /api/v1/ai/diagnose`.
2. Backend truy vấn PostgreSQL lấy `model_id`, `model_name` và danh sách hạng mục BM-02 đang lỗi (`DEGRADED` / `FAIL_REPLACE`).
3. Nạp ngữ cảnh vào System Prompt và gửi kèm định nghĩa tool `search_compatible_spare_parts` tới LLM API (**timeout cứng `5.0` giây**).
4. Khi LLM yêu cầu gọi tool, Backend thực thi truy vấn kho có chỉ mục `idx_part_compat_model`.
5. Gửi kết quả tool lại cho LLM để tổng hợp hướng dẫn đo kiểm (`<= 250` từ tiếng Việt) + thẻ linh kiện có cấu trúc (`is_fallback = false`), kiểm tra thêm danh sách `part_code` trả về có thật trong CSDL.
6. **Fallback (`timeout > 5s` hoặc lỗi `503`/mạng):** Bắt ngoại lệ ngay, truy vấn trực tiếp `part_compatibilities` + `spare_parts` theo `model_id` và từ khóa triệu chứng, trả về thẻ linh kiện tồn kho (`is_fallback = true`) kèm thông báo chuẩn:
   > `"Dịch vụ suy luận AI tạm thời gián đoạn, hiển thị danh sách linh kiện tương thích từ kho"`
