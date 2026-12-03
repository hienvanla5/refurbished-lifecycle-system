# Báo cáo Thử nghiệm Sớm LLM Function Calling (`AI-003` Spike — Tuần 4)

> Thực thi bằng [llm_spike.py](../../backend/scripts/llm_spike.py) và bộ kiểm thử [test_ai_003_llm_spike.py](../../backend/tests/test_ai_003_llm_spike.py) dựa trên dữ liệu PostgreSQL đã seed ở `BE-017` (`5` dòng máy, `20` linh kiện, `32` ánh xạ tương thích).

---

## 1. Mục tiêu & Phạm vi Spike (`NFR-07`, `RDL-04-US-001`)
- Kiểm tra khả năng kết nối mạng thực tế từ Việt Nam tới **Google Gemini API** và **OpenAI API**.
- Kiểm chứng vòng lặp Function Calling (`search_compatible_spare_parts`) 2 lượt nằm dưới ngưỡng timeout cứng **`5.0` giây** (`LLM_TIMEOUT_SECONDS = 5.0`), tuân thủ System Prompt **<= 250 từ**, chống bịa `part_code` và cảnh báo rõ `stock_quantity = 0`.
- Kiểm chứng nhánh **Fallback truy vấn PostgreSQL trực tiếp** (`idx_part_compat_model`) khi LLM hết quota (`HTTP 429`), gián đoạn (`HTTP 503`) hoặc vượt `5.0s`.

---

## 2. Kết quả đo độ trễ mạng từ Việt Nam (DNS + TLS + HTTP)

| Provider | Endpoint kiểm tra | Reachable | DNS (ms) | TLS (ms) | HTTP Code (no key) | Tổng RTT (ms) |
|---|---|---|---:|---:|---:|---:|
| Google Gemini | `https://generativelanguage.googleapis.com/v1beta/models` | Có | `15.73–79.08` | `174.42–226.70` | `403` | `420.84–549.13` |
| OpenAI | `https://api.openai.com/v1/models` | Có | `27.41–31.48` | `151.87–190.72` | `401` | `478.68–571.82` |

> **Nhận xét vận chuyển:** Một lượt HTTPS đơn lẻ từ Việt Nam mất ~`420–570 ms` gồm DNS/TLS. Do đó, vòng lặp Function Calling 2 lượt **cần dùng kết nối HTTP keep-alive** giữa lượt 1 và lượt 2 để tiết kiệm ~`170–225 ms` TLS handshake lặp lại.

---

## 3. Chính sách Gói Miễn phí & Khảo sát Model Gemini khả dụng

### 3.1. Phân nhóm Model trên Gemini API (Đối chiếu tài liệu gói Miễn phí / Trả phí)
- **Gói miễn phí (không cần thẻ thanh toán):**
  - **Dòng Gemini Flash:** Các bản `Gemini 3.8 Flash`, `Gemini 3.6 Flash` và một số bản Flash nhẹ hơn tùy cấu hình dự án (`gemini-3.5-flash`, `gemini-3-flash-preview`, `gemini-flash-latest` hiện diện trong danh sách `/v1beta/models` của key).
  - **Dòng Flash-Lite:** Các bản tối ưu chi phí và tốc độ như **`3.5 Flash-Lite`** (`gemini-3.5-flash-lite`) và **`3.1 Flash-Lite`** (`gemini-3.1-flash-lite`).
  - **Dòng Gemma:** Các model mở **`Gemma 4`** (`gemma-4-26b-a4b-it`, `gemma-4-31b-it`).
  - **Âm thanh và Embedding:** Các model xử lý âm thanh (`tts` / audio) và tạo vector embedding (`gemini-embedding-001`).
- **Chỉ dành cho gói trả phí:** `Gemini 4 Argon` (`gemini-4-argon`) cùng các model tạo hình ảnh (`image`) và video.

### 3.2. Kết quả đo thực tế các Model Free-Tier từ Việt Nam (`GEMINI_API_KEY` trong `backend/.env`)

| Model ID | Trạng thái | Độ trễ đo được (1 lượt / ghi chú) | Đánh giá cho ngưỡng `< 5.0s` |
|---|---|---|---|
| `gemini-2.5-flash` / `gemini-2.5-flash-lite` | `HTTP 404` | — | Ngừng cấp cho key mới (API yêu cầu chuyển sang `gemini-3.5-flash-lite`) |
| `gemini-3.8-flash` | `HTTP 503` *(hoặc `400` nếu bật `thinkingLevel=minimal`)* | `2,661 ms` (`503` high demand) | Không ổn định giờ cao điểm; **không hỗ trợ** `thinkingLevel: "minimal"` |
| `gemini-3.6-flash` | `HTTP 503` | `601–1,826 ms` (`503` high demand) | Gói miễn phí đang gặp quá tải tạm thời (`high demand`) |
| `gemini-3.5-flash` | `Timeout > 10s` | `> 10,111 ms` | Quá chậm cho ràng buộc `5.0s` |
| `gemini-3-flash-preview` | `HTTP 200` | `5,641 ms` | Vượt ngưỡng `5.0s` |
| `gemini-3.1-flash-lite` | `HTTP 200` (1 từ) / `Timeout` (tool calling) | `1,071 ms` (1 từ) / `> 5,000 ms` (2 lượt) | Không ổn định dưới `5.0s` cho 2 lượt |
| **`gemini-3.5-flash-lite`** (`thinkingLevel: minimal` / `None`) | **`HTTP 200`** | **`763–1,909 ms` (1 lượt)** | **Đạt chuẩn `< 5.0s` ổn định nhất** (`thinkingBudget: 0` trả `400`; dùng `thinkingLevel: "minimal"`) |

---

## 4. Kết quả End-to-End Function Calling & Fallback (`gemini-3.5-flash-lite`)

| Kịch bản kiểm thử | Trạng thái | Tổng thời gian | Tool calls | Prompt / Reply (từ) | Hallucination | Kết quả kho & Ghi chú |
|---|---|---:|---:|---:|---:|---|
| **Kịch bản 1 (sau tối ưu `ANY→NONE` + `260` tokens):** `iPhone 14 Pro 256GB` (`CK08, CK10`, ăn dòng chờ `0.12A`) | `ok` (`HTTP 200`) | **`3,882.17 ms`** *(trước tối ưu: `4,191–5,006 ms`)* | `2` | `116 / 107` *(<= 250)* | `0` mã bịa | Trả `BAT-IP14P-01` (`12` cái, `1,250,000đ`) & `CHG-IP14P-01` (`15` cái, `550,000đ`), `1,025` tokens (`219` output) |
| **Kịch bản 2 (sau tối ưu `ANY→NONE` + `260` tokens):** `iPhone 15 Pro Max 256GB` (`CK04, CK05`, màn hình sọc) | `ok` (`HTTP 200`) | **`2,702.77 ms`** *(trước tối ưu: `4,128–5,018 ms`)* | `1` | `119 / 116` *(<= 250)* | `0` mã bịa | Trả `SCR-IP15PM-01` (`8,500,000đ`) kèm cảnh báo rõ **HẾT HÀNG**, `771` tokens (`177` output) |
| **Biến động giờ cao điểm API miễn phí** (quan sát thực tế) | `http_error_503` / `timeout_fallback` | `3,427.64–5,018.60 ms` | Fallback `1` | `148 / 37` | `0` | Tự động chuyển sang Fallback PostgreSQL và vẫn trả đúng `SCR-IP15PM-01` (`stock_quantity = 0`) |
| **Diễn tập Fallback 5s thuần PostgreSQL** (`idx_part_compat_model`) | `fallback_db` | **`2.71–5.97 ms`** | `1` | `116 / 57` | `0` | Luôn ổn định `< 10 ms` khi LLM quá `5.0s`, trả `429` hoặc `503` |

*(Ghi chú: `OPENAI_API_KEY` chưa được nạp khóa thực tế ở Tuần 4 nên nhánh OpenAI được kiểm chứng qua kiểm thử giả lập 2 lượt + `HTTP 429` + timeout trong Pytest và đo kết nối endpoint `api.openai.com` ở bảng mục 2.)*

---

## 5. Quyết định Kỹ thuật cho Giai đoạn Tuần 6 (`AI-004`–`AI-010`)
1. **Provider chính:** Chọn **Google Gemini (`LLM_PROVIDER=gemini`, `LLM_MODEL=gemini-3.5-flash-lite`)** cho giai đoạn phát triển/demo nhờ gói miễn phí khả dụng, tiếng Việt kỹ thuật tốt và tổng thời gian Function Calling ổn định dưới ngưỡng `5.0s` (`~2.70–3.88s` sau tối ưu) khi áp dụng đồng thời 3 kỹ thuật: `thinkingConfig: {"thinkingLevel": "minimal"}`, HTTP keep-alive, và ép luồng **`ANY` (lượt 1) -> `NONE` (lượt 2)** cùng output cô đọng `70–110` từ (`maxOutputTokens: 260`). Giữ cấu hình linh hoạt cho **OpenAI (`gpt-4o-mini`)** qua `.env` nếu chuyển đổi khi triển khai thực tế.
2. **Ràng buộc System Prompt:** Giữ System Prompt nền gọn ở `116–119` từ để ngay cả khi thiết bị lỗi nhiều hạng mục `BM-02` vẫn luôn an toàn dưới giới hạn `250` từ, đồng thời giữ câu trả lời cô đọng tránh trễ sinh token ở lượt 2.
3. **Bắt buộc giữ Fallback cứng 5.0s (`NFR-07`, `TR-09`):** Thực tế đã ghi nhận có lượt gói miễn phí trả `HTTP 503` hoặc chạm `5.0s` vào giờ cao điểm trước khi tối ưu. Lớp `AIAssistantService` ở Tuần 6 bắt buộc giữ deadline tổng `<= 5.0s` cho cả 2 lượt gọi LLM và fallback tức thì (`~3–6 ms`) sang `part_compatibilities` + `spare_parts`, đồng thời kiểm tra chống bịa `part_code`.
4. **Bảo mật (`RDL-04-US-001-TC-02`):** Đã quét `android-app/`, xác nhận không có API Key hay URL LLM nào nằm trên ứng dụng di động; mọi khóa chỉ nằm tại `backend/.env` (được `.gitignore` và `backend/.dockerignore` chặn).
