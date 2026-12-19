import { Alert, Button, Card, Empty, Segmented, Skeleton, Table, Tag, Typography } from 'antd';
import {
  AlertTriangle,
  ArrowUpRight,
  BarChart3,
  CheckCircle2,
  Package,
  RefreshCw,
  ShieldCheck,
  Smartphone,
  TrendingUp,
  Wallet,
  X,
} from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  LabelList,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

import { dashboardApi } from '../api/dashboardApi';
import { LinkButton } from '../components/common/LinkButton';
import { StatusBadge } from '../components/common/StatusBadge';
import {
  DEVICE_STATUS_META,
  OVERALL_GRADE_META,
  PAYMENT_METHOD_META,
  STOCK_WARNING_META,
  formatDateTimeVi,
  formatVnd,
  getPartCategoryMeta,
  humanizeApiMessage,
} from '../constants/deviceMeta';
import { useDevFixtureModule } from '../hooks/useDevFixtureModule';

const loadDashboardDevFixtures = () =>
  import.meta.env.DEV
    ? import('../components/dashboard/dashboardDevFixtures')
    : Promise.resolve(null);

const { Title, Text } = Typography;

const intFormatter = new Intl.NumberFormat('vi-VN');
const decimalFormatter = new Intl.NumberFormat('vi-VN', {
  minimumFractionDigits: 0,
  maximumFractionDigits: 1,
});

const GRADE_CHART_COLORS = {
  A: '#16A34A',
  B: '#0F766E',
  C: '#D97706',
  REJECTED: '#DC2626',
};

const PAYMENT_METHOD_BAR_COLORS = {
  BANK_TRANSFER: '#0F766E',
  CASH: '#0284C7',
  CARD: '#D97706',
};

const PRESET_PERIOD_OPTIONS = [
  { key: 'all', label: 'Toàn thời gian', days: null },
  { key: '7d', label: '7 ngày', days: 7 },
  { key: '30d', label: '30 ngày', days: 30 },
  { key: '90d', label: '90 ngày', days: 90 },
];

const DEV_BREAKUI_OPTIONS = [
  { label: 'Dữ liệu thật', value: 'live' },
  { label: 'Số lớn & tên dài', value: 'worst' },
  { label: 'Chưa có dữ liệu', value: 'empty' },
  { label: '1 giao dịch', value: 'one' },
];

const FAILURE_METRIC_OPTIONS = [
  { label: '% phiếu lỗi', value: 'records' },
  { label: '% mục lỗi', value: 'checks' },
];

function toIsoDate(dateObj) {
  const year = dateObj.getFullYear();
  const month = String(dateObj.getMonth() + 1).padStart(2, '0');
  const day = String(dateObj.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
}

function formatDateDdMmYyyy(isoDate) {
  if (!isoDate) {
    return '';
  }
  const parts = String(isoDate).split('-');
  if (parts.length !== 3) {
    return isoDate;
  }
  return `${parts[2]}/${parts[1]}/${parts[0]}`;
}

function formatCompactVndAxis(value) {
  const numeric = Number(value || 0);
  if (!Number.isFinite(numeric) || numeric === 0) {
    return '0';
  }
  if (numeric >= 1_000_000_000) {
    return `${decimalFormatter.format(numeric / 1_000_000_000)} tỷ`;
  }
  if (numeric >= 1_000_000) {
    return `${decimalFormatter.format(numeric / 1_000_000)} tr`;
  }
  if (numeric >= 1_000) {
    return `${decimalFormatter.format(numeric / 1_000)} k`;
  }
  return intFormatter.format(numeric);
}

function formatPercentVi(value) {
  const numeric = Number(value || 0);
  if (!Number.isFinite(numeric)) {
    return '0%';
  }
  return `${decimalFormatter.format(numeric)}%`;
}

function getFailureBarColor(percent) {
  if (percent >= 35) {
    return '#DC2626';
  }
  if (percent >= 15) {
    return '#D97706';
  }
  return '#0F766E';
}

function RevenueTooltip({ active, payload, label }) {
  if (!active || !payload || payload.length === 0) {
    return null;
  }
  const point = payload[0]?.payload;
  if (!point) {
    return null;
  }
  return (
    <div className="dashboard-chart-tooltip">
      <div className="dashboard-chart-tooltip-title">Kỳ {label}</div>
      <div className="dashboard-chart-tooltip-row">
        <span>Doanh thu</span>
        <strong className="tabular-nums">{formatVnd(point.revenueNumber)}</strong>
      </div>
      <div className="dashboard-chart-tooltip-row">
        <span>Hóa đơn bán lẻ</span>
        <strong className="tabular-nums">{intFormatter.format(point.invoices_count)} đơn</strong>
      </div>
      <div className="dashboard-chart-tooltip-row">
        <span>Đơn trung bình</span>
        <strong className="tabular-nums">{formatVnd(point.averageOrderNumber)}</strong>
      </div>
    </div>
  );
}

function GradeTooltip({ active, payload }) {
  if (!active || !payload || payload.length === 0) {
    return null;
  }
  const item = payload[0]?.payload;
  if (!item) {
    return null;
  }
  return (
    <div className="dashboard-chart-tooltip">
      <div className="dashboard-chart-tooltip-title">{item.label}</div>
      <div className="dashboard-chart-tooltip-row">
        <span>Số phiếu</span>
        <strong className="tabular-nums">
          {intFormatter.format(item.count)} ({formatPercentVi(item.percentage)})
        </strong>
      </div>
      {item.average_score !== null && item.average_score !== undefined ? (
        <div className="dashboard-chart-tooltip-row">
          <span>Điểm trung bình</span>
          <strong className="tabular-nums">{decimalFormatter.format(item.average_score)}/100</strong>
        </div>
      ) : null}
    </div>
  );
}

function FailureGroupTooltip({ active, payload }) {
  if (!active || !payload || payload.length === 0) {
    return null;
  }
  const item = payload[0]?.payload;
  if (!item) {
    return null;
  }
  return (
    <div className="dashboard-chart-tooltip">
      <div className="dashboard-chart-tooltip-title">{item.group_name}</div>
      <div className="dashboard-chart-tooltip-row">
        <span>Phiếu có lỗi nhóm này</span>
        <strong className="tabular-nums">
          {intFormatter.format(item.affected_records_count)} (
          {formatPercentVi(item.affected_records_rate_percent)})
        </strong>
      </div>
      <div className="dashboard-chart-tooltip-row">
        <span>Tỷ lệ lượt không đạt</span>
        <strong className="tabular-nums">{formatPercentVi(item.defect_rate_percent)}</strong>
      </div>
      <div className="dashboard-chart-tooltip-row">
        <span>Có hao mòn / Cần thay</span>
        <strong className="tabular-nums">
          {intFormatter.format(item.degraded_count)} / {intFormatter.format(item.fail_replace_count)}
        </strong>
      </div>
      {item.defect_count > 0 ? (
        <div className="dashboard-chart-tooltip-row">
          <span>Điểm trừ trung bình</span>
          <strong className="tabular-nums">-{decimalFormatter.format(item.average_deducted_points)} điểm</strong>
        </div>
      ) : null}
    </div>
  );
}

function StockLevelPill({ level }) {
  const meta = STOCK_WARNING_META[level] || STOCK_WARNING_META.LOW_STOCK;
  const dotColor = level === 'OUT_OF_STOCK' ? '#DC2626' : '#D97706';
  const borderColor = level === 'OUT_OF_STOCK' ? '#FECACA' : '#FDE68A';
  return (
    <span
      className="status-pill status-pill--sm"
      style={{
        backgroundColor: meta.bg,
        borderColor,
        color: meta.text,
      }}
    >
      <span className="status-pill-dot" style={{ backgroundColor: dotColor }} />
      {meta.label}
    </span>
  );
}

export function DashboardPage() {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();

  const devDataMode = import.meta.env.DEV ? searchParams.get('data') || 'live' : 'live';
  const showDevSwitcher = import.meta.env.DEV && searchParams.get('dev') === '1';
  const dashboardDevFixtures = useDevFixtureModule(
    devDataMode !== 'live',
    loadDashboardDevFixtures,
  );

  const [activePreset, setActivePreset] = useState('all');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [failureMetric, setFailureMetric] = useState('records');
  const [reloadTick, setReloadTick] = useState(0);

  const [state, setState] = useState({
    loading: true,
    data: null,
    error: null,
  });

  const dateValidationError = useMemo(() => {
    if (dateFrom && dateTo && dateFrom > dateTo) {
      return 'Ngày bắt đầu không được lớn hơn ngày kết thúc.';
    }
    return null;
  }, [dateFrom, dateTo]);

  const handlePresetClick = useCallback((preset) => {
    setActivePreset(preset.key);
    if (preset.days === null) {
      setDateFrom('');
      setDateTo('');
      return;
    }
    const today = new Date();
    const start = new Date(today);
    start.setDate(today.getDate() - (preset.days - 1));
    setDateFrom(toIsoDate(start));
    setDateTo(toIsoDate(today));
  }, []);

  const handleDateFromChange = useCallback((event) => {
    setActivePreset('custom');
    setDateFrom(event.target.value);
  }, []);

  const handleDateToChange = useCallback((event) => {
    setActivePreset('custom');
    setDateTo(event.target.value);
  }, []);

  const handleClearDates = useCallback(() => {
    setActivePreset('all');
    setDateFrom('');
    setDateTo('');
  }, []);

  const handleDevModeChange = useCallback(
    (nextMode) => {
      const next = new URLSearchParams(searchParams);
      if (nextMode === 'live') {
        next.delete('data');
      } else {
        next.set('data', nextMode);
      }
      setSearchParams(next, { replace: true });
    },
    [searchParams, setSearchParams],
  );

  useEffect(() => {
    if (devDataMode !== 'live') {
      return undefined;
    }
    if (dateValidationError) {
      return undefined;
    }

    let cancelled = false;
    async function loadStats() {
      setState((prev) => ({ ...prev, loading: true, error: null }));
      try {
        const result = await dashboardApi.getStats(
          {
            dateFrom: dateFrom || undefined,
            dateTo: dateTo || undefined,
            lowStockLimit: 20,
          },
          { skipGlobalErrorHandler: true },
        );
        if (!cancelled) {
          setState({ loading: false, data: result?.data ?? null, error: null });
        }
      } catch (err) {
        if (!cancelled) {
          setState((prev) => ({
            loading: false,
            data: prev.data,
            error: humanizeApiMessage(err?.message) || 'Không thể tải dữ liệu thống kê vận hành.',
          }));
        }
      }
    }

    loadStats();
    return () => {
      cancelled = true;
    };
  }, [dateFrom, dateTo, dateValidationError, devDataMode, reloadTick]);

  const effectiveStats = useMemo(() => {
    if (devDataMode === 'worst') {
      return dashboardDevFixtures?.WORST_CASE_DASHBOARD_STATS ?? null;
    }
    if (devDataMode === 'empty') {
      return dashboardDevFixtures?.EMPTY_DASHBOARD_STATS ?? null;
    }
    if (devDataMode === 'one') {
      return dashboardDevFixtures?.SINGLE_TX_DASHBOARD_STATS ?? null;
    }
    return state.data;
  }, [dashboardDevFixtures, devDataMode, state.data]);

  const isLoading = devDataMode === 'live' && state.loading && !effectiveStats;
  const isRefreshing = devDataMode === 'live' && state.loading && Boolean(effectiveStats);

  const revenueChartData = useMemo(() => {
    if (!effectiveStats?.revenue_series) {
      return [];
    }
    return effectiveStats.revenue_series.map((point) => ({
      ...point,
      revenueNumber: Number(point.revenue || 0),
      averageOrderNumber: Number(point.average_order_value || 0),
    }));
  }, [effectiveStats]);

  const gradeChartData = useMemo(() => {
    if (!effectiveStats?.grade_breakdown) {
      return [];
    }
    return effectiveStats.grade_breakdown.map((item) => {
      const meta = OVERALL_GRADE_META[item.grade] || { label: item.grade };
      return {
        ...item,
        label: meta.label,
        color: GRADE_CHART_COLORS[item.grade] || '#64748B',
      };
    });
  }, [effectiveStats]);

  const activeGradeSlices = useMemo(
    () => gradeChartData.filter((item) => item.count > 0),
    [gradeChartData],
  );

  const failureChartData = useMemo(() => {
    if (!effectiveStats?.criteria_group_failure_rates) {
      return [];
    }
    return effectiveStats.criteria_group_failure_rates
      .map((item) => {
        const rate =
          failureMetric === 'records'
            ? Number(item.affected_records_rate_percent || 0)
            : Number(item.defect_rate_percent || 0);
        return {
          ...item,
          displayRate: rate,
          barColor: getFailureBarColor(rate),
        };
      })
      .sort((a, b) => b.displayRate - a.displayRate);
  }, [effectiveStats, failureMetric]);

  const hasAnyDefectData = useMemo(
    () => failureChartData.some((item) => item.total_checks > 0),
    [failureChartData],
  );

  const periodCaption = useMemo(() => {
    if (!effectiveStats?.period) {
      return 'Toàn thời gian';
    }
    const { date_from: fromVal, date_to: toVal, is_filtered: isFiltered } = effectiveStats.period;
    if (!isFiltered) {
      return 'Toàn thời gian';
    }
    if (fromVal && toVal) {
      return `${formatDateDdMmYyyy(fromVal)} – ${formatDateDdMmYyyy(toVal)}`;
    }
    if (fromVal) {
      return `Từ ${formatDateDdMmYyyy(fromVal)}`;
    }
    return `Đến ${formatDateDdMmYyyy(toVal)}`;
  }, [effectiveStats]);

  const lowStockColumns = useMemo(
    () => [
      {
        title: 'Linh kiện',
        key: 'part',
        width: '40%',
        render: (_, record) => {
          const catMeta = getPartCategoryMeta(record.category);
          return (
            <div style={{ minWidth: 0 }}>
              <div
                style={{
                  fontWeight: 600,
                  color: 'var(--text-primary)',
                  overflowWrap: 'anywhere',
                  lineHeight: 1.4,
                }}
              >
                {record.part_name}
              </div>
              <div
                style={{
                  display: 'flex',
                  flexWrap: 'wrap',
                  alignItems: 'center',
                  gap: 8,
                  marginTop: 4,
                }}
              >
                <span className="mono-code" style={{ fontSize: 12.5, color: 'var(--text-secondary)' }}>
                  {record.part_code}
                </span>
                <Tag color={catMeta.tagColor} style={{ margin: 0 }}>
                  {catMeta.label}
                </Tag>
              </div>
            </div>
          );
        },
      },
      {
        title: 'Đơn giá',
        dataIndex: 'unit_price',
        key: 'unit_price',
        align: 'right',
        width: '17%',
        render: (val) => (
          <span className="tabular-nums" style={{ fontWeight: 500, whiteSpace: 'nowrap' }}>
            {formatVnd(val)}
          </span>
        ),
      },
      {
        title: 'Tồn / Ngưỡng',
        key: 'stock',
        align: 'right',
        width: '15%',
        render: (_, record) => (
          <div className="tabular-nums" style={{ whiteSpace: 'nowrap' }}>
            <strong
              style={{
                color: record.stock_quantity === 0 ? '#DC2626' : '#B45309',
                fontSize: 15,
              }}
            >
              {intFormatter.format(record.stock_quantity)}
            </strong>
            <span style={{ color: 'var(--text-muted)' }}>
              {' '}
              / {intFormatter.format(record.min_stock_threshold)}
            </span>
            {record.deficit_quantity > 0 ? (
              <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
                Thiếu {intFormatter.format(record.deficit_quantity)}
              </div>
            ) : null}
          </div>
        ),
      },
      {
        title: 'Mức cảnh báo',
        dataIndex: 'stock_warning_level',
        key: 'stock_warning_level',
        width: '15%',
        render: (level) => <StockLevelPill level={level} />,
      },
      {
        title: 'Thao tác',
        key: 'action',
        align: 'right',
        width: '13%',
        render: () => (
          <LinkButton to="/admin/parts" size="small" type="default">
            Nhập kho
          </LinkButton>
        ),
      },
    ],
    [],
  );

  const kpi = effectiveStats?.kpi;

  return (
    <div className="dashboard-page-stack">
      {/* Đầu trang & Bộ lọc khoảng thời gian */}
      <div className="dashboard-header-block">
        <div className="dashboard-header-top">
          <div style={{ minWidth: 0 }}>
            <Title level={3} style={{ margin: 0, letterSpacing: '-0.02em', lineHeight: 1.25 }}>
              Thống kê vận hành
            </Title>
            <Text type="secondary" style={{ display: 'block', marginTop: 4, fontSize: 14 }}>
              Theo dõi doanh thu bán lẻ, tiến độ vòng đời, nhóm lỗi kiểm định và linh kiện cần nhập kho.
            </Text>
          </div>
          <Button
            icon={<RefreshCw size={15} aria-hidden="true" />}
            loading={isRefreshing}
            onClick={() => setReloadTick((prev) => prev + 1)}
          >
            Làm mới
          </Button>
        </div>

        <div className="dashboard-filter-toolbar">
          <div className="dashboard-preset-group" role="group" aria-label="Chọn nhanh khoảng thời gian">
            {PRESET_PERIOD_OPTIONS.map((preset) => (
              <button
                key={preset.key}
                type="button"
                className={`warranty-filter-pill${activePreset === preset.key ? ' is-active' : ''}`}
                aria-pressed={activePreset === preset.key}
                onClick={() => handlePresetClick(preset)}
              >
                {preset.label}
              </button>
            ))}
          </div>

          <div className="dashboard-date-range-row">
            <label className="dashboard-date-field">
              <span className="dashboard-date-label">Từ ngày</span>
              <input
                type="date"
                aria-label="Từ ngày"
                className="dashboard-date-input"
                value={dateFrom}
                onChange={handleDateFromChange}
              />
            </label>
            <label className="dashboard-date-field">
              <span className="dashboard-date-label">Đến ngày</span>
              <input
                type="date"
                aria-label="Đến ngày"
                className="dashboard-date-input"
                value={dateTo}
                onChange={handleDateToChange}
              />
            </label>
            {dateFrom || dateTo ? (
              <Button icon={<X size={14} aria-hidden="true" />} onClick={handleClearDates}>
                Xóa lọc
              </Button>
            ) : null}
          </div>
        </div>
      </div>

      {showDevSwitcher ? (
        <div className="dashboard-dev-bar">
          <Text style={{ fontSize: 12.5, fontWeight: 600, color: 'var(--text-secondary)' }}>
            Chế độ kiểm thử dữ liệu biên:
          </Text>
          <div className="intake-segmented-wrap">
            <Segmented
              size="small"
              options={DEV_BREAKUI_OPTIONS}
              value={devDataMode}
              onChange={handleDevModeChange}
            />
          </div>
        </div>
      ) : null}

      {dateValidationError ? (
        <Alert
          type="warning"
          showIcon
          title={dateValidationError}
          action={
            <Button size="small" onClick={handleClearDates}>
              Đặt lại
            </Button>
          }
        />
      ) : null}

      {devDataMode === 'live' && state.error ? (
        <Alert
          type="error"
          showIcon
          title={state.error}
          action={
            <Button size="small" onClick={() => setReloadTick((prev) => prev + 1)}>
              Thử lại
            </Button>
          }
        />
      ) : null}

      {isLoading ? (
        <div className="dashboard-skeleton-stack">
          <div className="dashboard-kpi-grid">
            {[1, 2, 3, 4].map((idx) => (
              <Card key={idx} className="app-card">
                <Skeleton active paragraph={{ rows: 2 }} title={{ width: '55%' }} />
              </Card>
            ))}
          </div>
          <div className="dashboard-charts-primary-grid">
            <Card className="app-card">
              <Skeleton active paragraph={{ rows: 6 }} />
            </Card>
            <Card className="app-card">
              <Skeleton active paragraph={{ rows: 6 }} />
            </Card>
          </div>
        </div>
      ) : effectiveStats && kpi ? (
        <>
          {/* Hàng 1: 4 thẻ KPI trọng tâm */}
          <div className="dashboard-kpi-grid">
            <button
              type="button"
              className="dashboard-kpi-card interactive-surface"
              onClick={() => navigate('/admin/sales')}
            >
              <div className="dashboard-kpi-head">
                <span className="dashboard-kpi-label">Doanh thu bán lẻ</span>
                <span className="dashboard-kpi-icon" style={{ backgroundColor: '#F0FDFA', color: '#0F766E' }}>
                  <Wallet size={18} aria-hidden="true" />
                </span>
              </div>
              <div
                className="dashboard-kpi-value tabular-nums"
                title={formatVnd(kpi.total_revenue)}
              >
                {formatVnd(kpi.total_revenue)}
              </div>
              <div className="dashboard-kpi-meta tabular-nums">
                {kpi.sold_invoices_count > 0
                  ? `${intFormatter.format(kpi.sold_invoices_count)} hóa đơn · TB ${formatVnd(kpi.average_order_value)}`
                  : 'Chưa phát sinh hóa đơn trong kỳ'}
              </div>
            </button>

            <button
              type="button"
              className="dashboard-kpi-card interactive-surface"
              onClick={() => navigate('/admin/devices')}
            >
              <div className="dashboard-kpi-head">
                <span className="dashboard-kpi-label">Thiết bị tiếp nhận</span>
                <span className="dashboard-kpi-icon" style={{ backgroundColor: '#F0F9FF', color: '#0369A1' }}>
                  <Smartphone size={18} aria-hidden="true" />
                </span>
              </div>
              <div className="dashboard-kpi-value tabular-nums">
                {intFormatter.format(kpi.total_devices)} máy
              </div>
              <div className="dashboard-kpi-meta tabular-nums">
                {intFormatter.format(kpi.in_progress_devices)} đang xử lý ·{' '}
                {intFormatter.format(kpi.ready_for_sale_devices)} sẵn sàng bán
              </div>
            </button>

            <button
              type="button"
              className="dashboard-kpi-card interactive-surface"
              onClick={() => navigate('/admin/approvals')}
            >
              <div className="dashboard-kpi-head">
                <span className="dashboard-kpi-label">Tỷ lệ đạt kiểm định</span>
                <span className="dashboard-kpi-icon" style={{ backgroundColor: '#ECFDF5', color: '#15803D' }}>
                  <ShieldCheck size={18} aria-hidden="true" />
                </span>
              </div>
              <div className="dashboard-kpi-value tabular-nums">
                {kpi.total_inspections > 0 ? formatPercentVi(kpi.pass_rate_percent) : '—'}
              </div>
              <div className="dashboard-kpi-meta tabular-nums">
                {kpi.total_inspections > 0
                  ? `Điểm TB ${decimalFormatter.format(kpi.average_inspection_score ?? 0)}/100 · ${intFormatter.format(kpi.total_inspections)} phiếu`
                  : 'Chưa có phiếu kiểm định trong kỳ'}
              </div>
            </button>

            <button
              type="button"
              className={`dashboard-kpi-card interactive-surface${
                kpi.out_of_stock_parts_count > 0
                  ? ' is-danger'
                  : kpi.low_stock_parts_count > 0
                    ? ' is-warning'
                    : ''
              }`}
              onClick={() => navigate('/admin/parts')}
            >
              <div className="dashboard-kpi-head">
                <span className="dashboard-kpi-label">Cảnh báo kho & hậu mãi</span>
                <span
                  className="dashboard-kpi-icon"
                  style={{
                    backgroundColor:
                      kpi.out_of_stock_parts_count > 0
                        ? '#FEF2F2'
                        : kpi.low_stock_parts_count > 0
                          ? '#FFFBEB'
                          : '#F0FDF4',
                    color:
                      kpi.out_of_stock_parts_count > 0
                        ? '#DC2626'
                        : kpi.low_stock_parts_count > 0
                          ? '#B45309'
                          : '#15803D',
                  }}
                >
                  {kpi.low_stock_parts_count > 0 ? (
                    <AlertTriangle size={18} aria-hidden="true" />
                  ) : (
                    <CheckCircle2 size={18} aria-hidden="true" />
                  )}
                </span>
              </div>
              <div className="dashboard-kpi-value tabular-nums">
                {intFormatter.format(kpi.low_stock_parts_count)} linh kiện
              </div>
              <div className="dashboard-kpi-meta tabular-nums">
                {intFormatter.format(kpi.out_of_stock_parts_count)} hết hàng ·{' '}
                {intFormatter.format(kpi.open_warranty_tickets_count)} phiếu bảo hành đang mở
              </div>
            </button>
          </div>

          {/* Hàng 2: Xu hướng Doanh thu & Cơ cấu phân hạng chất lượng */}
          <div className="dashboard-charts-primary-grid">
            <Card
              className="app-card"
              title={
                <div className="dashboard-card-title">
                  <TrendingUp size={17} color="#0F766E" aria-hidden="true" />
                  <span>Xu hướng doanh thu bán lẻ</span>
                </div>
              }
              extra={
                <Text type="secondary" style={{ fontSize: 12.5 }}>
                  {periodCaption} · Gom theo{' '}
                  {effectiveStats.revenue_granularity === 'month' ? 'tháng' : 'ngày'}
                </Text>
              }
            >
              {revenueChartData.length === 0 ? (
                <div className="dashboard-empty-box">
                  <Empty
                    image={Empty.PRESENTED_IMAGE_SIMPLE}
                    description="Chưa có hóa đơn bán lẻ trong khoảng thời gian đã chọn."
                  />
                </div>
              ) : (
                <div className="dashboard-chart-box" aria-label="Biểu đồ xu hướng doanh thu bán lẻ">
                  <ResponsiveContainer width="100%" height={268} minWidth={0}>
                    <AreaChart
                      data={revenueChartData}
                      margin={{ top: 12, right: 16, left: 4, bottom: 4 }}
                    >
                      <defs>
                        <linearGradient id="dashboardRevenueFill" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="0%" stopColor="#0F766E" stopOpacity={0.24} />
                          <stop offset="100%" stopColor="#0F766E" stopOpacity={0.02} />
                        </linearGradient>
                      </defs>
                      <CartesianGrid stroke="#E2E8F0" strokeDasharray="3 3" vertical={false} />
                      <XAxis
                        dataKey="label"
                        padding={{ left: 16, right: 16 }}
                        tick={{ fill: '#475569', fontSize: 12 }}
                        tickLine={false}
                        axisLine={{ stroke: '#CBD5E1' }}
                      />
                      <YAxis
                        width={64}
                        tickFormatter={formatCompactVndAxis}
                        tick={{ fill: '#475569', fontSize: 12 }}
                        tickLine={false}
                        axisLine={false}
                      />
                      <Tooltip content={<RevenueTooltip />} />
                      <Area
                        type="monotone"
                        dataKey="revenueNumber"
                        name="Doanh thu"
                        stroke="#0F766E"
                        strokeWidth={2.5}
                        fill="url(#dashboardRevenueFill)"
                        dot={{ r: 3.5, fill: '#0F766E', stroke: '#FFFFFF', strokeWidth: 1.5 }}
                        activeDot={{ r: 5.5, fill: '#0F766E', stroke: '#FFFFFF', strokeWidth: 2 }}
                        isAnimationActive={false}
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              )}

              {/* Cơ cấu phương thức thanh toán & chi phí linh kiện gọn 1 dải */}
              <div className="dashboard-revenue-footer">
                <div className="dashboard-payment-list">
                  {(effectiveStats.payment_method_breakdown || []).map((pm) => {
                    const label = PAYMENT_METHOD_META[pm.payment_method] || pm.payment_method;
                    const color = PAYMENT_METHOD_BAR_COLORS[pm.payment_method] || '#64748B';
                    return (
                      <div key={pm.payment_method} className="dashboard-payment-item">
                        <span className="dashboard-payment-dot" style={{ backgroundColor: color }} />
                        <span className="dashboard-payment-name">{label}</span>
                        <span className="dashboard-payment-val tabular-nums">
                          {formatPercentVi(pm.percentage)}
                        </span>
                      </div>
                    );
                  })}
                </div>
                <div className="dashboard-replacement-cost tabular-nums">
                  <span>Chi phí thay linh kiện trong kỳ:</span>
                  <strong>{formatVnd(kpi.total_replacement_cost)}</strong>
                </div>
              </div>
            </Card>

            <Card
              className="app-card"
              title={
                <div className="dashboard-card-title">
                  <ShieldCheck size={17} color="#0F766E" aria-hidden="true" />
                  <span>Cơ cấu phân hạng chất lượng</span>
                </div>
              }
              extra={
                <Text type="secondary" className="tabular-nums" style={{ fontSize: 12.5 }}>
                  {intFormatter.format(kpi.total_inspections)} phiếu
                </Text>
              }
            >
              {kpi.total_inspections === 0 ? (
                <div className="dashboard-empty-box">
                  <Empty
                    image={Empty.PRESENTED_IMAGE_SIMPLE}
                    description="Chưa có phiếu kiểm định nào để phân hạng."
                  />
                </div>
              ) : (
                <div className="dashboard-grade-layout">
                  <div className="dashboard-donut-wrap" aria-label="Biểu đồ cơ cấu phân hạng A, B, C và Không đạt">
                    <ResponsiveContainer width="100%" height={210} minWidth={0}>
                      <PieChart>
                        <Pie
                          data={activeGradeSlices}
                          dataKey="count"
                          nameKey="label"
                          cx="50%"
                          cy="50%"
                          innerRadius={58}
                          outerRadius={88}
                          paddingAngle={2}
                          stroke="#FFFFFF"
                          strokeWidth={2}
                          isAnimationActive={false}
                        >
                          {activeGradeSlices.map((entry) => (
                            <Cell key={entry.grade} fill={entry.color} />
                          ))}
                        </Pie>
                        <Tooltip content={<GradeTooltip />} />
                      </PieChart>
                    </ResponsiveContainer>
                    <div className="dashboard-donut-center" aria-hidden="true">
                      <span className="dashboard-donut-total tabular-nums">
                        {decimalFormatter.format(kpi.average_inspection_score ?? 0)}
                      </span>
                      <span className="dashboard-donut-caption">Điểm TB</span>
                    </div>
                  </div>

                  {/* Bảng chú giải có số liệu trực tiếp — không phụ thuộc màu đơn thuần */}
                  <div className="dashboard-grade-legend">
                    {gradeChartData.map((item) => (
                      <div key={item.grade} className="dashboard-grade-row">
                        <div className="dashboard-grade-row-left">
                          <span
                            className="dashboard-legend-swatch"
                            style={{ backgroundColor: item.color }}
                          />
                          <span className="dashboard-grade-name">{item.label}</span>
                        </div>
                        <div className="dashboard-grade-row-right tabular-nums">
                          <strong>{intFormatter.format(item.count)}</strong>
                          <span className="dashboard-grade-pct">{formatPercentVi(item.percentage)}</span>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </Card>
          </div>

          {/* Hàng 3: Tỷ lệ lỗi theo nhóm hạng mục & Phân bổ 9 trạng thái vòng đời */}
          <div className="dashboard-charts-secondary-grid">
            <Card
              className="app-card"
              title={
                <div className="dashboard-card-title">
                  <BarChart3 size={17} color="#0F766E" aria-hidden="true" />
                  <span>Tỷ lệ lỗi theo nhóm kiểm định</span>
                </div>
              }
              extra={
                <Segmented
                  size="small"
                  options={FAILURE_METRIC_OPTIONS}
                  value={failureMetric}
                  onChange={setFailureMetric}
                />
              }
            >
              {!hasAnyDefectData ? (
                <div className="dashboard-empty-box">
                  <Empty
                    image={Empty.PRESENTED_IMAGE_SIMPLE}
                    description="Chưa ghi nhận lượt đánh giá hạng mục kiểm định trong kỳ."
                  />
                </div>
              ) : (
                <div className="dashboard-chart-box" aria-label="Biểu đồ tỷ lệ lỗi theo nhóm kiểm định">
                  <ResponsiveContainer width="100%" height={384} minWidth={0}>
                    <BarChart
                      data={failureChartData}
                      layout="vertical"
                      margin={{ top: 8, right: 44, left: 4, bottom: 8 }}
                    >
                      <CartesianGrid stroke="#E2E8F0" strokeDasharray="3 3" horizontal={false} />
                      <XAxis
                        type="number"
                        domain={[0, 100]}
                        tickFormatter={(val) => `${val}%`}
                        tick={{ fill: '#475569', fontSize: 12 }}
                        tickLine={false}
                        axisLine={{ stroke: '#CBD5E1' }}
                      />
                      <YAxis
                        type="category"
                        dataKey="group_name"
                        width={126}
                        tick={{ fill: '#0F172A', fontSize: 12.5, fontWeight: 500 }}
                        tickLine={false}
                        axisLine={false}
                      />
                      <Tooltip content={<FailureGroupTooltip />} cursor={{ fill: '#F8FAFC' }} />
                      <Bar
                        dataKey="displayRate"
                        name={failureMetric === 'records' ? 'Tỷ lệ phiếu có lỗi' : 'Tỷ lệ mục không đạt'}
                        radius={[0, 6, 6, 0]}
                        barSize={20}
                        isAnimationActive={false}
                      >
                        {failureChartData.map((entry) => (
                          <Cell key={entry.group_name} fill={entry.barColor} />
                        ))}
                        <LabelList
                          dataKey="displayRate"
                          position="right"
                          formatter={(val) => formatPercentVi(val)}
                          style={{ fill: '#334155', fontSize: 12, fontWeight: 600 }}
                        />
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </Card>

            <Card
              className="app-card"
              title={
                <div className="dashboard-card-title">
                  <Smartphone size={17} color="#0F766E" aria-hidden="true" />
                  <span>Phân bổ vòng đời thiết bị</span>
                </div>
              }
              extra={
                <LinkButton to="/admin/devices" type="link" size="small" style={{ paddingInline: 0 }}>
                  Danh sách máy <ArrowUpRight size={14} aria-hidden="true" />
                </LinkButton>
              }
            >
              <div className="dashboard-status-list">
                {(effectiveStats.status_breakdown || []).map((item) => {
                  const meta = DEVICE_STATUS_META[item.status] || {
                    label: item.status,
                    text: '#475569',
                    bg: '#F1F5F9',
                  };
                  const barWidth = item.count > 0 ? Math.max(4, Math.min(100, item.percentage)) : 0;
                  return (
                    <button
                      key={item.status}
                      type="button"
                      className="dashboard-status-row interactive-surface"
                      onClick={() => navigate(`/admin/devices?status=${encodeURIComponent(item.status)}`)}
                    >
                      <div className="dashboard-status-row-top">
                        <StatusBadge status={item.status} size="small" />
                        <span className="dashboard-status-metrics tabular-nums">
                          <strong>{intFormatter.format(item.count)}</strong>
                          <span className="dashboard-status-pct">
                            {formatPercentVi(item.percentage)}
                          </span>
                        </span>
                      </div>
                      <div className="dashboard-status-track" aria-hidden="true">
                        <div
                          className="dashboard-status-fill"
                          style={{
                            width: `${barWidth}%`,
                            backgroundColor: meta.text,
                          }}
                        />
                      </div>
                    </button>
                  );
                })}
              </div>
            </Card>
          </div>

          {/* Hàng 4: Bảng cảnh báo linh kiện dưới ngưỡng tồn kho */}
          <Card
            className="app-card"
            title={
              <div className="dashboard-card-title">
                <Package size={17} color="#B45309" aria-hidden="true" />
                <span>Linh kiện dưới ngưỡng tồn kho tối thiểu</span>
              </div>
            }
            extra={
              <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
                {effectiveStats.low_stock_total > effectiveStats.low_stock_parts.length ? (
                  <Text type="secondary" className="tabular-nums" style={{ fontSize: 12.5 }}>
                    Đang hiển thị {effectiveStats.low_stock_parts.length}/
                    {intFormatter.format(effectiveStats.low_stock_total)} mã
                  </Text>
                ) : null}
                <LinkButton to="/admin/parts" size="small" type="primary">
                  Mở kho linh kiện
                </LinkButton>
              </div>
            }
          >
            {effectiveStats.low_stock_parts.length === 0 ? (
              <div className="dashboard-empty-box" style={{ minHeight: 132 }}>
                <CheckCircle2 size={28} color="#16A34A" aria-hidden="true" />
                <Text style={{ fontWeight: 600, color: 'var(--text-primary)' }}>
                  Toàn bộ linh kiện đang ở mức tồn an toàn.
                </Text>
                <Text type="secondary" style={{ fontSize: 13.5 }}>
                  Chưa có mã linh kiện nào chạm hoặc dưới ngưỡng tồn tối thiểu.
                </Text>
              </div>
            ) : (
              <>
                <div className="device-desktop-table">
                  <Table
                    rowKey="part_id"
                    columns={lowStockColumns}
                    dataSource={effectiveStats.low_stock_parts}
                    pagination={false}
                    size="middle"
                  />
                </div>

                <div className="device-mobile-cards">
                  {effectiveStats.low_stock_parts.map((part) => {
                    const catMeta = getPartCategoryMeta(part.category);
                    return (
                      <div key={part.part_id} className="dashboard-mobile-part-card">
                        <div className="dashboard-mobile-part-top">
                          <div style={{ minWidth: 0 }}>
                            <div
                              style={{
                                fontWeight: 600,
                                color: 'var(--text-primary)',
                                overflowWrap: 'anywhere',
                                lineHeight: 1.4,
                              }}
                            >
                              {part.part_name}
                            </div>
                            <div
                              style={{
                                display: 'flex',
                                flexWrap: 'wrap',
                                alignItems: 'center',
                                gap: 6,
                                marginTop: 4,
                              }}
                            >
                              <span
                                className="mono-code"
                                style={{ fontSize: 12, color: 'var(--text-secondary)' }}
                              >
                                {part.part_code}
                              </span>
                              <Tag color={catMeta.tagColor} style={{ margin: 0 }}>
                                {catMeta.label}
                              </Tag>
                            </div>
                          </div>
                          <StockLevelPill level={part.stock_warning_level} />
                        </div>

                        <div className="dashboard-mobile-part-meta tabular-nums">
                          <div>
                            <span className="dashboard-mobile-meta-label">Tồn / Ngưỡng</span>
                            <strong>
                              <span
                                style={{
                                  color: part.stock_quantity === 0 ? '#DC2626' : '#B45309',
                                }}
                              >
                                {intFormatter.format(part.stock_quantity)}
                              </span>{' '}
                              / {intFormatter.format(part.min_stock_threshold)}
                            </strong>
                          </div>
                          <div>
                            <span className="dashboard-mobile-meta-label">Đơn giá</span>
                            <strong>{formatVnd(part.unit_price)}</strong>
                          </div>
                          <LinkButton to="/admin/parts" size="small">
                            Nhập kho
                          </LinkButton>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </>
            )}
          </Card>

          <div className="dashboard-generated-stamp tabular-nums">
            Cập nhật số liệu lúc {formatDateTimeVi(effectiveStats.period?.generated_at)}
          </div>
        </>
      ) : null}
    </div>
  );
}
