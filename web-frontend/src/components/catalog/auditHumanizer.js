import {
  DEVICE_STATUS_META,
  DEVICE_TYPE_META,
  IMAGE_TYPE_META,
  OVERALL_GRADE_META,
  PAYMENT_METHOD_META,
  WARRANTY_TICKET_STATUS_META,
  formatDateVi,
  formatVnd,
  getPartCategoryMeta,
} from '../../constants/deviceMeta';
import { ROLE_META } from '../../constants/navigation';

/**
 * Bản đồ Việt hóa mã hành động nhật ký hệ thống (không bao giờ lộ UPPER_SNAKE_CASE lên UI).
 */
export const AUDIT_ACTION_META = {
  DEVICE_RECEIVE: {
    label: 'Tiếp nhận thiết bị',
    bg: '#F0FDFA',
    border: '#99F6E4',
    text: '#0F766E',
  },
  DEVICE_IMAGE_UPLOAD: {
    label: 'Tải ảnh thiết bị',
    bg: '#F0F9FF',
    border: '#BAE6FD',
    text: '#0369A1',
  },
  START_INSPECTION: {
    label: 'Nhận máy kiểm định',
    bg: '#F0F9FF',
    border: '#BAE6FD',
    text: '#0369A1',
  },
  RELEASE_INSPECTION: {
    label: 'Nhả khóa kiểm định',
    bg: '#FFFBEB',
    border: '#FDE68A',
    text: '#92400E',
  },
  INSPECTION_SUBMIT: {
    label: 'Nộp phiếu kiểm định',
    bg: '#F0FDFA',
    border: '#99F6E4',
    text: '#0F766E',
  },
  GATE1_REJECTED: {
    label: 'Loại máy không đạt chuẩn',
    bg: '#FEF2F2',
    border: '#FECACA',
    text: '#B91C1C',
  },
  SELLER_DECISION: {
    label: 'Xác nhận giá người bán',
    bg: '#FFFBEB',
    border: '#FDE68A',
    text: '#92400E',
  },
  APPROVE_PARTS: {
    label: 'Duyệt xuất kho linh kiện',
    bg: '#F0FDFA',
    border: '#99F6E4',
    text: '#0F766E',
  },
  COMPLETE_REFURBISH: {
    label: 'Hoàn tất thay linh kiện',
    bg: '#ECFDF5',
    border: '#A7F3D0',
    text: '#15803D',
  },
  INSPECTION_LOCK: {
    label: 'Khóa phiếu & cấp mã QR',
    bg: '#F0FDFA',
    border: '#99F6E4',
    text: '#0F766E',
  },
  DEVICE_MARK_READY: {
    label: 'Xác nhận sẵn sàng bán',
    bg: '#ECFDF5',
    border: '#A7F3D0',
    text: '#15803D',
  },
  SALE_INVOICE_CREATE: {
    label: 'Lập hóa đơn bán lẻ',
    bg: '#ECFDF5',
    border: '#A7F3D0',
    text: '#15803D',
  },
  WARRANTY_TICKET_CREATE: {
    label: 'Tạo phiếu bảo hành',
    bg: '#EEF2FF',
    border: '#C7D2FE',
    text: '#3730A3',
  },
  WARRANTY_TICKET_UPDATE: {
    label: 'Cập nhật phiếu bảo hành',
    bg: '#F0F9FF',
    border: '#BAE6FD',
    text: '#0369A1',
  },
  PART_CREATE: {
    label: 'Thêm linh kiện kho',
    bg: '#F0FDFA',
    border: '#99F6E4',
    text: '#0F766E',
  },
  PART_UPDATE: {
    label: 'Cập nhật kho linh kiện',
    bg: '#FFFBEB',
    border: '#FDE68A',
    text: '#92400E',
  },
  PART_COMPATIBILITY_ADD: {
    label: 'Gán tương thích linh kiện',
    bg: '#F0F9FF',
    border: '#BAE6FD',
    text: '#0369A1',
  },
  PART_COMPATIBILITY_REMOVE: {
    label: 'Gỡ tương thích linh kiện',
    bg: '#FEF2F2',
    border: '#FECACA',
    text: '#B91C1C',
  },
  USER_CREATE: {
    label: 'Tạo tài khoản nhân sự',
    bg: '#F0FDFA',
    border: '#99F6E4',
    text: '#0F766E',
  },
  USER_UPDATE: {
    label: 'Cập nhật tài khoản',
    bg: '#F0F9FF',
    border: '#BAE6FD',
    text: '#0369A1',
  },
  USER_DEACTIVATE: {
    label: 'Khóa tài khoản nhân sự',
    bg: '#FEF2F2',
    border: '#FECACA',
    text: '#B91C1C',
  },
  USER_ACTIVATE: {
    label: 'Mở khóa tài khoản',
    bg: '#ECFDF5',
    border: '#A7F3D0',
    text: '#15803D',
  },
  DEVICE_MODEL_CREATE: {
    label: 'Thêm dòng máy mới',
    bg: '#F0FDFA',
    border: '#99F6E4',
    text: '#0F766E',
  },
  DEVICE_MODEL_UPDATE: {
    label: 'Cập nhật dòng máy & giá',
    bg: '#FFFBEB',
    border: '#FDE68A',
    text: '#92400E',
  },
  CRITERIA_UPDATE: {
    label: 'Cập nhật tiêu chí kiểm định',
    bg: '#FFFBEB',
    border: '#FDE68A',
    text: '#92400E',
  },
  NOTIFICATION_READ: {
    label: 'Đánh dấu đã đọc thông báo',
    bg: '#F8FAFC',
    border: '#CBD5E1',
    text: '#475569',
  },
  NOTIFICATION_READ_ALL: {
    label: 'Đọc tất cả thông báo',
    bg: '#F8FAFC',
    border: '#CBD5E1',
    text: '#475569',
  },
};

export const AUDIT_ENTITY_META = {
  devices: 'Thiết bị',
  device_images: 'Hình ảnh thiết bị',
  device_models: 'Danh mục dòng máy',
  inspection_criteria: 'Tiêu chí kiểm định',
  inspection_records: 'Phiếu kiểm định',
  spare_parts: 'Kho linh kiện',
  part_compatibilities: 'Tương thích linh kiện',
  sales_invoices: 'Hóa đơn bán lẻ',
  warranty_tickets: 'Phiếu bảo hành',
  users: 'Tài khoản nhân sự',
  notifications: 'Thông báo nội bộ',
};

const AUDIT_FIELD_LABELS = {
  device_type: 'Loại thiết bị',
  brand: 'Hãng sản xuất',
  model_name: 'Tên dòng máy',
  model_label: 'Dòng máy',
  storage_capacity: 'Dung lượng',
  base_market_price: 'Giá tham chiếu',
  criteria_name: 'Tên tiêu chí',
  group_name: 'Nhóm kiểm định',
  pass_standard: 'Tiêu chuẩn đạt',
  min_deduction: 'Điểm trừ tối thiểu',
  max_deduction: 'Điểm trừ tối đa',
  is_critical: 'Mục điểm liệt',
  receipt_code: 'Mã phiếu tiếp nhận',
  invoice_code: 'Mã hóa đơn',
  ticket_code: 'Mã phiếu bảo hành',
  imei_1: 'IMEI 1',
  imei_2: 'IMEI 2',
  image_type: 'Góc chụp ảnh',
  from_status: 'Trạng thái trước',
  to_status: 'Trạng thái sau',
  status: 'Trạng thái',
  ticket_status: 'Trạng thái bảo hành',
  overall_score: 'Điểm sức khỏe',
  overall_grade: 'Hạng chất lượng',
  suggested_price: 'Giá thu mua đề xuất',
  final_retail_price: 'Giá bán lẻ chốt',
  sale_price: 'Giá bán lẻ',
  total_replacement_cost: 'Chi phí linh kiện',
  payment_method: 'Thanh toán',
  warranty_months: 'Thời hạn bảo hành',
  warranty_start_date: 'Ngày bắt đầu bảo hành',
  warranty_end_date: 'Ngày hết hạn bảo hành',
  seller_agreed: 'Người bán đồng ý giá',
  part_code: 'Mã linh kiện',
  part_name: 'Tên linh kiện',
  category: 'Nhóm linh kiện',
  unit_price: 'Đơn giá linh kiện',
  stock_quantity: 'Số lượng tồn kho',
  min_stock_threshold: 'Ngưỡng cảnh báo tồn',
  username: 'Tên đăng nhập',
  full_name: 'Họ tên nhân sự',
  role: 'Vai trò',
  is_active: 'Trạng thái tài khoản',
  password_reset: 'Đặt lại mật khẩu',
  note: 'Ghi chú',
  reason: 'Lý do thực hiện',
  previous_holder_name: 'Kỹ thuật viên giữ khóa trước',
  resolution_note: 'Kết quả xử lý',
  issue_description: 'Mô tả sự cố',
  phone_number: 'Số điện thoại (đã che)',
  cccd_number: 'CCCD (đã che)',
  seller_phone: 'SĐT người bán (đã che)',
  buyer_cccd: 'CCCD người mua (đã che)',
  notification_type: 'Nhóm thông báo',
  marked_count: 'Số thông báo đã đọc',
  reference_code: 'Mã tham chiếu',
  title: 'Nội dung thông báo',
};

const NOTIFICATION_TYPE_LABELS = {
  INSPECTION_REJECTED: 'Máy không đạt chuẩn',
  WARRANTY_NEW: 'Phiếu bảo hành mới',
  PART_LOW_STOCK: 'Cảnh báo tồn kho linh kiện',
};

const HIDDEN_TECHNICAL_KEYS = new Set([
  'device_id',
  'model_id',
  'record_id',
  'detail_id',
  'part_id',
  'compatibility_id',
  'invoice_id',
  'ticket_id',
  'user_id',
  'actor_id',
  'technician_id',
  'seller_id',
  'buyer_id',
  'approved_by',
  'replaced_by',
  'received_by',
  'uploaded_by',
  'client_offline_id',
  'qr_code',
  'criteria_id',
  'actor_is_root_admin',
  'target_is_root_admin',
  'requires_refurbish',
  'notification_id',
  'notification_ids',
  'part_stocks',
  'previous_holder_id',
]);

const CURRENCY_KEYS = new Set([
  'base_market_price',
  'suggested_price',
  'final_retail_price',
  'sale_price',
  'total_replacement_cost',
  'unit_price',
  'unit_cost_snapshot',
]);

const UUID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const CRITERIA_CODE_PATTERN = /^CK\d{2}$/i;

export function getAuditActionMeta(actionCode) {
  const key = String(actionCode || '').trim().toUpperCase();
  if (AUDIT_ACTION_META[key]) {
    return AUDIT_ACTION_META[key];
  }
  return {
    label: 'Thao tác hệ thống',
    bg: '#F1F5F9',
    border: '#CBD5E1',
    text: '#475569',
  };
}

export function getAuditEntityLabel(entityName) {
  const key = String(entityName || '').trim().toLowerCase();
  return AUDIT_ENTITY_META[key] || 'Dữ liệu hệ thống';
}

export function formatAuditValue(fieldKey, value) {
  if (value === null || value === undefined || value === '') {
    return '—';
  }
  if (typeof value === 'boolean') {
    if (fieldKey === 'is_active') {
      return value ? 'Đang hoạt động' : 'Đã khóa';
    }
    if (fieldKey === 'is_critical') {
      return value ? 'Điểm liệt' : 'Tiêu chuẩn';
    }
    if (fieldKey === 'seller_agreed') {
      return value ? 'Đồng ý' : 'Từ chối';
    }
    return value ? 'Có' : 'Không';
  }
  if (CURRENCY_KEYS.has(fieldKey)) {
    return formatVnd(value);
  }
  if (fieldKey === 'warranty_months' && Number.isFinite(Number(value))) {
    return `${Number(value)} tháng`;
  }
  if (
    (fieldKey === 'min_deduction' || fieldKey === 'max_deduction') &&
    Number.isFinite(Number(value))
  ) {
    return `${Number(value)} điểm`;
  }
  if (fieldKey === 'overall_score' && Number.isFinite(Number(value))) {
    return `${Number(value)}/100 điểm`;
  }
  if (fieldKey === 'warranty_start_date' || fieldKey === 'warranty_end_date') {
    return formatDateVi(value);
  }
  if (fieldKey === 'device_type' && DEVICE_TYPE_META[value]) {
    return DEVICE_TYPE_META[value].label;
  }
  if (fieldKey === 'role' && ROLE_META[value]) {
    return ROLE_META[value].label;
  }
  if (fieldKey === 'overall_grade' && OVERALL_GRADE_META[value]) {
    return OVERALL_GRADE_META[value].label;
  }
  if (fieldKey === 'payment_method' && PAYMENT_METHOD_META[value]) {
    return PAYMENT_METHOD_META[value];
  }
  if (fieldKey === 'image_type' && IMAGE_TYPE_META[value]) {
    return IMAGE_TYPE_META[value];
  }
  if (fieldKey === 'category') {
    return getPartCategoryMeta(value).label;
  }
  if (fieldKey === 'notification_type' && NOTIFICATION_TYPE_LABELS[value]) {
    return NOTIFICATION_TYPE_LABELS[value];
  }
  if (fieldKey === 'marked_count' && Number.isFinite(Number(value))) {
    return `${Number(value)} thông báo`;
  }
  if (
    (fieldKey === 'from_status' || fieldKey === 'to_status' || fieldKey === 'status') &&
    DEVICE_STATUS_META[value]
  ) {
    return DEVICE_STATUS_META[value].label;
  }
  if (
    (fieldKey === 'from_status' || fieldKey === 'to_status' || fieldKey === 'ticket_status') &&
    WARRANTY_TICKET_STATUS_META[value]
  ) {
    return WARRANTY_TICKET_STATUS_META[value].label;
  }
  if (fieldKey === 'username') {
    return `@${value}`;
  }
  if (Array.isArray(value)) {
    return `${value.length} mục`;
  }
  if (typeof value === 'object') {
    return 'Chi tiết kèm theo';
  }
  const strVal = String(value);
  if (UUID_PATTERN.test(strVal)) {
    return 'Hồ sơ hệ thống';
  }
  if (CRITERIA_CODE_PATTERN.test(strVal)) {
    return `Mục #${strVal.slice(2)}`;
  }
  return strVal;
}

/**
 * Tách payload_json thành các dòng dễ đọc bằng tiếng Việt (loại bỏ hoàn toàn UUID & khóa kỹ thuật).
 */
export function buildAuditDetailRows(payloadJson) {
  if (!payloadJson || typeof payloadJson !== 'object' || Array.isArray(payloadJson)) {
    return [];
  }

  const rows = [];

  if (payloadJson.changes && typeof payloadJson.changes === 'object') {
    Object.entries(payloadJson.changes).forEach(([fieldKey, diff]) => {
      if (HIDDEN_TECHNICAL_KEYS.has(fieldKey)) {
        return;
      }
      const label = AUDIT_FIELD_LABELS[fieldKey] || fieldKey.replace(/_/g, ' ');
      if (diff && typeof diff === 'object' && ('before' in diff || 'after' in diff)) {
        rows.push({
          key: `change-${fieldKey}`,
          label,
          before: formatAuditValue(fieldKey, diff.before),
          after: formatAuditValue(fieldKey, diff.after),
          isDiff: true,
        });
      } else {
        rows.push({
          key: `change-${fieldKey}`,
          label,
          value: formatAuditValue(fieldKey, diff),
          isDiff: false,
        });
      }
    });
  }

  Object.entries(payloadJson).forEach(([fieldKey, val]) => {
    if (fieldKey === 'changes' || HIDDEN_TECHNICAL_KEYS.has(fieldKey)) {
      return;
    }
    if (val === null || val === undefined || val === '') {
      return;
    }
    const label = AUDIT_FIELD_LABELS[fieldKey];
    if (!label) {
      return;
    }
    rows.push({
      key: `meta-${fieldKey}`,
      label,
      value: formatAuditValue(fieldKey, val),
      isDiff: false,
    });
  });

  return rows;
}

/**
 * Sinh 1 dòng tóm tắt ngắn gọn tiếng Việt cho cột "Nội dung thay đổi" của bảng Nhật ký.
 */
export function summarizeAuditLogItem(item) {
  const payload = item?.payload_json;
  if (!payload || typeof payload !== 'object') {
    return getAuditActionMeta(item?.action).label;
  }

  const parts = [];
  if (payload.model_label) {
    parts.push(String(payload.model_label));
  } else if (payload.brand && payload.model_name) {
    parts.push(
      [payload.brand, payload.model_name, payload.storage_capacity].filter(Boolean).join(' '),
    );
  }
  if (payload.criteria_name) {
    parts.push(String(payload.criteria_name));
  }
  if (payload.receipt_code) {
    parts.push(`Phiếu ${payload.receipt_code}`);
  }
  if (payload.invoice_code) {
    parts.push(`Hóa đơn ${payload.invoice_code}`);
  }
  if (payload.ticket_code) {
    parts.push(`Phiếu ${payload.ticket_code}`);
  }
  if (payload.part_code) {
    parts.push(
      payload.part_name ? `${payload.part_code} · ${payload.part_name}` : String(payload.part_code),
    );
  }
  if (payload.username && (item?.entity_name === 'users' || !parts.length)) {
    parts.push(payload.full_name ? `${payload.full_name} (@${payload.username})` : `@${payload.username}`);
  }

  const changes = payload.changes;
  if (changes && typeof changes === 'object') {
    const changeFragments = Object.entries(changes)
      .filter(([key]) => !HIDDEN_TECHNICAL_KEYS.has(key))
      .slice(0, 2)
      .map(([key, diff]) => {
        const label = AUDIT_FIELD_LABELS[key] || key.replace(/_/g, ' ');
        if (diff && typeof diff === 'object' && 'before' in diff && 'after' in diff) {
          return `${label}: ${formatAuditValue(key, diff.before)} → ${formatAuditValue(key, diff.after)}`;
        }
        return `${label}: ${formatAuditValue(key, diff)}`;
      });
    if (changeFragments.length > 0) {
      parts.push(changeFragments.join('; '));
    }
  } else if (payload.base_market_price !== undefined) {
    parts.push(`Giá tham chiếu ${formatVnd(payload.base_market_price)}`);
  } else if (payload.from_status && payload.to_status) {
    parts.push(
      `${formatAuditValue('from_status', payload.from_status)} → ${formatAuditValue('to_status', payload.to_status)}`,
    );
  } else if (payload.final_retail_price !== undefined) {
    parts.push(`Giá bán lẻ ${formatVnd(payload.final_retail_price)}`);
  } else if (payload.sale_price !== undefined) {
    parts.push(`Giá bán ${formatVnd(payload.sale_price)}`);
  }

  if (parts.length > 0) {
    return parts.join(' — ');
  }

  return getAuditActionMeta(item?.action).label;
}
