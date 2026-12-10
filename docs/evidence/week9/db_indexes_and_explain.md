# Minh chứng CSDL PostgreSQL — 14 Bảng, Chỉ mục & `EXPLAIN ANALYZE` (Mục 4.2.1)

- **Thời điểm thu thập (UTC):** `2026-12-10T01:13:58.160213+00:00`
- **Phiên bản CSDL:** `PostgreSQL 15.20 on x86_64-pc-linux-musl, compiled by gcc (Alpine 15.2.0) 15.2.0, 64-bit`
- **Tổng chỉ mục (`pg_indexes`):** `37` chỉ mục (gồm `13` chỉ mục tối ưu nghiệp vụ & Partial Unique)
- **Triggers bất biến (`BR-04`):** `3` triggers bảo vệ 3 bảng

## 1. Quy mô dữ liệu thực tế trên 14 bảng chuẩn 3NF (`PI 4.2`)

| STT | Tên bảng | Số bản ghi thực tế |
|---:|---|---:|
| 1 | `users` | **12** |
| 2 | `customers` | **122** |
| 3 | `device_models` | **12** |
| 4 | `devices` | **169** |
| 5 | `device_images` | **731** |
| 6 | `inspection_criteria` | **25** |
| 7 | `inspection_records` | **258** |
| 8 | `inspection_details` | **6,450** |
| 9 | `spare_parts` | **57** |
| 10 | `part_compatibilities` | **120** |
| 11 | `replacement_history` | **63** |
| 12 | `sales_invoices` | **66** |
| 13 | `warranty_tickets` | **68** |
| 14 | `audit_logs` | **1,061** |

## 2. Danh mục chỉ mục tối ưu nghiệp vụ (`pg_indexes` — Bảng 3.6)

| Bảng | Tên chỉ mục | Mục đích tối ưu |
|---|---|---|
| `devices` | `devices_qr_code_key` | BR-06 Tra cứu O(log n) token QR 64 ký tự công khai |
| `devices` | `idx_devices_imei1` | Tra cứu nhanh thiết bị theo IMEI 1 |
| `devices` | `idx_devices_imei2` | Tra cứu nhanh thiết bị theo IMEI 2 |
| `devices` | `idx_devices_serial` | Tìm kiếm thiết bị theo Serial Number |
| `devices` | `idx_devices_status_created` | Lọc 9 trạng thái vòng đời & sắp xếp mới nhất |
| `devices` | `uq_devices_active_imei1` | BR-01 Partial Unique IMEI 1 đang xử lý |
| `devices` | `uq_devices_active_imei2` | BR-01 Partial Unique IMEI 2 đang xử lý |
| `inspection_records` | `idx_inspections_device_locked` | Lấy nhanh phiếu kiểm định đã khóa (DPP/QR) |
| `inspection_records` | `uq_inspection_records_client_offline_id` | TR-03 Chống trùng đồng bộ bản nháp Room DB |
| `part_compatibilities` | `idx_part_compat_model` | AI Chatbot Function Calling tra linh kiện tương thích |
| `replacement_history` | `idx_replacement_device` | Truy xuất lịch sử thay thế linh kiện theo máy |
| `spare_parts` | `idx_spare_parts_low_stock` | Partial Index cảnh báo linh kiện sắp hết/hết hàng |
| `warranty_tickets` | `idx_warranty_open_unique` | TR-08 Partial Unique chặn mở trùng phiếu bảo hành |

## 3. Ba PostgreSQL Triggers khóa bất biến (`BR-04`)

| Bảng | Tên Trigger |
|---|---|
| `inspection_details` | `trg_lock_inspection_details` |
| `inspection_records` | `trg_lock_inspection_records` |
| `replacement_history` | `trg_lock_replacement_history` |

## 4. Kết quả `EXPLAIN (ANALYZE, BUFFERS)` 6 truy vấn cốt lõi

| Truy vấn | Chỉ mục mục tiêu | Dùng Index | Planning | Execution |
|---|---|:---:|---:|---:|
| Q1 — Tra cứu QR công khai (BR-06) | `devices_qr_code_key` | **PASS** | `0.085 ms` | **`0.04 ms`** |
| Q2 — Tra cứu thiết bị theo IMEI 1 (BR-01) | `idx_devices_imei1` | **PASS** | `0.045 ms` | **`0.064 ms`** |
| Q3 — Lọc danh sách theo trạng thái vòng đời (BR-02) | `idx_devices_status_created` | **PASS** | `0.125 ms` | **`0.122 ms`** |
| Q4 — Lấy phiếu kiểm định khóa mới nhất (DPP) | `idx_inspections_device_locked` | **PASS** | `0.18 ms` | **`0.034 ms`** |
| Q5 — AI Function Calling tra linh kiện tương thích | `idx_part_compat_model` | **PASS** | `0.401 ms` | **`0.185 ms`** |
| Q6 — Cảnh báo linh kiện tồn kho thấp (Partial Index) | `idx_spare_parts_low_stock` | **PASS** | `0.076 ms` | **`0.07 ms`** |

### Q1 — Tra cứu QR công khai (BR-06)

```sql
SELECT device_id, receipt_code, status FROM devices WHERE qr_code = :qr_code
```

```text
Index Scan using devices_qr_code_key on devices  (cost=0.27..8.29 rows=1 width=62) (actual time=0.020..0.020 rows=1 loops=1)
  Index Cond: ((qr_code)::text = '1a21b262e02d196d14bdcacf9259ffa9484b267637ca5130908b86a2a960fcc3'::text)
  Buffers: shared hit=3
Planning Time: 0.054 ms
Execution Time: 0.041 ms
```

### Q2 — Tra cứu thiết bị theo IMEI 1 (BR-01)

```sql
SELECT device_id, receipt_code, status FROM devices WHERE imei_1 = :imei
```

```text
Bitmap Heap Scan on devices  (cost=4.16..9.50 rows=2 width=62) (actual time=0.006..0.007 rows=2 loops=1)
  Recheck Cond: ((imei_1)::text = '353912345678901'::text)
  Heap Blocks: exact=1
  Buffers: shared hit=2
  ->  Bitmap Index Scan on idx_devices_imei1  (cost=0.00..4.16 rows=2 width=0) (actual time=0.004..0.004 rows=2 loops=1)
        Index Cond: ((imei_1)::text = '353912345678901'::text)
        Buffers: shared hit=1
Planning Time: 0.030 ms
Execution Time: 0.034 ms
```

### Q3 — Lọc danh sách theo trạng thái vòng đời (BR-02)

```sql
SELECT device_id, receipt_code, created_at FROM devices WHERE status = 'READY_FOR_SALE' ORDER BY created_at DESC LIMIT 20
```

```text
Limit  (cost=14.98..15.03 rows=20 width=59) (actual time=0.035..0.037 rows=20 loops=1)
  Buffers: shared hit=5
  ->  Sort  (cost=14.98..15.03 rows=20 width=59) (actual time=0.035..0.036 rows=20 loops=1)
        Sort Key: created_at DESC
        Sort Method: quicksort  Memory: 27kB
        Buffers: shared hit=5
        ->  Bitmap Heap Scan on devices  (cost=4.30..14.55 rows=20 width=59) (actual time=0.017..0.023 rows=20 loops=1)
              Recheck Cond: ((status)::text = 'READY_FOR_SALE'::text)
              Heap Blocks: exact=4
              Buffers: shared hit=5
              ->  Bitmap Index Scan on idx_devices_status_created  (cost=0.00..4.29 rows=20 width=0) (actual time=0.014..0.014 rows=20 loops=1)
                    Index Cond: ((status)::text = 'READY_FOR_SALE'::text)
                    Buffers: shared hit=1
Planning Time: 0.068 ms
Execution Time: 0.075 ms
```

### Q4 — Lấy phiếu kiểm định khóa mới nhất (DPP)

```sql
SELECT record_id, overall_score, overall_grade FROM inspection_records WHERE device_id = :dev_id AND is_locked = TRUE ORDER BY created_at DESC LIMIT 1
```

```text
Limit  (cost=0.27..8.29 rows=1 width=51) (actual time=0.019..0.019 rows=1 loops=1)
  Buffers: shared hit=3
  ->  Index Scan using idx_inspections_device_locked on inspection_records  (cost=0.27..8.29 rows=1 width=51) (actual time=0.018..0.018 rows=1 loops=1)
        Index Cond: (((device_id)::text = '1812a55e-12c8-417e-a907-8bdd20d8cb18'::text) AND (is_locked = true))
        Buffers: shared hit=3
Planning Time: 0.054 ms
Execution Time: 0.033 ms
```

### Q5 — AI Function Calling tra linh kiện tương thích

```sql
SELECT sp.part_id, sp.part_code, sp.stock_quantity FROM part_compatibilities pc JOIN spare_parts sp ON sp.part_id = pc.part_id WHERE pc.model_id = :model_id ORDER BY (sp.stock_quantity > 0) DESC, sp.stock_quantity DESC
```

```text
Sort  (cost=25.76..25.80 rows=13 width=39) (actual time=0.060..0.061 rows=13 loops=1)
  Sort Key: ((sp.stock_quantity > 0)) DESC, sp.stock_quantity DESC
  Sort Method: quicksort  Memory: 26kB
  Buffers: shared hit=31
  ->  Nested Loop  (cost=4.39..25.52 rows=13 width=39) (actual time=0.026..0.048 rows=13 loops=1)
        Buffers: shared hit=31
        ->  Bitmap Heap Scan on part_compatibilities pc  (cost=4.24..8.41 rows=13 width=20) (actual time=0.015..0.018 rows=13 loops=1)
              Recheck Cond: ((model_id)::text = 'mdl-apple-ip14pro-256'::text)
              Heap Blocks: exact=4
              Buffers: shared hit=5
              ->  Bitmap Index Scan on idx_part_compat_model  (cost=0.00..4.24 rows=13 width=0) (actual time=0.012..0.013 rows=13 loops=1)
                    Index Cond: ((model_id)::text = 'mdl-apple-ip14pro-256'::text)
                    Buffers: shared hit=1
        ->  Memoize  (cost=0.15..1.40 rows=1 width=38) (actual time=0.002..0.002 rows=1 loops=13)
              Cache Key: pc.part_id
              Cache Mode: logical
              Hits: 0  Misses: 13  Evictions: 0  Overflows: 0  Memory Usage: 2kB
              Buffers: shared hit=26
              ->  Index Scan using spare_parts_pkey on spare_parts sp  (cost=0.14..1.39 rows=1 width=38) (actual time=0.001..0.001 rows=1 loops=13)
                    Index Cond: ((part_id)::text = (pc.part_id)::text)
                    Buffers: shared hit=26
Planning:
  Buffers: shared hit=8
Planning Time: 0.181 ms
Execution Time: 0.129 ms
```

### Q6 — Cảnh báo linh kiện tồn kho thấp (Partial Index)

```sql
SELECT part_id, part_code, stock_quantity, min_stock_threshold FROM spare_parts WHERE stock_quantity <= min_stock_threshold ORDER BY stock_quantity ASC
```

```text
Sort  (cost=10.87..10.92 rows=19 width=42) (actual time=0.035..0.036 rows=17 loops=1)
  Sort Key: stock_quantity
  Sort Method: quicksort  Memory: 26kB
  Buffers: shared hit=3
  ->  Bitmap Heap Scan on spare_parts  (cost=8.23..10.46 rows=19 width=42) (actual time=0.022..0.024 rows=17 loops=1)
        Recheck Cond: (stock_quantity <= min_stock_threshold)
        Heap Blocks: exact=2
        Buffers: shared hit=3
        ->  Bitmap Index Scan on idx_spare_parts_low_stock  (cost=0.00..8.22 rows=19 width=0) (actual time=0.018..0.018 rows=29 loops=1)
              Buffers: shared hit=1
Planning Time: 0.043 ms
Execution Time: 0.076 ms
```
