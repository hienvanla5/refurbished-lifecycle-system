const nowMs = Date.now();
const minutesAgoIso = (minutes) => new Date(nowMs - minutes * 60 * 1000).toISOString();

export const WORST_CASE_NOTIFICATIONS_DATA = {
  unread_count: 128,
  total: 6,
  by_type_counts: {
    INSPECTION_REJECTED: 2,
    WARRANTY_NEW: 2,
    PART_LOW_STOCK: 2,
  },
  items: [
    {
      notification_id: 'rejected:worst-01',
      notification_type: 'INSPECTION_REJECTED',
      severity: 'CRITICAL',
      title:
        'Máy không đạt chuẩn — REC-20261209-9988 (Phiên bản Đặc biệt Siêu dài Kiểm thử Tràn dòng)',
      message:
        'Samsung Galaxy Z Fold6 Ultra Enterprise Edition 1TB đạt 42/100 điểm do dính khóa bảo mật và lỗi bo mạch nguồn, cần liên hệ hoàn trả cho người bán ngay trong ca làm việc.',
      reference_id: 'worst-dev-01',
      reference_code: 'REC-20261209-9988',
      target_url: '/admin/devices',
      is_read: false,
      read_at: null,
      created_at: minutesAgoIso(2),
    },
    {
      notification_id: 'warranty:worst-02',
      notification_type: 'WARRANTY_NEW',
      severity: 'INFO',
      title: 'Phiếu bảo hành mới — WAR-20261209-0142',
      message:
        'Apple iPhone 15 Pro Max 512GB · Chưa phân công kỹ thuật viên · Khách phản ánh màn hình đôi lúc mất cảm ứng góc dưới bên phải khi sử dụng liên tục ngoài trời nắng và pin tụt nhanh bất thường.',
      reference_id: 'worst-war-02',
      reference_code: 'WAR-20261209-0142',
      target_url: '/admin/warranties?q=WAR-20261209-0142',
      is_read: false,
      read_at: null,
      created_at: minutesAgoIso(18),
    },
    {
      notification_id: 'low-stock:worst-03',
      notification_type: 'PART_LOW_STOCK',
      severity: 'CRITICAL',
      title:
        'Hết hàng linh kiện — Cụm Màn hình OLED Super Retina XDR 120Hz Nguyên bộ Chính hãng (Bản Dự phòng Kho Trung tâm)',
      message:
        'Mã SCR-OLED-IP15PM-GENUINE-ULTRA-2026 đã hết tồn kho (0 / ngưỡng 10), cần nhập bổ sung ngay để tránh gián đoạn khâu thay thế.',
      reference_id: 'worst-part-03',
      reference_code: 'SCR-OLED-IP15PM-GENUINE-ULTRA-2026',
      target_url: '/admin/parts?stock=out',
      is_read: false,
      read_at: null,
      created_at: minutesAgoIso(95),
    },
    {
      notification_id: 'low-stock:worst-04',
      notification_type: 'PART_LOW_STOCK',
      severity: 'WARNING',
      title: 'Sắp hết linh kiện — Pin iPhone 14 Pro Chính hãng 3200mAh',
      message: 'Mã PIN-IP14P-01 còn 1 (ngưỡng tối thiểu 5).',
      reference_id: 'worst-part-04',
      reference_code: 'PIN-IP14P-01',
      target_url: '/admin/parts?stock=low',
      is_read: false,
      read_at: null,
      created_at: minutesAgoIso(60 * 26),
    },
    {
      notification_id: 'warranty:worst-05',
      notification_type: 'WARRANTY_NEW',
      severity: 'INFO',
      title: 'Phiếu bảo hành mới — WAR-20261207-0009',
      message:
        'iPad Air 5 Wi-Fi + 5G 256GB · Phụ trách: Nguyễn Hoàng Kỹ Thuật Viên Trưởng Ca Chiều · Loa ngoài rè nhẹ.',
      reference_id: 'worst-war-05',
      reference_code: 'WAR-20261207-0009',
      target_url: '/admin/warranties?q=WAR-20261207-0009',
      is_read: true,
      read_at: minutesAgoIso(60 * 12),
      created_at: minutesAgoIso(60 * 48),
    },
    {
      notification_id: 'rejected:worst-06',
      notification_type: 'INSPECTION_REJECTED',
      severity: 'CRITICAL',
      title: 'Máy không đạt chuẩn — REC-20261125-0001',
      message: 'Xiaomi 14 256GB đạt 54/100 điểm, cần liên hệ hoàn trả cho người bán.',
      reference_id: 'worst-dev-06',
      reference_code: 'REC-20261125-0001',
      target_url: '/admin/devices',
      is_read: true,
      read_at: minutesAgoIso(60 * 200),
      created_at: minutesAgoIso(60 * 240),
    },
  ],
};

export const EMPTY_NOTIFICATIONS_DATA = {
  unread_count: 0,
  total: 0,
  by_type_counts: {
    INSPECTION_REJECTED: 0,
    WARRANTY_NEW: 0,
    PART_LOW_STOCK: 0,
  },
  items: [],
};

export const SINGLE_NOTIFICATION_DATA = {
  unread_count: 1,
  total: 1,
  by_type_counts: {
    INSPECTION_REJECTED: 1,
    WARRANTY_NEW: 0,
    PART_LOW_STOCK: 0,
  },
  items: [
    {
      notification_id: 'rejected:one-01',
      notification_type: 'INSPECTION_REJECTED',
      severity: 'CRITICAL',
      title: 'Máy không đạt chuẩn — REC-20261209-0011',
      message: 'Apple iPhone 14 Pro 256GB đạt 52/100 điểm, cần liên hệ hoàn trả cho người bán.',
      reference_id: 'one-dev-01',
      reference_code: 'REC-20261209-0011',
      target_url: '/admin/devices',
      is_read: false,
      read_at: null,
      created_at: minutesAgoIso(4),
    },
  ],
};
