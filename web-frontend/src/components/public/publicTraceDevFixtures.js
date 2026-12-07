/**
 * Dữ liệu biên xấu nhất (break-ui) cho Trang tra cứu QR công khai /trace/:qrCode (WEB-015).
 * Chỉ dùng ở môi trường dev thông qua query `?dev=1&data=worst|original|expired|notfound`.
 */

const INLINE_WIDE_PHOTO =
  'data:image/svg+xml;utf8,' +
  encodeURIComponent(
    '<svg xmlns="http://www.w3.org/2000/svg" width="800" height="220" viewBox="0 0 800 220"><rect width="800" height="220" fill="#0F766E"/><text x="400" y="118" fill="#FFFFFF" font-family="sans-serif" font-size="24" text-anchor="middle">Anh thuc te goc may (800x220)</text></svg>',
  );

const INLINE_TALL_PHOTO =
  'data:image/svg+xml;utf8,' +
  encodeURIComponent(
    '<svg xmlns="http://www.w3.org/2000/svg" width="200" height="520" viewBox="0 0 200 520"><rect width="200" height="520" fill="#0284C7"/><text x="100" y="264" fill="#FFFFFF" font-family="sans-serif" font-size="18" text-anchor="middle">Goc doc 200x520</text></svg>',
  );

const BASE_25_PUBLIC_CRITERIA = [
  ['Ngoại quan', 'Khung viền & Vỏ máy', 'Không cong vênh, không móp sâu ảnh hưởng kết cấu'],
  ['Ngoại quan', 'Mặt lưng & Kính bảo vệ', 'Không nứt vỡ, không bong keo nắp lưng'],
  ['Ngoại quan', 'Chống nước & Zoăng áp suất', 'Còn áp suất nguyên bản, giấy quỳ chưa đổi màu'],
  ['Màn hình', 'Hiển thị màu sắc & Độ sáng', 'Không ám màu, không lưu ảnh, không sọc màn hình'],
  ['Màn hình', 'Điểm chết & Phản quang', 'Không có điểm chết, không đốm sáng bất thường'],
  ['Màn hình', 'Cảm ứng đa điểm', 'Phản hồi mượt toàn bộ lưới tọa độ, không loạn liệt'],
  ['Màn hình', 'Độ nguyên bản màn hình', 'Màn hình chính hãng, thông số hiển thị khớp chuẩn'],
  ['Pin & Sạc', 'Dung lượng pin thực tế', 'Dung lượng thực tế từ 85% trở lên so với thiết kế'],
  ['Pin & Sạc', 'Chu kỳ sạc & Độ ổn định cell pin', 'Chu kỳ sạc ổn định, cell pin không phồng'],
  ['Pin & Sạc', 'Cổng sạc & Dòng nạp nhanh', 'Nhận sạc nhanh ổn định, không lỏng chân tiếp xúc'],
  ['Pin & Sạc', 'Sạc không dây & Truyền dữ liệu', 'Nhận sạc không dây và kết nối máy tính ổn định'],
  ['Camera', 'Camera sau chính & Góc rộng', 'Lấy nét nhanh, kính sạch không bụi mốc hay rung'],
  ['Camera', 'Camera trước & Gọi video', 'Hình ảnh sắc nét, không mờ đục hay ám màu'],
  ['Camera', 'Đèn Flash & Quay phim', 'Flash sáng đều, quay video thu hình và tiếng mượt'],
  ['Kết nối & SIM', 'Khay SIM & Sóng di động 4G/5G', 'Nhận SIM nhanh, bắt sóng ổn định, nghe gọi rõ'],
  ['Kết nối & SIM', 'Wi-Fi & Băng tần kép', 'Bắt sóng Wi-Fi xa, không rớt kết nối liên tục'],
  ['Kết nối & SIM', 'Bluetooth & Chia sẻ gần', 'Ghép nối tai nghe và phụ kiện ổn định'],
  ['Kết nối & SIM', 'Định vị GPS & La bàn', 'Xác định vị trí nhanh, không sai lệch hướng'],
  ['Âm thanh & Rung', 'Loa ngoài & Loa thoại', 'Âm thanh to rõ, không rè ở mức âm lượng cao'],
  ['Âm thanh & Rung', 'Micro đàm thoại & Ghi âm', 'Thu âm rõ ràng, lọc tạp âm tốt khi gọi'],
  ['Âm thanh & Rung', 'Mô-tơ rung & Phím vật lý', 'Rung phản hồi chắc, phím bấm nảy không kẹt'],
  ['Cảm biến & Bo mạch', 'Sinh trắc học (Face ID / Vân tay)', 'Nhận diện nhanh và chính xác sau thiết lập'],
  ['Cảm biến & Bo mạch', 'Cảm biến tiệm cận & Ánh sáng', 'Tự tắt màn hình khi nghe gọi, chỉnh sáng mượt'],
  ['Cảm biến & Bo mạch', 'Tài khoản khóa máy & Phần mềm', 'Đã đăng xuất tài khoản cũ, khôi phục sạch'],
  ['Cảm biến & Bo mạch', 'Bo mạch chủ & Ổn định nhiệt độ', 'Bo mạch nguyên bản, không quá nhiệt hay sập nguồn'],
];

function build25Details(overrides = {}) {
  return BASE_25_PUBLIC_CRITERIA.map(([groupName, criteriaName, passStandard], idx) => {
    const order = idx + 1;
    const base = {
      display_order: order,
      group_name: groupName,
      criteria_name: criteriaName,
      pass_standard: passStandard,
      result_status: 'PASS',
      deducted_points: 0,
      was_replaced: false,
      note: null,
      evidence_image_url: null,
    };
    return overrides[order] ? { ...base, ...overrides[order] } : base;
  });
}

export const WORST_CASE_PUBLIC_TRACE = {
  qr_code: 'f0e1d2c3b4a5968778695a4b3c2d1e0ff0e1d2c3b4a5968778695a4b3c2d1e0f',
  device_status: 'SOLD',
  device_info: {
    device_type: 'SMARTPHONE',
    brand: 'Samsung',
    model_name: 'Galaxy Z Fold6 5G Phiên Bản Doanh Nghiệp Đặc Biệt',
    storage_capacity: '1TB',
    color: 'Titan Xám Không Gian Nhám Chống Vân Tay',
    masked_imei: '***********7890',
    accessories_note: 'Thân máy kèm hộp gốc, cáp sạc nhanh USB-C chính hãng và que chọc SIM.',
    specs_json: {
      ram: '12GB',
      battery_design_mah: 4400,
      screen_size: '7.6 inch Dynamic AMOLED 2X',
    },
  },
  inspection_summary: {
    overall_score: 92,
    overall_grade: 'B',
    is_locked: true,
    locked_at: '2026-12-05T14:20:00Z',
    final_retail_price: '28990000.00',
    recommended_warranty_months: 6,
    battery_status: 'REPLACED_NEW',
    battery_replaced: true,
    battery_health_note:
      '100% (Bộ pin 2 cell chính hãng Samsung mới đã thay thế và đo dòng nạp ổn định trước khi niêm yết)',
    passed_criteria_count: 23,
    degraded_criteria_count: 1,
    replaced_criteria_count: 1,
    total_criteria_count: 25,
  },
  replacement_history: [
    {
      criteria_id: 'CK08',
      criteria_name: 'Dung lượng pin thực tế',
      part_category: 'PIN',
      part_name: 'Bộ pin chính hãng Samsung Galaxy Z Fold6 (2 cell nguyên seal nhà máy)',
      quantity: 1,
      replaced_at: '2026-12-05T10:15:00Z',
    },
  ],
  electronic_warranty: {
    status: 'ACTIVE',
    warranty_months: 6,
    start_date: '2026-12-06',
    end_date: '2027-06-06',
    repair_count: 1,
    warranty_history: [
      {
        ticket_status: 'COMPLETED',
        issue_summary: 'Loa thoại có tiếng nhỏ khi đàm thoại ngoài trời ồn.',
        resolution_note: 'Đã vệ sinh màng loa bằng dung dịch chuyên dụng và đo lại âm lượng đạt chuẩn.',
        created_at: '2026-12-07T02:10:00Z',
        closed_at: '2026-12-07T05:45:00Z',
      },
    ],
  },
  inspection_details: build25Details({
    1: {
      result_status: 'DEGRADED',
      deducted_points: 8,
      note: 'Trầy dăm rất nhẹ cạnh dưới bản lề <script>alert(1)</script>, không ảnh hưởng độ khít màn hình gập.',
      evidence_image_url: INLINE_WIDE_PHOTO,
    },
    8: {
      result_status: 'FAIL_REPLACE',
      deducted_points: 0,
      was_replaced: true,
      note: 'Pin ban đầu còn 78% nên đã thay bộ pin mới 100% đạt chuẩn trước khi mở bán.',
      evidence_image_url: INLINE_TALL_PHOTO,
    },
  }),
  device_images: [
    { image_type: 'FRONT', image_url: INLINE_WIDE_PHOTO, captured_at: '2026-12-04T08:10:00Z' },
    { image_type: 'BACK', image_url: INLINE_TALL_PHOTO, captured_at: '2026-12-04T08:11:00Z' },
    {
      image_type: 'LEFT_EDGE',
      image_url: 'data:image/png;base64,INVALID_BROKEN_IMAGE_FOR_FALLBACK',
      captured_at: '2026-12-04T08:12:00Z',
    },
    { image_type: 'RIGHT_EDGE', image_url: INLINE_WIDE_PHOTO, captured_at: '2026-12-04T08:13:00Z' },
  ],
  privacy_commitment:
    'Hồ sơ công khai đã ẩn toàn bộ thông tin cá nhân của chủ sở hữu trước đây và người mua.',
};

export const ORIGINAL_GRADE_A_PUBLIC_TRACE = {
  qr_code: '1111222233334444555566667777888899990000aaaabbbbccccddddeeeeffff',
  device_status: 'READY_FOR_SALE',
  device_info: {
    device_type: 'SMARTPHONE',
    brand: 'Apple',
    model_name: 'iPhone 15 Pro Max',
    storage_capacity: '256GB',
    color: 'Titan tự nhiên',
    masked_imei: '***********2345',
    accessories_note: 'Thân máy nguyên bản kèm cáp sạc USB-C bện dù.',
    specs_json: { ram: '8GB', battery_design_mah: 4422 },
  },
  inspection_summary: {
    overall_score: 98,
    overall_grade: 'A',
    is_locked: true,
    locked_at: '2026-12-06T09:00:00Z',
    final_retail_price: '24990000.00',
    recommended_warranty_months: 12,
    battery_status: 'ORIGINAL_GOOD',
    battery_replaced: false,
    battery_health_note: 'Dung lượng pin nguyên bản còn 96%, chu kỳ sạc thấp, hoạt động ổn định.',
    passed_criteria_count: 24,
    degraded_criteria_count: 1,
    replaced_criteria_count: 0,
    total_criteria_count: 25,
  },
  replacement_history: [],
  electronic_warranty: {
    status: 'NOT_ACTIVATED',
    warranty_months: 12,
    start_date: null,
    end_date: null,
    repair_count: 0,
    warranty_history: [],
  },
  inspection_details: build25Details({
    1: {
      result_status: 'DEGRADED',
      deducted_points: 2,
      note: 'Vết xước mảnh rất nhỏ gần cổng sạc, tổng thể đẹp như mới.',
    },
  }),
  device_images: [
    { image_type: 'FRONT', image_url: INLINE_WIDE_PHOTO, captured_at: '2026-12-05T10:00:00Z' },
    { image_type: 'BACK', image_url: INLINE_TALL_PHOTO, captured_at: '2026-12-05T10:01:00Z' },
    { image_type: 'LEFT_EDGE', image_url: INLINE_WIDE_PHOTO, captured_at: '2026-12-05T10:02:00Z' },
    { image_type: 'RIGHT_EDGE', image_url: INLINE_TALL_PHOTO, captured_at: '2026-12-05T10:03:00Z' },
  ],
  privacy_commitment:
    'Hồ sơ công khai đã ẩn toàn bộ thông tin cá nhân của chủ sở hữu trước đây và người mua.',
};

export const EXPIRED_GRADE_C_PUBLIC_TRACE = {
  ...ORIGINAL_GRADE_A_PUBLIC_TRACE,
  qr_code: 'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa',
  device_status: 'SOLD',
  device_info: {
    device_type: 'TABLET_SIM',
    brand: 'Apple',
    model_name: 'iPad Air 5 Wi-Fi + 5G',
    storage_capacity: '64GB',
    color: 'Xám không gian',
    masked_imei: '***********9012',
    accessories_note: null,
    specs_json: { ram: '8GB', battery_design_mah: 7606 },
  },
  inspection_summary: {
    overall_score: 72,
    overall_grade: 'C',
    is_locked: true,
    locked_at: '2026-06-01T11:30:00Z',
    final_retail_price: '9490000.00',
    recommended_warranty_months: 3,
    battery_status: 'DEGRADED',
    battery_replaced: false,
    battery_health_note: 'Pin nguyên bản còn 82%, đáp ứng tốt nhu cầu học tập và làm việc cơ bản.',
    passed_criteria_count: 22,
    degraded_criteria_count: 2,
    replaced_criteria_count: 1,
    total_criteria_count: 25,
  },
  replacement_history: [
    {
      criteria_id: 'CK04',
      criteria_name: 'Hiển thị màu sắc & Độ sáng',
      part_category: 'MAN_HINH',
      part_name: 'Cụm màn hình LCD Liquid Retina 10.9 inch chuẩn hãng',
      quantity: 1,
      replaced_at: '2026-05-30T15:00:00Z',
    },
  ],
  electronic_warranty: {
    status: 'EXPIRED',
    warranty_months: 3,
    start_date: '2026-06-05',
    end_date: '2026-09-05',
    repair_count: 0,
    warranty_history: [],
  },
};
