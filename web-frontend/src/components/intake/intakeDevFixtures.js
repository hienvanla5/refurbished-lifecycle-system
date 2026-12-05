/**
 * Dữ liệu biên xấu nhất (break-ui) chỉ kích hoạt ở môi trường dev (`import.meta.env.DEV`)
 * thông qua query `?data=worst|empty|one` hoặc công tắc nổi cuối màn hình.
 */

export const WORST_CASE_DEVICE_MODELS = [
  {
    model_id: 'mdl-worst-long-01',
    device_type: 'SMARTPHONE',
    brand: 'Samsung',
    model_name:
      'Galaxy Z Fold6 Enterprise Edition Ultra Long Configuration Variant Vietnam',
    storage_capacity: '1TB UFS 4.0',
    base_market_price: 123456789,
  },
  {
    model_id: 'mdl-worst-zero-02',
    device_type: 'TABLET_SIM',
    brand: 'Apple',
    model_name: 'iPad Pro M4 13-inch Wi-Fi + Cellular Nano-texture',
    storage_capacity: '2TB',
    base_market_price: 0,
  },
];

export const WORST_CASE_RECEIPT = {
  device_id: '9f8e7d6c-5b4a-4c3d-8e2f-1a0b9c8d7e6f',
  receipt_code: 'REC-20261202-9999',
  model_id: 'mdl-worst-long-01',
  seller_id: 'cust-9f8e7d6c-5b4a-4c3d-8e2f-1a0b9c8d7e6f',
  received_by: 'usr-seed-sales-01',
  imei_1: '353912345678901',
  imei_2: null,
  serial_number: 'F2LX9876Q1MNABCDEFGHJKLMNPQRSTUVWXYZ0123456789ABCD',
  color: 'Titan Xám Không Gian Phiên Bản Giới Hạn',
  accessories_note: 'Thân máy trần, hộp gốc có tem niêm phong, cáp C-to-C',
  initial_condition_note:
    'Xước viền nhỏ tại góc dưới bên phải, kính camera sau sạch không mốc.',
  status: 'PENDING_INSPECTION',
  has_required_images: false,
  missing_image_types: ['FRONT', 'BACK', 'LEFT_EDGE', 'RIGHT_EDGE'],
  created_at: '2026-12-02T21:15:00Z',
  device_model: WORST_CASE_DEVICE_MODELS[0],
  seller: {
    customer_id: 'cust-9f8e7d6c-5b4a-4c3d-8e2f-1a0b9c8d7e6f',
    full_name:
      'Đặng Thị Ngọc Hân — Công ty TNHH Thiết bị Di động Phương Bắc Chi nhánh 03',
    customer_type: 'SELLER',
    masked_phone_number: '******7890',
    masked_cccd_number: null,
  },
};

export const WORST_CASE_RECENT_DEVICES = [
  {
    device_id: 'dev-worst-01',
    receipt_code: 'REC-20261202-0999',
    model_id: 'mdl-worst-long-01',
    imei_1: '353912345678901',
    imei_2: '353912345678902',
    serial_number: 'F2LX9876Q1MNABCDEFGHJKLMNPQRSTUVWXYZ0123456789ABCD',
    color: 'Titan Tự nhiên',
    status: 'RETURNED_TO_SELLER',
    has_required_images: false,
    ready_for_inspection_queue: false,
    uploaded_required_image_types: ['FRONT', 'BACK'],
    created_at: '2026-12-02T20:05:00Z',
    device_model: WORST_CASE_DEVICE_MODELS[0],
    seller: {
      customer_id: 'cust-worst-01',
      full_name: 'Aleksandra Wiśniewska-Kowalczyk (Đặng Thị Ngọc Hân)',
      customer_type: 'SELLER',
      masked_phone_number: '******7890',
      masked_cccd_number: '********0123',
    },
  },
  {
    device_id: 'dev-worst-02',
    receipt_code: 'REC-20261202-0998',
    model_id: 'mdl-worst-zero-02',
    imei_1: '353900000000001',
    imei_2: null,
    serial_number: null,
    color: null,
    status: 'IN_WARRANTY',
    has_required_images: true,
    ready_for_inspection_queue: false,
    uploaded_required_image_types: ['FRONT', 'BACK', 'LEFT_EDGE', 'RIGHT_EDGE'],
    created_at: '2026-12-01T08:30:00Z',
    device_model: WORST_CASE_DEVICE_MODELS[1],
    seller: {
      customer_id: 'cust-worst-02',
      full_name: 'J',
      customer_type: 'SELLER',
      masked_phone_number: '***1234',
      masked_cccd_number: null,
    },
  },
];
