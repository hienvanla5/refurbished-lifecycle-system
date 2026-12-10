export const IMEI_15_REGEX = /^[0-9]{15}$/;
export const PHONE_NUMBER_REGEX = /^\+?[0-9]{8,15}$/;
export const CCCD_REGEX = /^[A-Za-z0-9]{6,20}$/;

export const DEVICE_TYPE_META = {
  SMARTPHONE: {
    label: 'Điện thoại',
    tagColor: 'cyan',
  },
  TABLET_SIM: {
    label: 'Máy tính bảng (SIM)',
    tagColor: 'blue',
  },
};

/**
 * Ánh xạ 9 trạng thái vòng đời sang nhãn tiếng Việt hiển thị trên UI.
 */
export const DEVICE_STATUS_META = {
  PENDING_INSPECTION: {
    label: 'Chờ kiểm định',
    tagColor: 'gold',
    stage: 'INSPECTION',
    bg: '#FFFBEB',
    border: '#FDE68A',
    text: '#92400E',
  },
  INSPECTING: {
    label: 'Đang kiểm định',
    tagColor: 'processing',
    stage: 'INSPECTION',
    bg: '#F0F9FF',
    border: '#BAE6FD',
    text: '#0369A1',
  },
  WAITING_APPROVAL: {
    label: 'Chờ duyệt xuất kho',
    tagColor: 'orange',
    stage: 'PROCESSING',
    bg: '#FFFBEB',
    border: '#FDE68A',
    text: '#92400E',
  },
  REFURBISHING: {
    label: 'Đang thay linh kiện',
    tagColor: 'processing',
    stage: 'PROCESSING',
    bg: '#F0F9FF',
    border: '#BAE6FD',
    text: '#0369A1',
  },
  LOCKED: {
    label: 'Đã khóa phiếu',
    tagColor: 'cyan',
    stage: 'PROCESSING',
    bg: '#F0FDFA',
    border: '#99F6E4',
    text: '#0F766E',
  },
  READY_FOR_SALE: {
    label: 'Sẵn sàng bán',
    tagColor: 'success',
    stage: 'SALES',
    bg: '#ECFDF5',
    border: '#A7F3D0',
    text: '#15803D',
  },
  SOLD: {
    label: 'Đã bán lẻ',
    tagColor: 'green',
    stage: 'SALES',
    bg: '#D1FAE5',
    border: '#6EE7B7',
    text: '#065F46',
  },
  IN_WARRANTY: {
    label: 'Đang bảo hành',
    tagColor: 'geekblue',
    stage: 'AFTER_SALES',
    bg: '#EEF2FF',
    border: '#C7D2FE',
    text: '#3730A3',
  },
  RETURNED_TO_SELLER: {
    label: 'Đã hoàn trả khách',
    tagColor: 'error',
    stage: 'AFTER_SALES',
    bg: '#FEF2F2',
    border: '#FECACA',
    text: '#B91C1C',
  },
};

/**
 * 4 nhóm giai đoạn vận hành dùng cho thanh lọc 2 tầng trên Danh sách thiết bị.
 */
export const DEVICE_STAGE_GROUPS = [
  {
    key: 'ALL',
    label: 'Tất cả',
    statuses: [],
  },
  {
    key: 'INSPECTION',
    label: 'Kiểm định',
    statuses: ['PENDING_INSPECTION', 'INSPECTING'],
  },
  {
    key: 'PROCESSING',
    label: 'Xử lý & Kho',
    statuses: ['WAITING_APPROVAL', 'REFURBISHING', 'LOCKED'],
  },
  {
    key: 'SALES',
    label: 'Bán hàng',
    statuses: ['READY_FOR_SALE', 'SOLD'],
  },
  {
    key: 'AFTER_SALES',
    label: 'Hậu mãi & Trả',
    statuses: ['IN_WARRANTY', 'RETURNED_TO_SELLER'],
  },
];

export const REQUIRED_IMAGE_ANGLE_META = {
  FRONT: 'Mặt trước',
  BACK: 'Mặt sau',
  LEFT_EDGE: 'Cạnh trái',
  RIGHT_EDGE: 'Cạnh phải',
};

export const IMAGE_TYPE_META = {
  ...REQUIRED_IMAGE_ANGLE_META,
  INSPECTION_DEFECT: 'Ảnh lỗi kiểm định',
  WARRANTY_INTAKE: 'Ảnh tiếp nhận bảo hành',
};

export const REQUIRED_ANGLE_SLOTS = [
  {
    key: 'FRONT',
    label: 'Mặt trước',
    hint: 'Chụp rõ màn hình, viền trên dưới khi tắt hoặc sáng nhẹ.',
  },
  {
    key: 'BACK',
    label: 'Mặt sau',
    hint: 'Chụp rõ mặt lưng, cụm camera và phần khung viền sau.',
  },
  {
    key: 'LEFT_EDGE',
    label: 'Cạnh trái',
    hint: 'Chụp dọc cạnh trái, nút tăng giảm âm lượng và gờ viền.',
  },
  {
    key: 'RIGHT_EDGE',
    label: 'Cạnh phải',
    hint: 'Chụp dọc cạnh phải, phím nguồn và khay SIM nếu có.',
  },
];

export const DEVICE_STATUS_ORDER = [
  'PENDING_INSPECTION',
  'INSPECTING',
  'WAITING_APPROVAL',
  'REFURBISHING',
  'LOCKED',
  'READY_FOR_SALE',
  'SOLD',
  'IN_WARRANTY',
  'RETURNED_TO_SELLER',
];

export const OVERALL_GRADE_META = {
  A: {
    label: 'Hạng A',
    description: 'Từ 90 điểm trở lên, không cần thay linh kiện',
    warrantyMonths: 12,
    tagColor: 'green',
    bg: '#DCFCE7',
    text: '#166534',
  },
  B: {
    label: 'Hạng B',
    description: 'Từ 75 điểm trở lên (hoặc có thay linh kiện hao mòn)',
    warrantyMonths: 6,
    tagColor: 'cyan',
    bg: '#CCFBF1',
    text: '#115E59',
  },
  C: {
    label: 'Hạng C',
    description: 'Từ 60–74 điểm (hoặc có thay cụm linh kiện chính)',
    warrantyMonths: 3,
    tagColor: 'orange',
    bg: '#FFEDD5',
    text: '#9A3412',
  },
  REJECTED: {
    label: 'Không đạt',
    description: 'Dưới 60 điểm hoặc lỗi tiêu chí bắt buộc — hoàn trả người bán',
    warrantyMonths: null,
    tagColor: 'red',
    bg: '#FEE2E2',
    text: '#991B1B',
  },
};

export const INSPECTION_RESULT_STATUS_META = {
  PASS: {
    label: 'Đạt chuẩn',
    tagColor: 'success',
  },
  DEGRADED: {
    label: 'Có hao mòn',
    tagColor: 'orange',
  },
  FAIL_REPLACE: {
    label: 'Cần thay linh kiện',
    tagColor: 'red',
  },
};

export const PART_CATEGORY_ORDER = [
  'PIN',
  'MAN_HINH',
  'CAMERA',
  'IC_BO_MACH',
  'CONG_SAC',
  'AM_THANH',
];

export const PART_CATEGORY_META = {
  PIN: { label: 'Pin & Nguồn', tagColor: 'cyan' },
  MAN_HINH: { label: 'Màn hình & Hiển thị', tagColor: 'blue' },
  CAMERA: { label: 'Cụm Camera', tagColor: 'gold' },
  IC_BO_MACH: { label: 'IC & Bo mạch', tagColor: 'orange' },
  CONG_SAC: { label: 'Cổng sạc & Cáp', tagColor: 'green' },
  AM_THANH: { label: 'Loa & Âm thanh', tagColor: 'default' },
};

export function getPartCategoryMeta(category) {
  if (!category) {
    return { label: 'Nhóm khác', tagColor: 'default' };
  }
  const key = String(category).trim().toUpperCase();
  if (PART_CATEGORY_META[key]) {
    return PART_CATEGORY_META[key];
  }
  return {
    label: key.replace(/_/g, ' '),
    tagColor: 'default',
  };
}

export const STOCK_WARNING_META = {
  OK: { label: 'Đủ tồn kho', tagColor: 'success', bg: '#F0FDF4', text: '#166534' },
  LOW_STOCK: { label: 'Sắp hết hàng', tagColor: 'warning', bg: '#FFFBEB', text: '#B45309' },
  OUT_OF_STOCK: { label: 'Hết hàng', tagColor: 'error', bg: '#FEF2F2', text: '#DC2626' },
};

export const PAYMENT_METHOD_ORDER = ['CASH', 'BANK_TRANSFER', 'CARD'];

export const PAYMENT_METHOD_META = {
  CASH: 'Tiền mặt',
  BANK_TRANSFER: 'Chuyển khoản',
  CARD: 'Quẹt thẻ',
  QR: 'Chuyển khoản QR',
};

export const WARRANTY_TICKET_STATUS_ORDER = [
  'RECEIVED',
  'DIAGNOSING',
  'REPAIRING',
  'COMPLETED',
  'REJECTED',
];

export const WARRANTY_TICKET_STATUS_META = {
  RECEIVED: {
    label: 'Mới tiếp nhận',
    tagColor: 'gold',
    bg: '#FFFBEB',
    border: '#FDE68A',
    text: '#92400E',
    dot: '#D97706',
  },
  OPEN: {
    label: 'Mới tiếp nhận',
    tagColor: 'gold',
    bg: '#FFFBEB',
    border: '#FDE68A',
    text: '#92400E',
    dot: '#D97706',
  },
  DIAGNOSING: {
    label: 'Đang kiểm tra lỗi',
    tagColor: 'processing',
    bg: '#F0F9FF',
    border: '#BAE6FD',
    text: '#0369A1',
    dot: '#0284C7',
  },
  REPAIRING: {
    label: 'Đang sửa chữa',
    tagColor: 'geekblue',
    bg: '#EEF2FF',
    border: '#C7D2FE',
    text: '#3730A3',
    dot: '#4F46E5',
  },
  WAITING_PARTS: {
    label: 'Chờ linh kiện',
    tagColor: 'warning',
    bg: '#FFFBEB',
    border: '#FDE68A',
    text: '#92400E',
    dot: '#D97706',
  },
  RESOLVED: {
    label: 'Đã xử lý xong',
    tagColor: 'cyan',
    bg: '#F0FDFA',
    border: '#99F6E4',
    text: '#0F766E',
    dot: '#0D9488',
  },
  COMPLETED: {
    label: 'Hoàn tất trả máy',
    tagColor: 'success',
    bg: '#ECFDF5',
    border: '#A7F3D0',
    text: '#15803D',
    dot: '#16A34A',
  },
  REJECTED: {
    label: 'Từ chối bảo hành',
    tagColor: 'red',
    bg: '#FEF2F2',
    border: '#FECACA',
    text: '#B91C1C',
    dot: '#DC2626',
  },
  CLOSED: {
    label: 'Đã đóng phiếu',
    tagColor: 'default',
    bg: '#F1F5F9',
    border: '#CBD5E1',
    text: '#475569',
    dot: '#64748B',
  },
};

export const PUBLIC_WARRANTY_STATUS_META = {
  NOT_ACTIVATED: {
    label: 'Sẵn sàng kích hoạt khi mua',
    tagColor: 'cyan',
    bg: '#F0FDFA',
    text: '#115E59',
    border: '#99F6E4',
  },
  ACTIVE: {
    label: 'Đang còn hạn bảo hành',
    tagColor: 'success',
    bg: '#F0FDF4',
    text: '#166534',
    border: '#BBF7D0',
  },
  IN_WARRANTY: {
    label: 'Đang tiếp nhận bảo hành',
    tagColor: 'warning',
    bg: '#FFFBEB',
    text: '#92400E',
    border: '#FDE68A',
  },
  EXPIRED: {
    label: 'Đã hết hạn bảo hành',
    tagColor: 'default',
    bg: '#F1F5F9',
    text: '#475569',
    border: '#CBD5E1',
  },
};

export const PUBLIC_BATTERY_STATUS_META = {
  REPLACED_NEW: {
    label: 'Pin mới đã thay thế',
    tagColor: 'success',
    bg: '#F0FDF4',
    text: '#166534',
    border: '#BBF7D0',
  },
  ORIGINAL_GOOD: {
    label: 'Pin nguyên bản đạt chuẩn',
    tagColor: 'cyan',
    bg: '#F0FDFA',
    text: '#115E59',
    border: '#99F6E4',
  },
  DEGRADED: {
    label: 'Pin nguyên bản có hao mòn',
    tagColor: 'warning',
    bg: '#FFFBEB',
    text: '#92400E',
    border: '#FDE68A',
  },
};

const ROLE_LABEL_TEXT = {
  ADMIN: 'Quản trị viên',
  SALESPERSON: 'Nhân viên kinh doanh',
  TECHNICIAN: 'Kỹ thuật viên',
};

export const COMMON_DEVICE_COLORS = [
  'Đen không gian',
  'Trắng ánh sao',
  'Bạc',
  'Titan tự nhiên',
  'Xanh dương',
  'Vàng đồng',
  'Xám',
];

export const MODEL_BRAND_COLOR_PRESETS = {
  APPLE_PHONE_PRO: [
    'Titan tự nhiên',
    'Titan xanh',
    'Titan trắng',
    'Titan đen',
    'Đen không gian',
    'Tím đậm',
    'Vàng đồng',
    'Bạc',
  ],
  APPLE_IPAD: [
    'Xám không gian',
    'Ánh sao',
    'Xanh dương',
    'Hồng',
    'Bạc',
  ],
  SAMSUNG: [
    'Đen Phantom',
    'Kem',
    'Xanh Botanic',
    'Xám Titan',
    'Bạc',
  ],
  XIAOMI: [
    'Đen mờ',
    'Trắng ngọc',
    'Xanh ngọc bích',
    'Xám đá',
  ],
  DEFAULT: COMMON_DEVICE_COLORS,
};

/**
 * Trả danh sách chip màu phù hợp với hãng / dòng máy vừa chọn ở Form tiếp nhận.
 */
export function getColorPresetsForModel(model) {
  if (!model) {
    return MODEL_BRAND_COLOR_PRESETS.DEFAULT;
  }
  const brand = String(model.brand || '').toLowerCase();
  const name = String(model.model_name || '').toLowerCase();
  if (brand.includes('apple')) {
    if (model.device_type === 'TABLET_SIM' || name.includes('ipad')) {
      return MODEL_BRAND_COLOR_PRESETS.APPLE_IPAD;
    }
    return MODEL_BRAND_COLOR_PRESETS.APPLE_PHONE_PRO;
  }
  if (brand.includes('samsung') || name.includes('galaxy')) {
    return MODEL_BRAND_COLOR_PRESETS.SAMSUNG;
  }
  if (brand.includes('xiaomi') || name.includes('redmi') || name.includes('poco')) {
    return MODEL_BRAND_COLOR_PRESETS.XIAOMI;
  }
  return MODEL_BRAND_COLOR_PRESETS.DEFAULT;
}

const vndFormatter = new Intl.NumberFormat('vi-VN', {
  style: 'currency',
  currency: 'VND',
  maximumFractionDigits: 0,
});

const dateTimeFormatter = new Intl.DateTimeFormat('vi-VN', {
  dateStyle: 'short',
  timeStyle: 'short',
});

export function normalizeScannerValue(rawValue) {
  if (rawValue === null || rawValue === undefined) {
    return '';
  }
  return String(rawValue).replace(/[\r\n]+/g, '').trim();
}

export function formatVnd(amount) {
  if (amount === null || amount === undefined || amount === '') {
    return '—';
  }
  const numeric = typeof amount === 'number' ? amount : Number(amount);
  if (!Number.isFinite(numeric)) {
    return '—';
  }
  return vndFormatter.format(numeric);
}

export function formatDateTimeVi(isoValue) {
  if (!isoValue) {
    return '—';
  }
  const parsed = new Date(isoValue);
  if (Number.isNaN(parsed.getTime())) {
    return '—';
  }
  return dateTimeFormatter.format(parsed);
}

export function formatDateVi(dateValue) {
  if (!dateValue) {
    return '—';
  }
  const raw = String(dateValue).trim();
  const ymdMatch = raw.match(/^(\d{4})-(\d{2})-(\d{2})$/);
  if (ymdMatch) {
    return `${ymdMatch[3]}/${ymdMatch[2]}/${ymdMatch[1]}`;
  }
  const parsed = new Date(raw);
  if (Number.isNaN(parsed.getTime())) {
    return raw;
  }
  return new Intl.DateTimeFormat('vi-VN', { dateStyle: 'short' }).format(parsed);
}

/**
 * Hiển thị thời gian tương đối thân thiện tiếng Việt (xử lý đúng chuỗi UTC không hậu tố Z từ PostgreSQL).
 */
export function formatRelativeTimeVi(isoValue) {
  if (!isoValue) {
    return '—';
  }
  const raw = String(isoValue).trim();
  const normalizedIso = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?$/.test(raw)
    ? `${raw}Z`
    : raw;
  const parsed = new Date(normalizedIso);
  if (Number.isNaN(parsed.getTime())) {
    return '—';
  }
  const diffSeconds = Math.floor((Date.now() - parsed.getTime()) / 1000);
  if (diffSeconds < 60) {
    return 'Vừa xong';
  }
  const diffMinutes = Math.floor(diffSeconds / 60);
  if (diffMinutes < 60) {
    return `${diffMinutes} phút trước`;
  }
  const diffHours = Math.floor(diffMinutes / 60);
  if (diffHours < 24) {
    return `${diffHours} giờ trước`;
  }
  const diffDays = Math.floor(diffHours / 24);
  if (diffDays === 1) {
    return 'Hôm qua';
  }
  if (diffDays < 7) {
    return `${diffDays} ngày trước`;
  }
  return formatDateVi(parsed.toISOString());
}

/**
 * Cộng số tháng lịch khớp tuyệt đối với SalesService.add_calendar_months ở Backend.
 */
export function addCalendarMonthsLocal(startDate, months) {
  if (!startDate || !Number.isFinite(Number(months))) {
    return null;
  }
  const base = startDate instanceof Date ? startDate : new Date(startDate);
  if (Number.isNaN(base.getTime())) {
    return null;
  }
  const zeroBasedMonth = base.getMonth() + Number(months);
  const targetYear = base.getFullYear() + Math.floor(zeroBasedMonth / 12);
  const targetMonth = ((zeroBasedMonth % 12) + 12) % 12;
  const maxDay = new Date(targetYear, targetMonth + 1, 0).getDate();
  return new Date(targetYear, targetMonth, Math.min(base.getDate(), maxDay));
}

export function toIsoDateLocal(dateObj) {
  if (!(dateObj instanceof Date) || Number.isNaN(dateObj.getTime())) {
    return '';
  }
  const y = dateObj.getFullYear();
  const m = String(dateObj.getMonth() + 1).padStart(2, '0');
  const d = String(dateObj.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

/**
 * Thay thế các mã enum/quy tắc kỹ thuật trong thông báo API bằng chữ tiếng Việt thân thiện.
 */
export function humanizeApiMessage(rawMessage) {
  if (!rawMessage || typeof rawMessage !== 'string') {
    return '';
  }
  let text = rawMessage;
  const isWarrantyContext = /bảo hành|warranty/i.test(text);

  for (const [statusCode, meta] of Object.entries(DEVICE_STATUS_META)) {
    text = text.replace(new RegExp(`\\b${statusCode}\\b`, 'g'), meta.label);
  }
  for (const [imgCode, label] of Object.entries(IMAGE_TYPE_META)) {
    text = text.replace(new RegExp(`\\b${imgCode}\\b`, 'g'), label);
  }
  for (const [resultCode, meta] of Object.entries(INSPECTION_RESULT_STATUS_META)) {
    text = text.replace(new RegExp(`\\b${resultCode}\\b`, 'g'), meta.label.toLowerCase());
  }
  for (const [ticketCode, meta] of Object.entries(WARRANTY_TICKET_STATUS_META)) {
    if (ticketCode === 'REJECTED' && !isWarrantyContext) {
      continue;
    }
    text = text.replace(new RegExp(`\\b${ticketCode}\\b`, 'g'), meta.label);
  }
  if (!isWarrantyContext) {
    text = text.replace(/\bREJECTED\b/g, 'Không đạt');
  }
  for (const [roleCode, roleLabel] of Object.entries(ROLE_LABEL_TEXT)) {
    text = text.replace(new RegExp(`\\b${roleCode}\\b`, 'g'), roleLabel);
  }
  text = text
    .replace(/\s*\((?:BR|TR|FR|NFR)-\d+(?:\s*,\s*(?:BR|TR|FR|NFR)-\d+)*\)/gi, '')
    .replace(/\s*\(Cổng\s*\d+\)/gi, '')
    .replace(/\bCổng\s*1\b/gi, 'khâu sàng lọc đầu vào')
    .replace(/\bCổng\s*2\b/gi, 'bước thỏa thuận với người bán')
    .replace(/\bCổng\s*3\b/gi, 'bước duyệt xuất kho')
    .replace(/\b(?:BR|TR|FR|NFR)-\d+\b/gi, '')
    .replace(/\b(?:BM-01|BM-02)\b/gi, '')
    .replace(/\bCK25\b/g, 'bắt buộc')
    .replace(/\bCK\d{2}\b/g, 'kỹ thuật')
    .replace(/\bspare_parts\b/g, 'kho linh kiện')
    .replace(/\bpart_compatibilities\b/g, 'danh sách dòng máy tương thích')
    .replace(/\bdevice_models\b/g, 'danh mục dòng máy')
    .replace(/\bstock_delta\b/g, 'số lượng điều chỉnh')
    .replace(/\bstock_quantity\b/g, 'số lượng tồn kho')
    .replace(/\bmin_stock_threshold\b/g, 'ngưỡng cảnh báo tối thiểu')
    .replace(/\bpart_code\b/g, 'mã linh kiện')
    .replace(/\bunit_price\b/g, 'đơn giá')
    .replace(/\bmodel_id\b/g, 'dòng máy')
    .replace(/\bcompatibility_id\b/g, 'liên kết dòng máy')
    .replace(/\bpart_id\b/g, 'linh kiện')
    .replace(/\bsuggested_part_id\b/g, 'linh kiện đề xuất')
    .replace(/\bcriteria_id\b/g, 'hạng mục kiểm định')
    .replace(/\brecord_id\b/g, 'hồ sơ kiểm định')
    .replace(/\breplaced_by\b/g, 'xác nhận kỹ thuật viên')
    .replace(/\breplacement_history\b/g, 'lịch sử thay thế')
    .replace(/\bfinal_retail_price\b/g, 'giá bán lẻ chốt')
    .replace(/\bis_locked\b/g, 'trạng thái khóa hồ sơ')
    .replace(/\btoken QR Passport\b/gi, 'mã truy xuất QR')
    .replace(/\bQR Passport\b/gi, 'mã truy xuất QR')
    .replace(/\bqr_code\b/g, 'mã truy xuất QR')
    .replace(/\binspection_records\b/g, 'hồ sơ kiểm định')
    .replace(/\binspection_details\b/g, 'chi tiết kiểm định')
    .replace(/\bsale_price\b/g, 'giá bán')
    .replace(/\bbuyer_id\b/g, 'khách mua')
    .replace(/\binvoice_id\b/g, 'hóa đơn bán lẻ')
    .replace(/\binvoice_code\b/g, 'mã hóa đơn')
    .replace(/\bticket_id\b/g, 'phiếu bảo hành')
    .replace(/\bticket_code\b/g, 'mã phiếu bảo hành')
    .replace(/\bticket_status\b/g, 'trạng thái phiếu bảo hành')
    .replace(/\btechnician_id\b/g, 'kỹ thuật viên phụ trách')
    .replace(/\bwarranty_end_date\b/g, 'ngày hết hạn bảo hành')
    .replace(/\bresolution_note\b/g, 'kết quả xử lý')
    .replace(/\bidx_warranty_open_unique\b/g, 'quy tắc không mở trùng phiếu bảo hành')
    .replace(/\bdevice_id\b/g, 'thiết bị')
    .replace(/\buser_id\b/g, 'tài khoản nhân sự')
    .replace(/\busername\b/g, 'tên đăng nhập')
    .replace(/\bfull_name\b/g, 'họ tên nhân sự')
    .replace(/\bis_root_admin\b/g, 'quyền quản trị gốc')
    .replace(/\bROOT_ADMIN_USERNAME\b/g, 'tài khoản quản trị gốc')
    .replace(/\bROOT_ADMIN\b/g, 'Quản trị gốc')
    .replace(/\bis_active\b/g, 'trạng thái hoạt động')
    .replace(/\bnew_password\b/g, 'mật khẩu mới')
    .replace(/\bbase_market_price\b/g, 'giá tham chiếu thị trường')
    .replace(/\bmin_deduction\b/g, 'điểm trừ tối thiểu')
    .replace(/\bmax_deduction\b/g, 'điểm trừ tối đa')
    .replace(/\bpass_standard\b/g, 'tiêu chuẩn đạt')
    .replace(/\bcriteria_name\b/g, 'tên tiêu chí')
    .replace(/\bis_critical\b/g, 'mục điểm liệt')
    .replace(/\bdevice_type\b/g, 'loại thiết bị')
    .replace(/\bstorage_capacity\b/g, 'dung lượng')
    .replace(/\bSMARTPHONE\b/g, 'Điện thoại')
    .replace(/\bTABLET_SIM\b/g, 'Máy tính bảng (SIM)')
    .replace(/\binspection_criteria\b/g, 'danh mục tiêu chí kiểm định')
    .replace(/\baudit_logs\b/g, 'nhật ký hệ thống')
    .replace(/\bdate_from\b/g, 'ngày bắt đầu')
    .replace(/\bdate_to\b/g, 'ngày kết thúc')
    .replace(/\bbảng users\b/gi, 'hệ thống')
    .replace(/\busers\b/g, 'tài khoản nhân sự')
    .replace(/\bcủa bcrypt\b/gi, 'cho phép')
    .replace(/\bbcrypt\b/gi, 'mã hóa')
    .replace(/\s{2,}/g, ' ')
    .trim();
  return text;
}

const numberFormatterVi = new Intl.NumberFormat('vi-VN');

const SPEC_KEY_LABELS = {
  ram: 'RAM',
  storage: 'Dung lượng bộ nhớ',
  battery_design_mah: 'Pin thiết kế',
  battery_health: 'Dung lượng pin hiện tại',
  screen_size: 'Kích thước màn hình',
  screen: 'Màn hình',
  chipset: 'Vi xử lý',
  camera: 'Camera',
  charging: 'Sạc nhanh',
  connectivity: 'Kết nối',
  weight: 'Trọng lượng',
  os: 'Hệ điều hành',
  sim_type: 'Hỗ trợ SIM',
  sim_support: 'Hỗ trợ SIM',
  device_type: 'Loại thiết bị',
};

/**
 * Ghép hãng và tên dòng máy tự nhiên, tránh lặp tiền tố hãng (VD: "Xiaomi Xiaomi 13 Pro" -> "Xiaomi 13 Pro").
 */
export function formatDeviceModelName(brand, modelName) {
  const b = String(brand || '').trim();
  const m = String(modelName || '').trim();
  if (!b) return m;
  if (!m) return b;
  if (m.toLowerCase().startsWith(`${b.toLowerCase()} `) || m.toLowerCase() === b.toLowerCase()) {
    return m;
  }
  return `${b} ${m}`;
}

/**
 * Chuyển object thông số kỹ thuật JSON sang danh sách nhãn tiếng Việt sạch.
 */
export function formatSpecsEntries(specsJson, { excludeKeys = [] } = {}) {
  if (!specsJson || typeof specsJson !== 'object' || Array.isArray(specsJson)) {
    return [];
  }
  const excluded = new Set(excludeKeys);
  return Object.entries(specsJson)
    .filter(
      ([key, val]) =>
        !excluded.has(key) && val !== null && val !== undefined && String(val).trim() !== '',
    )
    .map(([key, val]) => {
      const label = SPEC_KEY_LABELS[key] || key.replace(/_/g, ' ');
      let formattedValue = String(val).trim();
      if (key === 'battery_design_mah' && Number.isFinite(Number(val))) {
        formattedValue = `${numberFormatterVi.format(Number(val))} mAh`;
      } else if (key === 'device_type') {
        formattedValue = DEVICE_TYPE_META[formattedValue]?.label || humanizeApiMessage(formattedValue);
      }
      return { key, label, value: formattedValue };
    });
}

/**
 * Chuẩn hóa sự kiện dòng thời gian sang tiếng Việt tự nhiên, không lộ mã enum hay bảng CSDL.
 */
export function humanizeTimelineEvent(event) {
  if (!event) {
    return null;
  }
  const meta = event.metadata && typeof event.metadata === 'object' ? event.metadata : {};
  const actorName = event.actor_name || 'Nhân sự';
  const roleLabel = event.actor_role ? ROLE_LABEL_TEXT[event.actor_role] : null;
  const actorDisplay = roleLabel ? `${actorName} (${roleLabel})` : actorName;

  switch (event.event_type) {
    case 'DEVICE_RECEIVED': {
      const receiptCode = meta.receipt_code || '';
      const imei = meta.imei_1 || '';
      return {
        id: event.event_id,
        color: '#0F766E',
        title: receiptCode ? `Tiếp nhận thiết bị (${receiptCode})` : 'Tiếp nhận thiết bị thu mua',
        description: imei
          ? `${actorDisplay} lập phiếu thu mua máy IMEI ${imei}.`
          : humanizeApiMessage(event.description),
        actorDisplay,
        occurredAt: event.occurred_at,
      };
    }
    case 'DEVICE_IMAGE_UPLOAD': {
      const angleLabel = IMAGE_TYPE_META[meta.image_type] || 'ảnh thiết bị';
      return {
        id: event.event_id,
        color: '#0284C7',
        title: `Tải lên ảnh ${angleLabel.toLowerCase()}`,
        description: `${actorDisplay} đã lưu ảnh ${angleLabel.toLowerCase()} vào hồ sơ thiết bị.`,
        actorDisplay,
        occurredAt: event.occurred_at,
      };
    }
    case 'START_INSPECTION':
    case 'INSPECTION_START':
      return {
        id: event.event_id,
        color: '#0284C7',
        title: 'Kỹ thuật viên nhận máy kiểm định',
        description: `${actorDisplay} đã khóa nhận thiết bị để bắt đầu kiểm tra kỹ thuật.`,
        actorDisplay,
        occurredAt: event.occurred_at,
      };
    case 'RELEASE_INSPECTION': {
      const holderName =
        typeof meta.previous_holder_name === 'string' && meta.previous_holder_name.trim()
          ? meta.previous_holder_name.trim()
          : '';
      const reasonText =
        typeof meta.reason === 'string' && meta.reason.trim() ? ` Lý do: ${meta.reason.trim()}` : '';
      return {
        id: event.event_id,
        color: '#D97706',
        title: 'Nhả khóa kiểm định về hàng đợi',
        description: holderName
          ? `${actorDisplay} đã nhả khóa kiểm định từ ${holderName} để chuyển máy về hàng đợi.${reasonText}`
          : `${actorDisplay} đã nhả khóa kiểm định và chuyển máy về hàng đợi.${reasonText}`,
        actorDisplay,
        occurredAt: event.occurred_at,
      };
    }
    case 'INSPECTION_RECORDED':
    case 'INSPECTION_SUBMIT': {
      const gradeLabel = OVERALL_GRADE_META[meta.overall_grade]?.label;
      const score = meta.overall_score;
      const costText =
        meta.total_replacement_cost !== undefined ? formatVnd(meta.total_replacement_cost) : null;
      const priceText =
        meta.suggested_price !== undefined && meta.suggested_price !== null
          ? formatVnd(meta.suggested_price)
          : null;
      const parts = [`${actorDisplay} hoàn tất kiểm định`];
      if (costText && costText !== '—') {
        parts.push(`chi phí linh kiện dự kiến ${costText}`);
      }
      if (priceText && priceText !== '—') {
        parts.push(`giá đề xuất ${priceText}`);
      }
      if (meta.seller_agreed === true) {
        parts.push('người bán đã đồng ý giá');
      } else if (meta.seller_agreed === false) {
        parts.push('người bán từ chối bán');
      }
      return {
        id: event.event_id,
        color: meta.overall_grade === 'REJECTED' ? '#DC2626' : '#0F766E',
        title:
          gradeLabel && score !== undefined
            ? `Hoàn tất kiểm định — ${gradeLabel} (${score}/100 điểm)`
            : 'Ghi nhận kết quả kiểm định',
        description: `${parts.join(', ')}.`,
        actorDisplay,
        occurredAt: event.occurred_at,
      };
    }
    case 'GATE1_REJECTED': {
      const score = meta.overall_score;
      return {
        id: event.event_id,
        color: '#DC2626',
        title: 'Không đạt kiểm định đầu vào — Hoàn trả khách',
        description:
          score !== undefined
            ? `Thiết bị đạt ${score}/100 điểm nhưng không đủ chuẩn thu mua nên tự động hoàn trả người bán.`
            : 'Thiết bị không đủ chuẩn thu mua sau kiểm định và đã hoàn trả người bán.',
        actorDisplay,
        occurredAt: event.occurred_at,
      };
    }
    case 'SELLER_DECISION': {
      const agreed = meta.seller_agreed === true;
      const refused = meta.seller_agreed === false;
      const priceText =
        meta.suggested_price !== undefined && meta.suggested_price !== null
          ? formatVnd(meta.suggested_price)
          : null;
      const noteText =
        typeof meta.note === 'string' && meta.note.trim() ? ` Ghi chú: ${meta.note.trim()}` : '';
      let desc = `${actorDisplay} đã cập nhật kết quả thỏa thuận với người bán.`;
      if (agreed) {
        const nextPhase = meta.requires_refurbish
          ? 'chuyển chờ duyệt xuất kho linh kiện'
          : 'chuyển chờ khóa hồ sơ (không cần thay linh kiện)';
        desc = `${actorDisplay} xác nhận người bán đồng ý mức giá ${
          priceText && priceText !== '—' ? priceText : 'đề xuất'
        }, ${nextPhase}.${noteText}`;
      } else if (refused) {
        desc = `${actorDisplay} xác nhận người bán từ chối giá thu mua, chuyển hoàn trả thiết bị cho khách.${noteText}`;
      }
      return {
        id: event.event_id,
        color: agreed ? '#15803D' : '#DC2626',
        title: agreed
          ? 'Người bán đồng ý giá thu mua'
          : refused
            ? 'Người bán từ chối giá — Hoàn trả máy'
            : 'Cập nhật thỏa thuận với người bán',
        description: desc,
        actorDisplay,
        occurredAt: event.occurred_at,
      };
    }
    case 'APPROVE_PARTS':
      return {
        id: event.event_id,
        color: '#B45309',
        title: 'Duyệt xuất kho linh kiện',
        description: `${actorDisplay} đã phê duyệt xuất linh kiện để thay thế cho thiết bị.`,
        actorDisplay,
        occurredAt: event.occurred_at,
      };
    case 'PART_REPLACED':
      return {
        id: event.event_id,
        color: '#0284C7',
        title: meta.part_code
          ? `Linh kiện thay thế (${meta.part_code})`
          : humanizeApiMessage(event.title),
        description: humanizeApiMessage(event.description),
        actorDisplay,
        occurredAt: event.occurred_at,
      };
    case 'COMPLETE_REFURBISH':
      return {
        id: event.event_id,
        color: '#15803D',
        title: 'Hoàn tất thay thế linh kiện',
        description: `${actorDisplay} xác nhận đã lắp đặt xong linh kiện và cập nhật lại điểm chất lượng.`,
        actorDisplay,
        occurredAt: event.occurred_at,
      };
    case 'INSPECTION_LOCKED':
    case 'INSPECTION_LOCK': {
      const retailPrice =
        meta.final_retail_price !== undefined && meta.final_retail_price !== null
          ? formatVnd(meta.final_retail_price)
          : null;
      return {
        id: event.event_id,
        color: '#0F766E',
        title: 'Khóa hồ sơ kiểm định & cấp tem truy xuất QR',
        description:
          retailPrice && retailPrice !== '—'
            ? `Hồ sơ kiểm định đã được khóa cố định với giá bán lẻ ${retailPrice}.`
            : 'Hồ sơ kiểm định đã được khóa cố định và cấp mã truy xuất QR.',
        actorDisplay,
        occurredAt: event.occurred_at,
      };
    }
    case 'DEVICE_MARK_READY':
    case 'MARK_READY':
      return {
        id: event.event_id,
        color: '#15803D',
        title: 'Xác nhận đã dán tem QR sẵn sàng bán',
        description: `${actorDisplay} xác nhận máy đã dán tem QR và đưa lên kệ bán lẻ.`,
        actorDisplay,
        occurredAt: event.occurred_at,
      };
    case 'DEVICE_SOLD':
    case 'SALE_INVOICE_CREATE': {
      const salePrice = meta.sale_price !== undefined ? formatVnd(meta.sale_price) : null;
      const warrantyMonths = meta.warranty_months ? `${meta.warranty_months} tháng` : '';
      const invoiceCode = meta.invoice_code || '';
      return {
        id: event.event_id,
        color: '#15803D',
        title: invoiceCode ? `Xuất hóa đơn bán lẻ (${invoiceCode})` : 'Xuất hóa đơn bán lẻ',
        description: salePrice && salePrice !== '—'
          ? `${actorDisplay} hoàn tất bán máy với giá ${salePrice}${warrantyMonths ? `, bảo hành ${warrantyMonths}` : ''}.`
          : humanizeApiMessage(event.description),
        actorDisplay,
        occurredAt: event.occurred_at,
      };
    }
    case 'WARRANTY_OPENED':
    case 'WARRANTY_TICKET_CREATE':
      return {
        id: event.event_id,
        color: '#DC2626',
        title: humanizeApiMessage(event.title) || 'Tiếp nhận phiếu bảo hành điện tử',
        description: humanizeApiMessage(event.description),
        actorDisplay,
        occurredAt: event.occurred_at,
      };
    case 'WARRANTY_CLOSED':
    case 'WARRANTY_TICKET_UPDATE':
      return {
        id: event.event_id,
        color: '#0284C7',
        title: humanizeApiMessage(event.title) || 'Cập nhật xử lý bảo hành',
        description: humanizeApiMessage(event.description),
        actorDisplay,
        occurredAt: event.occurred_at,
      };
    default:
      return {
        id: event.event_id,
        color: '#64748B',
        title: humanizeApiMessage(event.title) || 'Cập nhật hồ sơ thiết bị',
        description: `${actorDisplay} đã cập nhật thông tin hồ sơ.`,
        actorDisplay,
        occurredAt: event.occurred_at,
      };
  }
}

/**
 * Chuyển danh sách errors từ Backend ({ field, message }) sang mảng setFields cho AntD Form.
 */
export function mapApiErrorsToFormFields(errors) {
  if (!Array.isArray(errors)) {
    return [];
  }

  return errors
    .filter((item) => item && typeof item.field === 'string' && item.field.trim())
    .map((item) => {
      const normalized = item.field.trim().replace(/^body\./, '');
      const parts = normalized.split('.').filter(Boolean);
      return {
        name: parts.length === 1 ? parts[0] : parts,
        errors: [humanizeApiMessage(item.message) || 'Giá trị chưa hợp lệ'],
      };
    });
}
