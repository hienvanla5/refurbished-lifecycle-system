/**
 * Bộ dữ liệu biên cho break-ui (chỉ dùng trong môi trường DEV qua ?data=worst|empty|one).
 * Không đưa vào bản build production nếu không kích hoạt tham số phát triển.
 */

export const WORST_CASE_DEVICE_MODELS = {
  total: 4,
  items: [
    {
      model_id: 'dev-worst-mdl-1',
      device_type: 'TABLET_SIM',
      brand: 'Samsung Electronics Enterprise',
      model_name:
        'Galaxy Tab S9 Ultra 5G Phiên Bản Doanh Nghiệp Kèm Bút S-Pen Siêu Dài Chống Nước IP68',
      storage_capacity: '1TB / 16GB RAM',
      base_market_price: '999999999.00',
      updated_at: '2026-12-09T10:15:00',
    },
    {
      model_id: 'dev-worst-mdl-2',
      device_type: 'SMARTPHONE',
      brand: 'A',
      model_name: 'X',
      storage_capacity: '64GB',
      base_market_price: '0.00',
      updated_at: '2026-12-01T08:00:00',
    },
    {
      model_id: 'dev-worst-mdl-3',
      device_type: 'SMARTPHONE',
      brand: 'Apple',
      model_name: 'iPhone 16 Pro Max Titan Tự Nhiên Bản Quốc Tế Hai SIM Vật Lý',
      storage_capacity: '512GB',
      base_market_price: '34890000.00',
      updated_at: '2026-12-08T17:45:00',
    },
    {
      model_id: 'dev-worst-mdl-4',
      device_type: 'TABLET_SIM',
      brand: 'Xiaomi',
      model_name: 'Pad 7 Pro 5G HyperOS Phiên Bản Quốc Tế',
      storage_capacity: '256GB',
      base_market_price: '12450000.00',
      updated_at: null,
    },
  ],
};

export const ONE_DEVICE_MODEL = {
  total: 1,
  items: [WORST_CASE_DEVICE_MODELS.items[2]],
};

export const EMPTY_DEVICE_MODELS = {
  total: 0,
  items: [],
};

export const WORST_CASE_CRITERIA = {
  form_code: 'BM-02',
  total: 3,
  items: [
    {
      criteria_id: 'CK01',
      group_name: 'Ngoại quan',
      criteria_name:
        'Kiểm tra độ nguyên vẹn khung viền hợp kim titan, mặt kính sau và mức độ trầy xước thực tế dưới nguồn sáng chuẩn 6500K',
      pass_standard:
        'Khung viền không cấn móp sâu trên 0.5mm, không cong vênh khi đặt trên mặt phẳng kiểm chuẩn, mặt lưng kính nguyên vẹn không rạn nứt hoặc hở keo viền.',
      min_deduction: 2,
      max_deduction: 15,
      is_critical: false,
      display_order: 1,
    },
    {
      criteria_id: 'CK08',
      group_name: 'Pin & Sạc',
      criteria_name: 'Dung lượng pin tối đa thực tế & độ ổn định dòng xả dưới tải cao',
      pass_standard:
        'Dung lượng pin đo thực tế đạt từ 85% trở lên, số chu kỳ sạc hợp lý, không phồng cell pin và không sập nguồn đột ngột ở mức 15%.',
      min_deduction: 0,
      max_deduction: 0,
      is_critical: false,
      display_order: 8,
    },
    {
      criteria_id: 'CK25',
      group_name: 'Bo mạch chính',
      criteria_name:
        'Tình trạng nguyên bản bo mạch chủ, không vào nước, không khóa tài khoản bảo mật từ xa hoặc sửa chữa nặng chạm chập nguồn chính',
      pass_standard:
        'Bo mạch chủ sạch đẹp, quỳ tím không đổi màu, không câu dây sửa chữa IC nguồn/baseband và không dính khóa kích hoạt từ xa.',
      min_deduction: 40,
      max_deduction: 100,
      is_critical: true,
      display_order: 25,
    },
  ],
};

export const ONE_CRITERION = {
  form_code: 'BM-02',
  total: 1,
  items: [WORST_CASE_CRITERIA.items[2]],
};

export const EMPTY_CRITERIA = {
  form_code: 'BM-02',
  total: 0,
  items: [],
};

export const WORST_CASE_AUDIT_LOGS = {
  total: 3,
  page: 1,
  page_size: 20,
  total_pages: 1,
  available_actions: ['DEVICE_MODEL_UPDATE', 'CRITERIA_UPDATE', 'INSPECTION_LOCK'],
  available_entities: ['device_models', 'inspection_criteria', 'inspection_records'],
  available_actors: [
    {
      user_id: 'dev-actor-1',
      username: 'nguyen.thi.hoang.lan.quan.tri.vien.he.thong',
      full_name: 'Nguyễn Thị Hoàng Lan Phương Trâm — Quản trị viên vận hành toàn khu vực miền Bắc',
      role: 'ADMIN',
    },
    {
      user_id: 'dev-actor-2',
      username: 'bo',
      full_name: 'An',
      role: 'SALESPERSON',
    },
  ],
  items: [
    {
      log_id: 'dev-log-1',
      actor_id: 'dev-actor-1',
      actor_username: 'nguyen.thi.hoang.lan.quan.tri.vien.he.thong',
      actor_full_name:
        'Nguyễn Thị Hoàng Lan Phương Trâm — Quản trị viên vận hành toàn khu vực miền Bắc',
      actor_role: 'ADMIN',
      action: 'DEVICE_MODEL_UPDATE',
      entity_name: 'device_models',
      entity_id: 'dev-worst-mdl-1',
      payload_json: {
        model_label:
          'Samsung Electronics Enterprise Galaxy Tab S9 Ultra 5G Phiên Bản Doanh Nghiệp 1TB / 16GB RAM',
        changes: {
          base_market_price: { before: '32500000.00', after: '999999999.00' },
          storage_capacity: { before: '512GB', after: '1TB / 16GB RAM' },
        },
      },
      created_at: '2026-12-09T11:20:00',
    },
    {
      log_id: 'dev-log-2',
      actor_id: 'dev-actor-1',
      actor_username: 'admin',
      actor_full_name: 'Quản trị viên Hệ thống',
      actor_role: 'ADMIN',
      action: 'CRITERIA_UPDATE',
      entity_name: 'inspection_criteria',
      entity_id: 'CK08',
      payload_json: {
        criteria_id: 'CK08',
        group_name: 'Pin & Sạc',
        criteria_name: 'Dung lượng pin tối đa thực tế & độ ổn định dòng xả dưới tải cao',
        changes: {
          min_deduction: { before: 5, after: 4 },
          max_deduction: { before: 10, after: 12 },
          pass_standard: {
            before: 'Dung lượng pin >= 80%.',
            after: 'Dung lượng pin đo thực tế đạt từ 85% trở lên, không phồng pin.',
          },
        },
      },
      created_at: '2026-12-09T10:05:00',
    },
    {
      log_id: 'dev-log-3',
      actor_id: 'dev-actor-2',
      actor_username: 'bo',
      actor_full_name: 'An',
      actor_role: 'SALESPERSON',
      action: 'DEVICE_RECEIVE',
      entity_name: 'devices',
      entity_id: 'dev-worst-device',
      payload_json: {
        receipt_code: 'REC-20261209-9999',
        imei_1: '353912345678901',
        phone_number: '******5678',
      },
      created_at: '2026-12-08T09:15:00',
    },
  ],
};

export const ONE_AUDIT_LOG = {
  ...WORST_CASE_AUDIT_LOGS,
  total: 1,
  items: [WORST_CASE_AUDIT_LOGS.items[1]],
};

export const EMPTY_AUDIT_LOGS = {
  total: 0,
  page: 1,
  page_size: 20,
  total_pages: 0,
  available_actions: [],
  available_entities: [],
  available_actors: [],
  items: [],
};
