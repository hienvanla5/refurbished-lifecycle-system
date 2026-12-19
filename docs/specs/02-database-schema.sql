-- ============================================================================
-- Refurbished Device Lifecycle & Inspection System — PostgreSQL 15 Schema (3NF)
-- Nguồn: Báo cáo ĐATN Mục 3.2.3 & 3.2.4 + Alembic Migrations 0001/0002
-- (14 bảng 3NF, client_offline_id TR-03, suggested_part_id, Partial Unique
-- Index IMEI BR-01, và 3 Trigger khóa bất biến BR-04)
-- ============================================================================

-- 1. Bảng Tài khoản nhân sự & Phân quyền RBAC (FR-01, FR-14)
CREATE TABLE users (
    user_id VARCHAR(36) PRIMARY KEY,
    username VARCHAR(50) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(100) NOT NULL,
    role VARCHAR(20) NOT NULL CHECK (role IN ('ADMIN', 'TECHNICIAN', 'SALESPERSON')),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 2. Bảng Khách hàng: Người bán & Người mua (UC01, UC04, BR-06)
CREATE TABLE customers (
    customer_id VARCHAR(36) PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    phone_number VARCHAR(15) NOT NULL,
    cccd_number VARCHAR(20),
    customer_type VARCHAR(20) NOT NULL CHECK (customer_type IN ('SELLER', 'BUYER', 'BOTH')),
    address TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 3. Bảng Danh mục Hãng/Dòng máy & Giá tham chiếu thị trường (FR-13, BR-03)
CREATE TABLE device_models (
    model_id VARCHAR(36) PRIMARY KEY,
    device_type VARCHAR(20) NOT NULL CHECK (device_type IN ('SMARTPHONE', 'TABLET_SIM')),
    brand VARCHAR(50) NOT NULL,
    model_name VARCHAR(100) NOT NULL,
    storage_capacity VARCHAR(20) NOT NULL,
    base_market_price DECIMAL(12, 2) NOT NULL CHECK (base_market_price >= 0),
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (brand, model_name, storage_capacity)
);

-- 4. Bảng Thiết bị điện tử cũ (UC01-UC05, BR-01, BR-02, BR-06)
-- Ghi chú đồng bộ BR-01: bỏ UNIQUE trực tiếp trên imei_1/imei_2, thay bằng Partial Unique Index bên dưới
CREATE TABLE devices (
    device_id VARCHAR(36) PRIMARY KEY,
    receipt_code VARCHAR(30) UNIQUE NOT NULL,
    model_id VARCHAR(36) NOT NULL REFERENCES device_models(model_id) ON DELETE RESTRICT,
    seller_id VARCHAR(36) NOT NULL REFERENCES customers(customer_id) ON DELETE RESTRICT,
    received_by VARCHAR(36) NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    imei_1 VARCHAR(15) NOT NULL CHECK (imei_1 ~ '^[0-9]{15}$'),
    imei_2 VARCHAR(15) CHECK (imei_2 IS NULL OR imei_2 ~ '^[0-9]{15}$'),
    serial_number VARCHAR(50),
    color VARCHAR(30),
    accessories_note TEXT,
    initial_condition_note TEXT,
    qr_code VARCHAR(64) UNIQUE,
    specs_json JSONB,
    status VARCHAR(30) NOT NULL DEFAULT 'PENDING_INSPECTION' CHECK (status IN (
        'PENDING_INSPECTION', 'INSPECTING', 'RETURNED_TO_SELLER',
        'WAITING_APPROVAL', 'REFURBISHING', 'LOCKED',
        'READY_FOR_SALE', 'SOLD', 'IN_WARRANTY'
    )),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 5. Bảng Hình ảnh thiết bị 4 góc, lỗi kiểm định & bảo hành (UC01, UC02, UC05, TR-01)
CREATE TABLE device_images (
    image_id VARCHAR(36) PRIMARY KEY,
    device_id VARCHAR(36) NOT NULL REFERENCES devices(device_id) ON DELETE RESTRICT,
    image_type VARCHAR(30) NOT NULL CHECK (image_type IN (
        'FRONT', 'BACK', 'LEFT_EDGE', 'RIGHT_EDGE', 'INSPECTION_DEFECT', 'WARRANTY_INTAKE'
    )),
    image_url TEXT NOT NULL,
    uploaded_by VARCHAR(36) NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 6. Bảng Danh mục 25 tiêu chí kiểm định chuẩn BM-02 (FR-13, BR-03)
CREATE TABLE inspection_criteria (
    criteria_id VARCHAR(10) PRIMARY KEY,
    group_name VARCHAR(50) NOT NULL,
    criteria_name VARCHAR(120) NOT NULL,
    pass_standard TEXT NOT NULL,
    min_deduction INT NOT NULL CHECK (min_deduction >= 0),
    max_deduction INT NOT NULL CHECK (max_deduction >= min_deduction),
    is_critical BOOLEAN NOT NULL DEFAULT FALSE,
    display_order INT NOT NULL
);

-- 7. Bảng Phiếu kiểm định & Định giá (UC02, UC03, BR-03, BR-04, TR-03)
-- Ghi chú đồng bộ Migration 0002: bổ sung client_offline_id UNIQUE chống đồng bộ trùng Room DB
CREATE TABLE inspection_records (
    record_id VARCHAR(36) PRIMARY KEY,
    device_id VARCHAR(36) NOT NULL REFERENCES devices(device_id) ON DELETE RESTRICT,
    technician_id VARCHAR(36) NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    approved_by VARCHAR(36) REFERENCES users(user_id) ON DELETE RESTRICT,
    client_offline_id VARCHAR(64),
    overall_score INT NOT NULL CHECK (overall_score BETWEEN 0 AND 100),
    overall_grade VARCHAR(15) NOT NULL CHECK (overall_grade IN ('A', 'B', 'C', 'REJECTED')),
    total_replacement_cost DECIMAL(12, 2) NOT NULL DEFAULT 0 CHECK (total_replacement_cost >= 0),
    suggested_price DECIMAL(12, 2) CHECK (suggested_price >= 0),
    final_retail_price DECIMAL(12, 2) CHECK (final_retail_price >= 0),
    seller_agreed BOOLEAN,
    is_locked BOOLEAN NOT NULL DEFAULT FALSE,
    locked_at TIMESTAMP,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_inspection_records_client_offline_id UNIQUE (client_offline_id)
);

-- 9. Bảng Kho linh kiện thay thế (UC03, FR-04, FR-06, BR-05)
-- (Khai báo trước inspection_details để thỏa khóa ngoại suggested_part_id)
CREATE TABLE spare_parts (
    part_id VARCHAR(36) PRIMARY KEY,
    part_code VARCHAR(40) UNIQUE NOT NULL,
    part_name VARCHAR(150) NOT NULL,
    category VARCHAR(50) NOT NULL,
    unit_price DECIMAL(12, 2) NOT NULL CHECK (unit_price >= 0),
    stock_quantity INT NOT NULL DEFAULT 0 CHECK (stock_quantity >= 0),
    min_stock_threshold INT NOT NULL DEFAULT 5 CHECK (min_stock_threshold >= 0),
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 8. Bảng Chi tiết đánh giá 25 hạng mục kiểm định (UC02, FR-03, Mục 3.3.3a)
-- Ghi chú đồng bộ: bổ sung suggested_part_id phục vụ Cổng 3 duyệt xuất kho
CREATE TABLE inspection_details (
    detail_id VARCHAR(36) PRIMARY KEY,
    record_id VARCHAR(36) NOT NULL REFERENCES inspection_records(record_id) ON DELETE RESTRICT,
    criteria_id VARCHAR(10) NOT NULL REFERENCES inspection_criteria(criteria_id) ON DELETE RESTRICT,
    result_status VARCHAR(20) NOT NULL CHECK (result_status IN ('PASS', 'DEGRADED', 'FAIL_REPLACE')),
    deducted_points INT NOT NULL DEFAULT 0 CHECK (deducted_points >= 0),
    suggested_part_id VARCHAR(36) REFERENCES spare_parts(part_id) ON DELETE RESTRICT,
    note TEXT,
    evidence_image_url TEXT,
    UNIQUE (record_id, criteria_id)
);

-- 10. Bảng Tương thích Linh kiện - Dòng máy phục vụ AI Chatbot (FR-04, FR-06)
CREATE TABLE part_compatibilities (
    compatibility_id VARCHAR(36) PRIMARY KEY,
    part_id VARCHAR(36) NOT NULL REFERENCES spare_parts(part_id) ON DELETE RESTRICT,
    model_id VARCHAR(36) NOT NULL REFERENCES device_models(model_id) ON DELETE RESTRICT,
    technical_note TEXT,
    UNIQUE (part_id, model_id)
);

-- 11. Bảng Lịch sử thay thế linh kiện gắn theo thiết bị (UC03, UC04, BR-05, TR-05)
CREATE TABLE replacement_history (
    replacement_id VARCHAR(36) PRIMARY KEY,
    device_id VARCHAR(36) NOT NULL REFERENCES devices(device_id) ON DELETE RESTRICT,
    record_id VARCHAR(36) NOT NULL REFERENCES inspection_records(record_id) ON DELETE RESTRICT,
    part_id VARCHAR(36) NOT NULL REFERENCES spare_parts(part_id) ON DELETE RESTRICT,
    criteria_id VARCHAR(10) REFERENCES inspection_criteria(criteria_id) ON DELETE RESTRICT,
    quantity INT NOT NULL DEFAULT 1 CHECK (quantity > 0),
    unit_cost_snapshot DECIMAL(12, 2) NOT NULL CHECK (unit_cost_snapshot >= 0),
    approved_by VARCHAR(36) NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    replaced_by VARCHAR(36) REFERENCES users(user_id) ON DELETE RESTRICT,
    replaced_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 12. Bảng Hóa đơn bán lẻ & Kích hoạt bảo hành điện tử (UC04, UC05, FR-10, FR-11, TR-07)
CREATE TABLE sales_invoices (
    invoice_id VARCHAR(36) PRIMARY KEY,
    invoice_code VARCHAR(30) UNIQUE NOT NULL,
    device_id VARCHAR(36) UNIQUE NOT NULL REFERENCES devices(device_id) ON DELETE RESTRICT,
    buyer_id VARCHAR(36) NOT NULL REFERENCES customers(customer_id) ON DELETE RESTRICT,
    salesperson_id VARCHAR(36) NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    sale_price DECIMAL(12, 2) NOT NULL CHECK (sale_price >= 0),
    payment_method VARCHAR(30) NOT NULL CHECK (payment_method IN ('CASH', 'BANK_TRANSFER', 'CARD')),
    warranty_months INT NOT NULL CHECK (warranty_months IN (3, 6, 12)),
    warranty_start_date DATE NOT NULL,
    warranty_end_date DATE NOT NULL CHECK (warranty_end_date >= warranty_start_date),
    sold_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 13. Bảng Phiếu tiếp nhận và xử lý bảo hành điện tử (UC05, FR-11, BR-02, TR-08)
CREATE TABLE warranty_tickets (
    ticket_id VARCHAR(36) PRIMARY KEY,
    ticket_code VARCHAR(30) UNIQUE NOT NULL,
    device_id VARCHAR(36) NOT NULL REFERENCES devices(device_id) ON DELETE RESTRICT,
    invoice_id VARCHAR(36) NOT NULL REFERENCES sales_invoices(invoice_id) ON DELETE RESTRICT,
    received_by VARCHAR(36) NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    technician_id VARCHAR(36) REFERENCES users(user_id) ON DELETE RESTRICT,
    issue_description TEXT NOT NULL,
    intake_image_url TEXT,
    ticket_status VARCHAR(20) NOT NULL DEFAULT 'RECEIVED' CHECK (ticket_status IN (
        'RECEIVED', 'DIAGNOSING', 'REPAIRING', 'COMPLETED', 'REJECTED'
    )),
    resolution_note TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    closed_at TIMESTAMP
);

-- 14. Bảng Nhật ký thao tác đối soát trách nhiệm (FR-14, BR-04, TR-10)
CREATE TABLE audit_logs (
    log_id VARCHAR(36) PRIMARY KEY,
    actor_id VARCHAR(36) NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    action VARCHAR(50) NOT NULL,
    entity_name VARCHAR(50) NOT NULL,
    entity_id VARCHAR(36) NOT NULL,
    payload_json JSONB,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- Chỉ mục (Indexes) & Partial Unique Indexes (Mục 3.2.4, Bảng 3.7, BR-01, TR-03)
-- Tổng 13 chỉ mục nghiệp vụ (11 chỉ mục tường minh bên dưới + devices_qr_code_key
-- từ qr_code UNIQUE + uq_inspection_records_client_offline_id trên inspection_records)
-- ============================================================================

-- Chặn trùng IMEI đang xử lý, vẫn cho phép thu mua lại máy đã SOLD hoặc RETURNED_TO_SELLER (BR-01)
CREATE UNIQUE INDEX uq_devices_active_imei1
    ON devices(imei_1)
    WHERE status NOT IN ('RETURNED_TO_SELLER', 'SOLD');

CREATE UNIQUE INDEX uq_devices_active_imei2
    ON devices(imei_2)
    WHERE imei_2 IS NOT NULL AND status NOT IN ('RETURNED_TO_SELLER', 'SOLD');

-- Tra cứu nhanh IMEI, Serial, lọc vòng đời, lịch sử kiểm định & thay thế
CREATE INDEX idx_devices_imei1 ON devices(imei_1);
CREATE INDEX idx_devices_imei2 ON devices(imei_2);
CREATE INDEX idx_devices_serial ON devices(serial_number);
CREATE INDEX idx_devices_status_created ON devices(status, created_at DESC);
CREATE INDEX idx_inspections_device_locked ON inspection_records(device_id, is_locked, created_at DESC);
CREATE INDEX idx_replacement_device ON replacement_history(device_id, replaced_at DESC);

-- Phục vụ AI Chatbot Function Calling và cảnh báo kho
CREATE INDEX idx_part_compat_model ON part_compatibilities(model_id, part_id);
CREATE INDEX idx_spare_parts_low_stock ON spare_parts(stock_quantity)
    WHERE stock_quantity <= min_stock_threshold;

-- Chặn mở trùng 2 phiếu bảo hành đang xử lý cho cùng một thiết bị (UC05 - E2, TR-08)
CREATE UNIQUE INDEX idx_warranty_open_unique ON warranty_tickets(device_id)
    WHERE ticket_status IN ('RECEIVED', 'DIAGNOSING', 'REPAIRING');

-- ============================================================================
-- 3 Trigger khóa bất biến phiếu kiểm định (BR-04, NFR-02)
-- ============================================================================

CREATE OR REPLACE FUNCTION prevent_locked_inspection_modification()
RETURNS TRIGGER AS $$
BEGIN
    IF OLD.is_locked = TRUE THEN
        RAISE EXCEPTION 'Phieu kiem dinh % da duoc khoa bat bien (BR-04), khong the chinh sua hoac xoa.', OLD.record_id;
    END IF;
    RETURN COALESCE(NEW, OLD);
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_lock_inspection_records
    BEFORE UPDATE OR DELETE ON inspection_records
    FOR EACH ROW EXECUTE FUNCTION prevent_locked_inspection_modification();

CREATE OR REPLACE FUNCTION prevent_locked_child_modification()
RETURNS TRIGGER AS $$
DECLARE
    v_locked BOOLEAN;
BEGIN
    SELECT is_locked INTO v_locked
    FROM inspection_records
    WHERE record_id = OLD.record_id;

    IF v_locked IS TRUE THEN
        RAISE EXCEPTION 'Phieu kiem dinh % da duoc khoa bat bien (BR-04), khong the chinh sua hoac xoa du lieu con.', OLD.record_id;
    END IF;
    RETURN COALESCE(NEW, OLD);
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_lock_inspection_details
    BEFORE UPDATE OR DELETE ON inspection_details
    FOR EACH ROW EXECUTE FUNCTION prevent_locked_child_modification();

CREATE TRIGGER trg_lock_replacement_history
    BEFORE UPDATE OR DELETE ON replacement_history
    FOR EACH ROW EXECUTE FUNCTION prevent_locked_child_modification();
