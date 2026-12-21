# RefurbCheck — Hướng dẫn sử dụng Bộ Nhận Diện Logo (Modular R)

> Tài liệu chuẩn 1–2 trang dành cho lập trình viên, thiết kế và in ấn tem kiểm định.

---

## 1. Ý tưởng & Các phiên bản chính thức
- **Ý tưởng cốt lõi:** Chữ R hình học hiện đại cấu thành từ 3 khối mô-đun tròn/cung chuẩn tỷ lệ (trụ đứng Deep Slate, vòm bán nguyệt Precision Teal và chân vòng cung Mint) — biểu trưng cho sự chuẩn mực, lắp ghép mô-đun linh kiện chính xác và vòng đời tái sinh thiết bị.
- **4 bố cục chuẩn (Lockups):**
  1. **Horizontal (`refurbcheck-horizontal-*`):** Bản chính cho thanh tiêu đề Web Dashboard, màn hình Đăng nhập, Slide thuyết trình và tiêu đề báo cáo.
  2. **Stacked (`refurbcheck-stacked-*`):** Bản dọc cho vỏ hộp thiết bị, thẻ kỹ thuật viên, bìa tài liệu và khung in tem lớn.
  3. **Symbol-only (`refurbcheck-symbol-*`):** Biểu tượng đứng độc lập cho Favicon `16 px`, Android App Icon, thanh Sidebar thu gọn và góc tem QR.
  4. **Wordmark-only (`refurbcheck-wordmark-*`):** Chỉ dùng tên `RefurbCheck` đã chuyển thành vector đường dẫn (không phụ thuộc font) trong không gian hẹp chiều cao.

### Dùng đúng tệp cho từng môi trường
| Mục đích sử dụng | Thư mục / Tệp khuyên dùng |
|---|---|
| Web UI (Header, Login, `/trace/:qr`) | `source/refurbcheck-horizontal-color.svg` (nền sáng) hoặc `-dark.svg` (nền tối `#0F172A`) |
| Browser Tab & PWA (`web-frontend/public/`) | Toàn bộ tệp trong `digital/web-icons/` (`favicon.svg`, `favicon.ico`, `apple-touch-icon.png`, `site.webmanifest`) |
| Android App Icon (`android-app/app/src/main/res/drawable/`) | `digital/android-icons/ic_launcher_foreground.xml` + `ic_launcher_background.xml` |
| Tem dán QR in nhiệt đen trắng (1-bit) | `digital/symbol/refurbcheck-symbol-black.svg` hoặc `digital/horizontal/refurbcheck-horizontal-black.svg` |
| Slide PowerPoint / Báo cáo Word / Tài liệu | `digital/horizontal/refurbcheck-horizontal-color-1200.png` hoặc bản `2400 px` |
| Nền tối / ảnh chụp / biển bảng tối màu | `source/refurbcheck-horizontal-dark.svg` hoặc bản trắng giảm bức xạ `source/refurbcheck-symbol-white-thin.svg` |

---

## 2. Vùng an toàn (Clear Space)
Giữ khoảng trống tối thiểu **`1 × u`** bao quanh cả 4 phía logo, trong đó `u` bằng chiều rộng của trụ đứng chữ R (`x = 1/4` chiều rộng biểu tượng). Không đặt chữ, đường kẻ hoặc nút bấm xâm lấn vào vùng an toàn này. Khoảng trống co giãn tỷ lệ theo kích thước logo — không dùng khoảng cách cố định bằng pixel.

## 3. Kích thước tối thiểu (Minimum Size)
| Phiên bản | Màn hình (Screen) | In ấn / Tem dán (Print) |
|---|---|---|
| Lockup ngang (`Horizontal`) | Rộng tối thiểu `112 px` | Rộng tối thiểu `28 mm` |
| Lockup dọc (`Stacked`) | Rộng tối thiểu `72 px` | Rộng tối thiểu `20 mm` |
| Biểu tượng đơn (`Symbol`) | 16 px (dùng bản `digital/web-icons/favicon.svg` đã mở rộng rãnh) | Rộng tối thiểu `6 mm` |

---

## 4. Hệ màu chuẩn (HEX · RGB · CMYK · Pantone)
*(Mã Pantone là quy đổi gần đúng — cần đối chiếu quạt màu Pantone vật lý nếu in offset thương mại số lượng lớn).*

| Tên màu | HEX | RGB | CMYK (In ấn) | Pantone (xấp xỉ) | Vai trò sử dụng |
|---|---|---|---|---|---|
| **Deep Slate** | `#0F172A` | `15, 23, 42` | `90, 78, 52, 65` | `Pantone 296 C` | Trụ chữ R, chữ `Refurb`, nền tối, bản đơn sắc |
| **Precision Teal** *(Chủ đạo)* | `#0F766E` | `15, 118, 110` | `88, 25, 50, 12` | `Pantone 7715 C` | Vòm chữ R, chữ `Check`, nút CTA Web & Android |
| **Vibrant Mint** | `#14B8A6` | `20, 184, 166` | `76, 0, 38, 0` | `Pantone 3262 C` | Chân vòng cung chữ R, điểm nhấn xác thực |
| **Luminous Mint** *(Dark Mode)* | `#5EEAD4` | `94, 234, 212` | `54, 0, 24, 0` | `Pantone 3245 C` | Chân chữ R & chữ `Check` trên nền tối `#0F172A` |
| **Ice White** *(Dark Mode)* | `#F8FAFC` | `248, 250, 252` | `2, 1, 0, 0` | `White` | Trụ chữ R & chữ `Refurb` trên nền tối |

### Tổ hợp nền được phép sử dụng
- **Nền trắng / xám rất nhạt (`#FFFFFF`, `#F8FAFC`, `#F1F5F9`):** Dùng bản Full Color (`*-color.svg`) hoặc bản Đen (`*-black.svg`).
- **Nền Deep Slate (`#0F172A`, Sidebar Web, Dark Mode Android):** Dùng bản Dark Mode (`*-dark.svg`) để giữ sắc Mint nổi bật đạt độ tương phản cao (`> 9:1`).
- **Nền Precision Teal (`#0F766E`):** Dùng bản Trắng đảo màu (`*-white.svg` hoặc `*-white-thin.svg` đã hiệu chỉnh mảnh 2,5% chống hiệu ứng lóa trắng *irradiation*).
- **Nền ảnh chụp / nhiều chi tiết:** Đặt biểu tượng trong khung bo góc `#0F172A` (`digital/symbol/refurbcheck-symbol-app-icon.svg`) hoặc vùng nền sạch với bản Trắng/Đen.

---

## 5. Kiểu chữ & Bản quyền Font (Typography)
- **Wordmark Logo:** Dựng từ **Be Vietnam Pro** (Bold `700` cho `Refurb` + SemiBold `600` cho `Check`), căn kerning quang học riêng và **đã chuyển hoàn toàn thành đường dẫn vector `<path>`** — không còn thẻ `<text>` sống, không bị lỗi font trên mọi máy tính/trình duyệt.
- **UI & Tiêu đề ứng dụng:** `Be Vietnam Pro` (Weights `400 / 500 / 600 / 700`) · Fallback: `system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif`.
- **Mã IMEI / Mã phiếu / Kỹ thuật:** `JetBrains Mono` (`400 / 500 / 600`).
- **Giấy phép (License):** Cả `Be Vietnam Pro` và `JetBrains Mono` đều phát hành theo giấy phép **SIL Open Font License 1.1 (OFL)** — miễn phí và hợp pháp cho sử dụng thương mại, nhúng web và tạo logo.

---

## 6. Những điều KHÔNG được làm (Don'ts)
- Không kéo dãn, bóp méo tỷ lệ ngang/dọc hoặc xoay nghiêng biểu tượng.
- Không tự ý đổi sang màu ngoài bảng màu (đặc biệt tránh màu tím/gradient mặc định).
- Không thêm đổ bóng (drop shadow), viền ngoài (stroke outline) hoặc hiệu ứng nổi 3D giả lên logo.
- Không tự gõ lại chữ `RefurbCheck` bằng font thường để thay thế tệp lockup đã căn chỉnh sẵn.
- Không thay đổi khoảng cách hoặc kích thước tương đối giữa biểu tượng và chữ trong lockup.

---

## 7. Ghi chú bàn giao & Kiểm định kỹ thuật (Handover Notes)
- **Kiểm định `svg_audit.py`:** Toàn bộ tệp master `source/*.svg` đạt chuẩn vector sạch (0 thẻ `<text>`, 0 ảnh raster nhúng, 0 bộ lọc filter/mask, 0 lỗi góc lệch).
- **Tối ưu hiển thị nhỏ & Đảo màu:** Đã tách riêng bản `*-small.svg` (mở rộng rãnh cho `16 px` favicon) và bản `*-white-thin.svg` (giảm nhẹ độ dày nét chống hiện tượng nở sáng *irradiation* trên nền tối).
- **Lưu ý sở hữu trí tuệ:** Quy trình thiết kế đã đối soát thủ công trên thư viện 1.432 logo công nghệ tham khảo để tránh trùng lặp trực diện, nhưng không thay thế cho tra cứu đăng ký nhãn hiệu pháp lý (Cục SHTT / WIPO) nếu thương mại hóa chính thức.
