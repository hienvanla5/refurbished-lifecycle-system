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
    bg: '#FEF3C7',
    text: '#92400E',
  },
  INSPECTING: {
    label: 'Đang kiểm định',
    tagColor: 'processing',
    bg: '#E0F2FE',
    text: '#075985',
  },
  WAITING_APPROVAL: {
    label: 'Chờ duyệt xuất kho',
    tagColor: 'orange',
    bg: '#FFEDD5',
    text: '#9A3412',
  },
  REFURBISHING: {
    label: 'Đang thay linh kiện',
    tagColor: 'warning',
    bg: '#FEF9C3',
    text: '#854D0E',
  },
  LOCKED: {
    label: 'Đã khóa phiếu',
    tagColor: 'cyan',
    bg: '#CCFBF1',
    text: '#115E59',
  },
  READY_FOR_SALE: {
    label: 'Sẵn sàng bán',
    tagColor: 'success',
    bg: '#DCFCE7',
    text: '#166534',
  },
  SOLD: {
    label: 'Đã bán lẻ',
    tagColor: 'green',
    bg: '#D1FAE5',
    text: '#065F46',
  },
  IN_WARRANTY: {
    label: 'Đang bảo hành',
    tagColor: 'error',
    bg: '#FEE2E2',
    text: '#991B1B',
  },
  RETURNED_TO_SELLER: {
    label: 'Đã hoàn trả khách',
    tagColor: 'default',
    bg: '#F1F5F9',
    text: '#475569',
  },
};

export const REQUIRED_IMAGE_ANGLE_META = {
  FRONT: 'Mặt trước',
  BACK: 'Mặt sau',
  LEFT_EDGE: 'Cạnh trái',
  RIGHT_EDGE: 'Cạnh phải',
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

/**
 * Thay thế các mã enum/quy tắc kỹ thuật trong thông báo API bằng chữ tiếng Việt thân thiện.
 */
export function humanizeApiMessage(rawMessage) {
  if (!rawMessage || typeof rawMessage !== 'string') {
    return '';
  }
  let text = rawMessage;
  for (const [statusCode, meta] of Object.entries(DEVICE_STATUS_META)) {
    text = text.replace(new RegExp(`\\b${statusCode}\\b`, 'g'), meta.label);
  }
  text = text.replace(/\s*\((?:BR|TR|FR|NFR)-\d+\)/gi, '').trim();
  return text;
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
