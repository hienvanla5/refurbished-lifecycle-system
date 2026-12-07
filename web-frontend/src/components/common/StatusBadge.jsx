import { DEVICE_STATUS_META, OVERALL_GRADE_META } from '../../constants/deviceMeta';

const SEMANTIC_VARIANTS = {
  waiting: {
    bg: '#FFFBEB',
    border: '#FDE68A',
    text: '#92400E',
    dot: '#D97706',
  },
  processing: {
    bg: '#F0F9FF',
    border: '#BAE6FD',
    text: '#0369A1',
    dot: '#0284C7',
  },
  locked: {
    bg: '#F0FDFA',
    border: '#99F6E4',
    text: '#0F766E',
    dot: '#0D9488',
  },
  ready: {
    bg: '#ECFDF5',
    border: '#A7F3D0',
    text: '#15803D',
    dot: '#16A34A',
  },
  sold: {
    bg: '#D1FAE5',
    border: '#6EE7B7',
    text: '#065F46',
    dot: '#059669',
  },
  warranty: {
    bg: '#EEF2FF',
    border: '#C7D2FE',
    text: '#3730A3',
    dot: '#4F46E5',
  },
  returned: {
    bg: '#FEF2F2',
    border: '#FECACA',
    text: '#B91C1C',
    dot: '#DC2626',
  },
  danger: {
    bg: '#FEF2F2',
    border: '#FECACA',
    text: '#B91C1C',
    dot: '#DC2626',
  },
  neutral: {
    bg: '#F1F5F9',
    border: '#CBD5E1',
    text: '#475569',
    dot: '#64748B',
  },
  gradeA: {
    bg: '#ECFDF5',
    border: '#A7F3D0',
    text: '#15803D',
    dot: '#16A34A',
  },
  gradeB: {
    bg: '#F0FDFA',
    border: '#99F6E4',
    text: '#0F766E',
    dot: '#0D9488',
  },
  gradeC: {
    bg: '#FFFBEB',
    border: '#FDE68A',
    text: '#92400E',
    dot: '#D97706',
  },
  gradeRejected: {
    bg: '#FEF2F2',
    border: '#FECACA',
    text: '#B91C1C',
    dot: '#DC2626',
  },
};

const STATUS_TO_VARIANT = {
  PENDING_INSPECTION: 'waiting',
  INSPECTING: 'processing',
  WAITING_APPROVAL: 'waiting',
  REFURBISHING: 'processing',
  LOCKED: 'locked',
  READY_FOR_SALE: 'ready',
  SOLD: 'sold',
  IN_WARRANTY: 'warranty',
  RETURNED_TO_SELLER: 'returned',
};

const GRADE_TO_VARIANT = {
  A: 'gradeA',
  B: 'gradeB',
  C: 'gradeC',
  REJECTED: 'gradeRejected',
};

export function StatusBadge({
  status,
  grade,
  variant,
  label,
  dot,
  size = 'md',
  style,
  className = '',
  ...rest
}) {
  let resolvedVariant = variant || 'neutral';
  let resolvedLabel = label;
  let showDot = dot;

  if (status) {
    resolvedVariant = variant || STATUS_TO_VARIANT[status] || 'neutral';
    resolvedLabel = label || DEVICE_STATUS_META[status]?.label || 'Đang cập nhật';
    if (showDot === undefined) {
      showDot = true;
    }
  } else if (grade) {
    resolvedVariant = variant || GRADE_TO_VARIANT[grade] || 'neutral';
    resolvedLabel = label || OVERALL_GRADE_META[grade]?.label || 'Chưa xếp hạng';
    if (showDot === undefined) {
      showDot = false;
    }
  } else if (showDot === undefined) {
    showDot = false;
  }

  const palette = SEMANTIC_VARIANTS[resolvedVariant] || SEMANTIC_VARIANTS.neutral;

  return (
    <span
      {...rest}
      className={`status-pill ${size === 'sm' ? 'status-pill--sm' : ''} ${className}`.trim()}
      style={{
        backgroundColor: palette.bg,
        borderColor: palette.border,
        color: palette.text,
        ...style,
      }}
    >
      {showDot ? (
        <span
          className="status-pill-dot"
          style={{ backgroundColor: palette.dot }}
          aria-hidden="true"
        />
      ) : null}
      <span>{resolvedLabel}</span>
    </span>
  );
}
