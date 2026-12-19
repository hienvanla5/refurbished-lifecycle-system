import {
  Alert,
  App as AntApp,
  Button,
  Card,
  Divider,
  Empty,
  Form,
  Input,
  InputNumber,
  Pagination,
  Radio,
  Segmented,
  Select,
  Skeleton,
  Table,
  Tabs,
  Tooltip,
  Typography,
} from 'antd';
import {
  CheckCircle2,
  ExternalLink,
  Printer,
  ReceiptText,
  RefreshCw,
  RotateCcw,
  Search,
  ShieldCheck,
  Smartphone,
  Wrench,
} from 'lucide-react';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';

import { resolveMediaUrl } from '../api/client';
import { devicesApi } from '../api/devicesApi';
import { salesApi } from '../api/salesApi';
import { LinkButton } from '../components/common/LinkButton';
import { StatusBadge } from '../components/common/StatusBadge';
import {
  CCCD_REGEX,
  OVERALL_GRADE_META,
  PAYMENT_METHOD_META,
  PAYMENT_METHOD_ORDER,
  PHONE_NUMBER_REGEX,
  addCalendarMonthsLocal,
  formatDateTimeVi,
  formatDateVi,
  formatVnd,
  humanizeApiMessage,
  mapApiErrorsToFormFields,
  normalizeScannerValue,
  toIsoDateLocal,
} from '../constants/deviceMeta';
import { useDevFixtureModule } from '../hooks/useDevFixtureModule';
import { printSalesInvoiceReceipt } from '../utils/printSalesInvoice';

const loadSalesDevFixtures = () =>
  import.meta.env.DEV ? import('../components/sales/salesDevFixtures') : Promise.resolve(null);

const DEV_BREAKUI_OPTIONS = [
  { label: 'Dữ liệu thật', value: 'live' },
  { label: 'Biên dài', value: 'worst' },
  { label: 'Kho rỗng', value: 'empty' },
  { label: 'Hóa đơn vừa xuất', value: 'receipt-worst' },
];

const PAYMENT_OPTIONS = PAYMENT_METHOD_ORDER.map((method) => ({
  label: PAYMENT_METHOD_META[method],
  value: method,
}));

function DeviceThumb({ url, alt }) {
  const [broken, setBroken] = useState(false);
  const src = resolveMediaUrl(url);

  if (src && !broken) {
    return (
      <img
        src={src}
        alt={alt}
        onError={() => setBroken(true)}
        style={{
          width: 44,
          height: 44,
          borderRadius: 8,
          objectFit: 'cover',
          flexShrink: 0,
          border: '1px solid #E2E8F0',
          backgroundColor: '#F8FAFC',
        }}
      />
    );
  }

  return (
    <div
      style={{
        width: 44,
        height: 44,
        borderRadius: 8,
        border: '1px solid #E2E8F0',
        backgroundColor: '#F8FAFC',
        display: 'grid',
        placeItems: 'center',
        flexShrink: 0,
        color: '#64748B',
      }}
      aria-hidden="true"
    >
      <Smartphone size={18} />
    </div>
  );
}

function getPublicTracePath(invoice) {
  if (!invoice) {
    return null;
  }
  if (invoice.qr_code) {
    return `/trace/${invoice.qr_code}`;
  }
  return invoice.public_trace_url || null;
}

export function SalesPage() {
  const { message } = AntApp.useApp();
  const [form] = Form.useForm();
  const [searchParams, setSearchParams] = useSearchParams();
  const preselectedDeviceId = searchParams.get('deviceId') || '';
  const rawTab = searchParams.get('tab');
  const devDataMode = import.meta.env.DEV ? searchParams.get('data') || 'live' : 'live';
  const showDevSwitcher = import.meta.env.DEV && searchParams.get('dev') === '1';
  const salesDevFixtures = useDevFixtureModule(
    devDataMode === 'worst' || devDataMode === 'receipt-worst',
    loadSalesDevFixtures,
  );

  const [activeTab, setActiveTab] = useState(rawTab === 'history' ? 'history' : 'create');
  const [readySearch, setReadySearch] = useState('');
  const [selectedDeviceId, setSelectedDeviceId] = useState(preselectedDeviceId);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState(null);
  const [createdInvoice, setCreatedInvoice] = useState(null);
  const confirmationRef = useRef(null);

  // State danh sách thiết bị sẵn sàng bán (READY_FOR_SALE)
  const [readyState, setReadyState] = useState({
    loading: true,
    items: [],
    error: null,
  });

  // State lịch sử hóa đơn bán lẻ
  const [historySearchInput, setHistorySearchInput] = useState('');
  const [historySearchApplied, setHistorySearchApplied] = useState('');
  const [historyPaymentFilter, setHistoryPaymentFilter] = useState('');
  const [historyPage, setHistoryPage] = useState(1);
  const [historyState, setHistoryState] = useState({
    loading: true,
    items: [],
    total: 0,
    allTotal: 0,
    totalRevenue: 0,
    error: null,
  });

  const watchedSalePrice = Form.useWatch('sale_price', form);
  const watchedPaymentMethod = Form.useWatch('payment_method', form) || 'BANK_TRANSFER';
  const watchedBuyerName = Form.useWatch(['buyer', 'full_name'], form);
  const watchedBuyerPhone = Form.useWatch(['buyer', 'phone_number'], form);

  const fetchReadyDevices = useCallback(async () => {
    setReadyState((prev) => ({ ...prev, loading: true, error: null }));
    try {
      const res = await devicesApi.listDevices(
        {
          status: 'READY_FOR_SALE',
          page: 1,
          pageSize: 60,
          sortBy: 'created_at',
          sortDir: 'desc',
        },
        { skipGlobalErrorHandler: true },
      );
      const items = Array.isArray(res?.data?.items) ? res.data.items : [];
      setReadyState({
        loading: false,
        items,
        error: null,
      });
    } catch (err) {
      setReadyState({
        loading: false,
        items: [],
        error: humanizeApiMessage(err.message) || 'Chưa tải được danh sách thiết bị sẵn sàng bán.',
      });
    }
  }, []);

  const fetchInvoices = useCallback(
    async ({ page = historyPage, search = historySearchApplied, payment = historyPaymentFilter } = {}) => {
      setHistoryState((prev) => ({ ...prev, loading: true, error: null }));
      try {
        const res = await salesApi.listInvoices(
          {
            search: search || undefined,
            paymentMethod: payment || undefined,
            page,
            pageSize: 20,
          },
          { skipGlobalErrorHandler: true },
        );
        const data = res?.data || {};
        setHistoryState({
          loading: false,
          items: Array.isArray(data.items) ? data.items : [],
          total: Number(data.total || 0),
          allTotal: Number(data.all_total || 0),
          totalRevenue: Number(data.total_revenue || 0),
          error: null,
        });
      } catch (err) {
        setHistoryState((prev) => ({
          ...prev,
          loading: false,
          error: humanizeApiMessage(err.message) || 'Chưa tải được lịch sử hóa đơn bán lẻ.',
        }));
      }
    },
    [historyPage, historyPaymentFilter, historySearchApplied],
  );

  useEffect(() => {
    if (devDataMode !== 'live') {
      return;
    }
    const timer = window.setTimeout(() => {
      fetchReadyDevices();
      fetchInvoices({ page: 1, search: '', payment: '' });
    }, 0);
    return () => window.clearTimeout(timer);
  }, [devDataMode, fetchReadyDevices, fetchInvoices]);

  useEffect(() => {
    if (devDataMode !== 'live') {
      return;
    }
    const timer = window.setTimeout(() => {
      fetchInvoices({
        page: historyPage,
        search: historySearchApplied,
        payment: historyPaymentFilter,
      });
    }, 0);
    return () => window.clearTimeout(timer);
  }, [devDataMode, fetchInvoices, historyPage, historyPaymentFilter, historySearchApplied]);

  const effectiveReadyDevices = useMemo(() => {
    if (devDataMode === 'empty') {
      return [];
    }
    if (devDataMode === 'worst' || devDataMode === 'receipt-worst') {
      return salesDevFixtures?.WORST_CASE_READY_DEVICES || [];
    }
    return readyState.items;
  }, [devDataMode, readyState.items, salesDevFixtures]);

  const filteredReadyDevices = useMemo(() => {
    const q = normalizeScannerValue(readySearch).toLowerCase();
    if (!q) {
      return effectiveReadyDevices;
    }
    return effectiveReadyDevices.filter((item) => {
      const model = item.device_model || {};
      const haystack = [
        item.imei_1,
        item.imei_2,
        item.receipt_code,
        item.serial_number,
        model.brand,
        model.model_name,
        model.storage_capacity,
        item.color,
      ]
        .filter(Boolean)
        .join(' ')
        .toLowerCase();
      return haystack.includes(q);
    });
  }, [effectiveReadyDevices, readySearch]);

  const resolvedSelectedDevice = useMemo(() => {
    if (!effectiveReadyDevices.length) {
      return null;
    }
    if (selectedDeviceId) {
      const exact = effectiveReadyDevices.find((d) => d.device_id === selectedDeviceId);
      if (exact) {
        return exact;
      }
    }
    if (preselectedDeviceId) {
      const fromUrl = effectiveReadyDevices.find((d) => d.device_id === preselectedDeviceId);
      if (fromUrl) {
        return fromUrl;
      }
    }
    return effectiveReadyDevices[0];
  }, [effectiveReadyDevices, preselectedDeviceId, selectedDeviceId]);

  const effectiveReceipt = useMemo(() => {
    if (devDataMode === 'receipt-worst') {
      return salesDevFixtures?.WORST_CASE_SALES_INVOICES?.[0] || null;
    }
    return createdInvoice;
  }, [createdInvoice, devDataMode, salesDevFixtures]);

  const effectiveHistory = useMemo(() => {
    if (devDataMode === 'empty') {
      return {
        loading: false,
        items: [],
        total: 0,
        allTotal: 0,
        totalRevenue: 0,
        error: null,
      };
    }
    if (devDataMode === 'worst' || devDataMode === 'receipt-worst') {
      const devInvoices = salesDevFixtures?.WORST_CASE_SALES_INVOICES || [];
      return {
        loading: false,
        items: devInvoices,
        total: devInvoices.length,
        allTotal: devInvoices.length,
        totalRevenue: 46190000,
        error: null,
      };
    }
    return historyState;
  }, [devDataMode, historyState, salesDevFixtures]);

  // Đồng bộ giá chốt niêm yết mỗi khi đổi thiết bị chọn (chỉ khi Form đang mount)
  useEffect(() => {
    if (!resolvedSelectedDevice || effectiveReceipt) {
      return;
    }
    const retailNum =
      resolvedSelectedDevice.latest_final_retail_price !== null &&
      resolvedSelectedDevice.latest_final_retail_price !== undefined
        ? Number(resolvedSelectedDevice.latest_final_retail_price)
        : undefined;
    const timer = window.setTimeout(() => {
      form.setFieldsValue({
        sale_price: Number.isFinite(retailNum) ? retailNum : undefined,
      });
    }, 0);
    return () => window.clearTimeout(timer);
  }, [effectiveReceipt, form, resolvedSelectedDevice]);

  const warrantyPreview = useMemo(() => {
    const grade = resolvedSelectedDevice?.latest_grade || null;
    const gradeMeta = grade ? OVERALL_GRADE_META[grade] : null;
    const months = gradeMeta?.warrantyMonths || null;
    if (!months) {
      return null;
    }
    const start = new Date();
    const end = addCalendarMonthsLocal(start, months);
    return {
      grade,
      gradeLabel: gradeMeta.label,
      months,
      startIso: toIsoDateLocal(start),
      endIso: toIsoDateLocal(end),
    };
  }, [resolvedSelectedDevice]);

  const listedPriceNumber = useMemo(() => {
    if (!resolvedSelectedDevice) {
      return null;
    }
    const raw = resolvedSelectedDevice.latest_final_retail_price;
    const num = raw !== null && raw !== undefined ? Number(raw) : NaN;
    return Number.isFinite(num) ? num : null;
  }, [resolvedSelectedDevice]);

  const effectiveSummaryPrice =
    watchedSalePrice !== undefined && watchedSalePrice !== null && watchedSalePrice !== ''
      ? Number(watchedSalePrice)
      : listedPriceNumber;

  const isFormReady = Boolean(
    resolvedSelectedDevice &&
      watchedBuyerName?.trim() &&
      PHONE_NUMBER_REGEX.test(String(watchedBuyerPhone || '').trim()) &&
      effectiveSummaryPrice !== null &&
      Number.isFinite(effectiveSummaryPrice) &&
      effectiveSummaryPrice >= 0,
  );

  const handleReadySearchKeyDown = (event) => {
    if (event.key !== 'Enter') {
      return;
    }
    event.preventDefault();
    const cleaned = normalizeScannerValue(readySearch);
    setReadySearch(cleaned);
    if (filteredReadyDevices.length === 1) {
      setSelectedDeviceId(filteredReadyDevices[0].device_id);
      message.success(`Đã chọn máy ${filteredReadyDevices[0].receipt_code}`);
    }
  };

  const handleCreateInvoice = async (values) => {
    if (!resolvedSelectedDevice) {
      setSubmitError('Vui lòng chọn một thiết bị sẵn sàng bán trước khi xuất hóa đơn.');
      return;
    }

    setSubmitError(null);
    setSubmitting(true);

    const payload = {
      device_id: resolvedSelectedDevice.device_id,
      payment_method: values.payment_method,
      sale_price:
        values.sale_price !== undefined && values.sale_price !== null && values.sale_price !== ''
          ? String(values.sale_price)
          : undefined,
      buyer: {
        full_name: values.buyer?.full_name?.trim(),
        phone_number: values.buyer?.phone_number?.trim(),
        cccd_number: values.buyer?.cccd_number?.trim() || undefined,
        address: values.buyer?.address?.trim() || undefined,
      },
      note: values.note?.trim() || undefined,
    };

    try {
      const res = await salesApi.createInvoice(payload);
      const invoice = res?.data;
      setCreatedInvoice(invoice);
      setSelectedDeviceId('');
      form.resetFields(['buyer', 'note']);
      message.success(
        `Đã xuất hóa đơn ${invoice.invoice_code} và kích hoạt bảo hành ${invoice.warranty_months} tháng.`,
      );
      fetchReadyDevices();
      fetchInvoices({ page: 1, search: '', payment: '' });
      setHistoryPage(1);
      window.setTimeout(() => {
        confirmationRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }, 60);
    } catch (err) {
      const friendly =
        humanizeApiMessage(err.message) || 'Chưa thể xuất hóa đơn. Vui lòng kiểm tra lại thông tin.';
      setSubmitError(friendly);
      const mappedFields = mapApiErrorsToFormFields(err.errors);
      if (mappedFields.length > 0) {
        form.setFields(mappedFields);
      }
      if (err.status === 409) {
        fetchReadyDevices();
      }
    } finally {
      setSubmitting(false);
    }
  };

  const handleStartNextInvoice = () => {
    setCreatedInvoice(null);
    setSubmitError(null);
    if (devDataMode === 'receipt-worst') {
      const next = new URLSearchParams(searchParams);
      next.set('data', 'live');
      setSearchParams(next, { replace: true });
    }
  };

  const handleTabChange = (nextKey) => {
    setActiveTab(nextKey);
    const next = new URLSearchParams(searchParams);
    if (nextKey === 'history') {
      next.set('tab', 'history');
    } else {
      next.delete('tab');
    }
    setSearchParams(next, { replace: true });
  };

  const handleDevModeChange = (mode) => {
    const next = new URLSearchParams(searchParams);
    next.set('dev', '1');
    next.set('data', mode);
    setSearchParams(next, { replace: true });
  };

  const historyColumns = useMemo(
    () => [
      {
        title: 'Hóa đơn',
        key: 'invoice',
        width: 175,
        render: (_, rec) => (
          <div style={{ minWidth: 0 }}>
            <div className="mono-nowrap" style={{ fontWeight: 700, fontSize: 13.5, color: '#0F172A' }}>
              {rec.invoice_code}
            </div>
            <div className="tabular-nums" style={{ fontSize: 12, color: '#64748B', marginTop: 2 }}>
              {formatDateTimeVi(rec.sold_at)}
            </div>
          </div>
        ),
      },
      {
        title: 'Thiết bị & IMEI',
        key: 'device',
        render: (_, rec) => {
          const model = rec.device_model || {};
          return (
            <div style={{ minWidth: 0 }}>
              <Link
                to={`/admin/devices/${rec.device_id}`}
                style={{ fontWeight: 600, color: '#0F172A', display: 'block' }}
              >
                {[model.brand, model.model_name, model.storage_capacity].filter(Boolean).join(' ')}
              </Link>
              <div style={{ fontSize: 12, color: '#64748B', marginTop: 2 }}>
                <span className="mono-nowrap">{rec.imei_1}</span>
                {rec.color ? ` · ${rec.color}` : ''}
              </div>
            </div>
          );
        },
      },
      {
        title: 'Khách mua',
        key: 'buyer',
        width: 195,
        render: (_, rec) => (
          <div style={{ minWidth: 0 }}>
            <div style={{ fontWeight: 500, color: '#0F172A' }}>{rec.buyer?.full_name || '—'}</div>
            <div className="mono-nowrap" style={{ fontSize: 12, color: '#64748B', marginTop: 2 }}>
              {rec.buyer?.masked_phone_number || '—'}
            </div>
          </div>
        ),
      },
      {
        title: 'Bảo hành điện tử',
        key: 'warranty',
        width: 215,
        render: (_, rec) => (
          <div style={{ minWidth: 0 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
              {rec.overall_grade ? <StatusBadge grade={rec.overall_grade} size="sm" /> : null}
              <span className="tabular-nums" style={{ fontWeight: 600, fontSize: 13 }}>
                {rec.warranty_months} tháng
              </span>
              {rec.open_warranty_ticket_count > 0 ? (
                <StatusBadge status="IN_WARRANTY" size="sm" />
              ) : !rec.is_within_warranty ? (
                <StatusBadge variant="neutral" label="Hết hạn BH" size="sm" />
              ) : null}
            </div>
            <div className="tabular-nums" style={{ fontSize: 12, color: '#64748B', marginTop: 2 }}>
              {formatDateVi(rec.warranty_start_date)} – {formatDateVi(rec.warranty_end_date)}
            </div>
          </div>
        ),
      },
      {
        title: 'Thanh toán',
        key: 'payment',
        width: 165,
        align: 'right',
        render: (_, rec) => (
          <div style={{ textAlign: 'right' }}>
            <div className="tabular-nums" style={{ fontWeight: 700, color: '#0F766E', fontSize: 14 }}>
              {formatVnd(rec.sale_price)}
            </div>
            <div style={{ fontSize: 12, color: '#64748B', marginTop: 2 }}>
              {PAYMENT_METHOD_META[rec.payment_method] || 'Thanh toán tại quầy'}
            </div>
          </div>
        ),
      },
      {
        title: 'Thao tác',
        key: 'actions',
        width: 112,
        align: 'right',
        render: (_, rec) => (
          <div style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
            <Tooltip title="In biên nhận hóa đơn">
              <Button
                type="text"
                size="small"
                icon={<Printer size={15} />}
                aria-label={`In biên nhận ${rec.invoice_code}`}
                onClick={() => printSalesInvoiceReceipt(rec)}
              />
            </Tooltip>
            <Tooltip title="Tra cứu bảo hành thiết bị này">
              <LinkButton
                to={`/admin/warranties?query=${encodeURIComponent(rec.imei_1)}`}
                type="text"
                size="small"
                icon={<Wrench size={15} />}
                aria-label={`Tra cứu bảo hành ${rec.invoice_code}`}
              />
            </Tooltip>
            {getPublicTracePath(rec) ? (
              <Tooltip title="Mở trang tra cứu công khai QR">
                <Button
                  href={getPublicTracePath(rec)}
                  target="_blank"
                  rel="noopener noreferrer"
                  type="text"
                  size="small"
                  icon={<ExternalLink size={15} />}
                  aria-label={`Mở trang QR ${rec.invoice_code}`}
                />
              </Tooltip>
            ) : null}
          </div>
        ),
      },
    ],
    [],
  );

  const renderCreateInvoiceTab = () => {
    if (effectiveReceipt) {
      const model = effectiveReceipt.device_model || {};
      const tracePath = getPublicTracePath(effectiveReceipt);
      return (
        <Card
          ref={confirmationRef}
          className="app-card"
          style={{ maxWidth: 820, margin: '0 auto' }}
          styles={{ body: { padding: 24 } }}
        >
          <div style={{ display: 'flex', alignItems: 'flex-start', gap: 14, flexWrap: 'wrap' }}>
            <div
              style={{
                width: 44,
                height: 44,
                borderRadius: 12,
                backgroundColor: '#ECFDF5',
                color: '#16A34A',
                display: 'grid',
                placeItems: 'center',
                flexShrink: 0,
              }}
              aria-hidden="true"
            >
              <CheckCircle2 size={24} />
            </div>
            <div style={{ flex: 1, minWidth: 220 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
                <Typography.Title level={4} style={{ margin: 0 }}>
                  Xuất hóa đơn bán lẻ thành công
                </Typography.Title>
                <span
                  className="mono-nowrap"
                  style={{
                    padding: '2px 10px',
                    borderRadius: 999,
                    backgroundColor: '#F0FDFA',
                    border: '1px solid #99F6E4',
                    color: '#0F766E',
                    fontWeight: 700,
                    fontSize: 13,
                  }}
                >
                  {effectiveReceipt.invoice_code}
                </span>
              </div>
              <Typography.Text type="secondary" style={{ display: 'block', marginTop: 4 }}>
                Thiết bị đã chuyển sang trạng thái đã bán lẻ và tự động kích hoạt bảo hành điện tử.
              </Typography.Text>
            </div>
          </div>

          <Divider style={{ marginBlock: 18 }} />

          <div className="sales-receipt-grid">
            <div>
              <div className="sales-meta-label">Thiết bị đã giao</div>
              <div style={{ fontWeight: 700, fontSize: 15, marginTop: 2 }}>
                {[model.brand, model.model_name, model.storage_capacity].filter(Boolean).join(' ')}
              </div>
              <div style={{ fontSize: 13, color: '#475569', marginTop: 4 }}>
                IMEI: <span className="mono-nowrap">{effectiveReceipt.imei_1}</span>
                {effectiveReceipt.color ? ` · ${effectiveReceipt.color}` : ''}
              </div>
              <div style={{ marginTop: 8, display: 'flex', alignItems: 'center', gap: 8 }}>
                {effectiveReceipt.overall_grade ? (
                  <StatusBadge grade={effectiveReceipt.overall_grade} />
                ) : null}
                {effectiveReceipt.overall_score !== null &&
                effectiveReceipt.overall_score !== undefined ? (
                  <span className="tabular-nums" style={{ fontSize: 13, color: '#475569' }}>
                    {effectiveReceipt.overall_score}/100 điểm kiểm định
                  </span>
                ) : null}
              </div>
            </div>

            <div>
              <div className="sales-meta-label">Người mua & Thanh toán</div>
              <div style={{ fontWeight: 600, fontSize: 15, marginTop: 2 }}>
                {effectiveReceipt.buyer?.full_name}
              </div>
              <div className="mono-nowrap" style={{ fontSize: 13, color: '#475569', marginTop: 4 }}>
                SĐT: {effectiveReceipt.buyer?.masked_phone_number}
                {effectiveReceipt.buyer?.masked_cccd_number
                  ? ` · CCCD: ${effectiveReceipt.buyer.masked_cccd_number}`
                  : ''}
              </div>
              <div style={{ marginTop: 8, display: 'flex', alignItems: 'baseline', gap: 8, flexWrap: 'wrap' }}>
                <span className="tabular-nums" style={{ fontSize: 20, fontWeight: 700, color: '#0F766E' }}>
                  {formatVnd(effectiveReceipt.sale_price)}
                </span>
                <span style={{ fontSize: 13, color: '#64748B' }}>
                  ({PAYMENT_METHOD_META[effectiveReceipt.payment_method]})
                </span>
              </div>
            </div>
          </div>

          <div
            style={{
              marginTop: 16,
              padding: '12px 16px',
              borderRadius: 10,
              backgroundColor: '#F0FDFA',
              border: '1px solid #99F6E4',
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              flexWrap: 'wrap',
              gap: 12,
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
              <ShieldCheck size={20} color="#0F766E" aria-hidden="true" />
              <div>
                <div style={{ fontWeight: 700, color: '#0F766E', fontSize: 14 }}>
                  Bảo hành điện tử {effectiveReceipt.warranty_months} tháng
                </div>
                <div className="tabular-nums" style={{ fontSize: 13, color: '#115E59' }}>
                  Hiệu lực: {formatDateVi(effectiveReceipt.warranty_start_date)} –{' '}
                  {formatDateVi(effectiveReceipt.warranty_end_date)}
                </div>
              </div>
            </div>
            <LinkButton
              to={`/admin/warranties?query=${encodeURIComponent(effectiveReceipt.imei_1)}`}
              size="small"
              icon={<Wrench size={14} />}
            >
              Mở tra cứu bảo hành
            </LinkButton>
          </div>

          <div
            style={{
              marginTop: 20,
              display: 'flex',
              flexWrap: 'wrap',
              gap: 10,
              justifyContent: 'space-between',
              alignItems: 'center',
            }}
          >
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
              <Button
                type="primary"
                icon={<Printer size={16} />}
                onClick={() => printSalesInvoiceReceipt(effectiveReceipt)}
              >
                In biên nhận hóa đơn
              </Button>
              {tracePath ? (
                <Button
                  href={tracePath}
                  target="_blank"
                  rel="noopener noreferrer"
                  icon={<ExternalLink size={15} />}
                >
                  Mở trang QR công khai
                </Button>
              ) : null}
              <LinkButton to={`/admin/devices/${effectiveReceipt.device_id}`}>
                Xem hồ sơ thiết bị
              </LinkButton>
            </div>
            <Button onClick={handleStartNextInvoice}>Lập hóa đơn tiếp theo</Button>
          </div>
        </Card>
      );
    }

    return (
      <Form
        form={form}
        layout="vertical"
        initialValues={{ payment_method: 'BANK_TRANSFER' }}
        onFinish={handleCreateInvoice}
        requiredMark="optional"
      >
        <div className="sales-workspace-grid">
          {/* Cột trái: Chọn thiết bị sẵn sàng bán + Thông tin khách mua */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: 16, minWidth: 0 }}>
            <Card
              className="app-card"
              title="1. Chọn thiết bị sẵn sàng bán"
              extra={
                <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  <span className="tabular-nums" style={{ fontSize: 13, color: '#64748B' }}>
                    {filteredReadyDevices.length} thiết bị
                  </span>
                  <Tooltip title="Tải lại danh sách máy sẵn sàng bán">
                    <Button
                      type="text"
                      size="small"
                      icon={<RefreshCw size={15} />}
                      aria-label="Tải lại thiết bị sẵn sàng bán"
                      loading={readyState.loading && devDataMode === 'live'}
                      onClick={fetchReadyDevices}
                    />
                  </Tooltip>
                </div>
              }
              styles={{ body: { padding: 16 } }}
            >
              <Input
                value={readySearch}
                onChange={(e) => setReadySearch(e.target.value)}
                onKeyDown={handleReadySearchKeyDown}
                allowClear
                prefix={<Search size={15} color="#64748B" />}
                placeholder="Quét mã vạch IMEI 15 số, mã phiếu REC hoặc tên máy..."
                aria-label="Tìm thiết bị sẵn sàng bán theo IMEI hoặc tên máy"
                style={{ marginBottom: 12 }}
              />

              {readyState.error && devDataMode === 'live' ? (
                <Alert
                  type="error"
                  showIcon
                  message={readyState.error}
                  action={
                    <Button size="small" onClick={fetchReadyDevices}>
                      Thử lại
                    </Button>
                  }
                />
              ) : readyState.loading && devDataMode === 'live' ? (
                <Skeleton active paragraph={{ rows: 4 }} />
              ) : filteredReadyDevices.length === 0 ? (
                <Empty
                  image={Empty.PRESENTED_IMAGE_SIMPLE}
                  description={
                    readySearch.trim()
                      ? 'Không tìm thấy thiết bị sẵn sàng bán khớp từ khóa.'
                      : 'Hiện chưa có thiết bị nào ở trạng thái sẵn sàng bán.'
                  }
                >
                  {readySearch.trim() ? (
                    <Button size="small" onClick={() => setReadySearch('')}>
                      Xóa từ khóa tìm kiếm
                    </Button>
                  ) : (
                    <LinkButton to="/admin/devices?stage=PROCESSING" type="primary" size="small">
                      Mở máy đã khóa để dán tem QR
                    </LinkButton>
                  )}
                </Empty>
              ) : (
                <div className="sales-device-picker-list" role="radiogroup" aria-label="Danh sách máy sẵn sàng bán">
                  {filteredReadyDevices.map((dev) => {
                    const model = dev.device_model || {};
                    const isSelected = resolvedSelectedDevice?.device_id === dev.device_id;
                    const title = [model.brand, model.model_name, model.storage_capacity]
                      .filter(Boolean)
                      .join(' ');
                    return (
                      <button
                        key={dev.device_id}
                        type="button"
                        role="radio"
                        aria-checked={isSelected}
                        className={`sales-device-option${isSelected ? ' is-selected' : ''}`}
                        onClick={() => {
                          setSelectedDeviceId(dev.device_id);
                          setSubmitError(null);
                        }}
                      >
                        <DeviceThumb url={dev.thumbnail_url} alt={title} />
                        <div style={{ flex: 1, minWidth: 0, textAlign: 'left' }}>
                          <div
                            style={{
                              fontWeight: 600,
                              color: '#0F172A',
                              fontSize: 14,
                              lineHeight: 1.35,
                              overflowWrap: 'anywhere',
                            }}
                          >
                            {title}
                          </div>
                          <div
                            style={{
                              fontSize: 12.5,
                              color: '#64748B',
                              marginTop: 2,
                              display: 'flex',
                              flexWrap: 'wrap',
                              gap: '2px 8px',
                            }}
                          >
                            <span className="mono-nowrap">{dev.imei_1}</span>
                            <span className="mono-nowrap">{dev.receipt_code}</span>
                            {dev.color ? <span>{dev.color}</span> : null}
                          </div>
                        </div>
                        <div
                          style={{
                            display: 'flex',
                            flexDirection: 'column',
                            alignItems: 'flex-end',
                            gap: 4,
                            flexShrink: 0,
                          }}
                        >
                          <div
                            className="tabular-nums"
                            style={{ fontWeight: 700, color: '#0F766E', fontSize: 14 }}
                          >
                            {formatVnd(dev.latest_final_retail_price)}
                          </div>
                          {dev.latest_grade ? (
                            <StatusBadge grade={dev.latest_grade} size="sm" />
                          ) : null}
                        </div>
                      </button>
                    );
                  })}
                </div>
              )}
            </Card>

            <Card
              className="app-card"
              title="2. Thông tin người mua & Thanh toán"
              styles={{ body: { padding: 20 } }}
            >
              {submitError ? (
                <Alert
                  type="error"
                  showIcon
                  message={submitError}
                  style={{ marginBottom: 16 }}
                  closable
                  onClose={() => setSubmitError(null)}
                />
              ) : null}

              <div className="sales-form-two-col">
                <Form.Item
                  name={['buyer', 'full_name']}
                  label="Họ tên khách mua"
                  validateTrigger={['onBlur', 'onSubmit']}
                  rules={[
                    { required: true, whitespace: true, message: 'Nhập họ tên khách hàng.' },
                    { max: 100, message: 'Tối đa 100 ký tự.' },
                  ]}
                >
                  <Input placeholder="Ví dụ: Lê Minh Khang" maxLength={100} />
                </Form.Item>

                <Form.Item
                  name={['buyer', 'phone_number']}
                  label="Số điện thoại"
                  validateTrigger={['onBlur', 'onSubmit']}
                  rules={[
                    { required: true, whitespace: true, message: 'Nhập số điện thoại liên hệ.' },
                    {
                      pattern: PHONE_NUMBER_REGEX,
                      message: 'Số điện thoại phải gồm 8–15 chữ số hợp lệ.',
                    },
                  ]}
                >
                  <Input
                    placeholder="Ví dụ: 0988777666"
                    inputMode="tel"
                    maxLength={15}
                  />
                </Form.Item>

                <Form.Item
                  name={['buyer', 'cccd_number']}
                  label="Số CCCD"
                  validateTrigger={['onBlur', 'onSubmit']}
                  rules={[
                    {
                      validator: (_, val) => {
                        const cleaned = String(val || '').trim();
                        if (!cleaned || CCCD_REGEX.test(cleaned)) {
                          return Promise.resolve();
                        }
                        return Promise.reject(
                          new Error('CCCD gồm 6–20 ký tự chữ hoặc số hợp lệ.'),
                        );
                      },
                    },
                  ]}
                >
                  <Input placeholder="Nhập số CCCD nếu khách yêu cầu ghi nhận" maxLength={20} />
                </Form.Item>

                <Form.Item
                  name={['buyer', 'address']}
                  label="Địa chỉ"
                  rules={[{ max: 500, message: 'Tối đa 500 ký tự.' }]}
                >
                  <Input placeholder="Quận/Huyện, Tỉnh/Thành phố" maxLength={500} />
                </Form.Item>
              </div>

              <Divider style={{ marginBlock: 12 }} />

              <div className="sales-form-two-col">
                <Form.Item
                  name="sale_price"
                  label={
                    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 8 }}>
                      <span>Giá bán thực thu (VND)</span>
                      {listedPriceNumber !== null &&
                      effectiveSummaryPrice !== listedPriceNumber ? (
                        <button
                          type="button"
                          onClick={() => form.setFieldValue('sale_price', listedPriceNumber)}
                          style={{
                            border: 'none',
                            background: 'none',
                            padding: 0,
                            color: '#0F766E',
                            fontSize: 12,
                            cursor: 'pointer',
                            display: 'inline-flex',
                            alignItems: 'center',
                            gap: 4,
                          }}
                        >
                          <RotateCcw size={12} />
                          <span>Lấy giá niêm yết</span>
                        </button>
                      ) : null}
                    </span>
                  }
                  validateTrigger={['onBlur', 'onSubmit']}
                  rules={[
                    { required: true, message: 'Nhập giá bán thực tế.' },
                    {
                      validator: (_, val) => {
                        if (val === undefined || val === null || val === '') {
                          return Promise.resolve();
                        }
                        const num = Number(val);
                        if (!Number.isFinite(num) || num < 0) {
                          return Promise.reject(new Error('Giá bán không được nhỏ hơn 0 đồng.'));
                        }
                        return Promise.resolve();
                      },
                    },
                  ]}
                >
                  <InputNumber
                    style={{ width: '100%' }}
                    placeholder="Tự điền theo giá bán lẻ niêm yết"
                    formatter={(val) =>
                      val === undefined || val === null || val === ''
                        ? ''
                        : String(val).replace(/\B(?=(\d{3})+(?!\d))/g, '.')
                    }
                    parser={(val) => String(val || '').replace(/[^\d-]/g, '')}
                    suffix="₫"
                  />
                </Form.Item>

                <Form.Item
                  name="payment_method"
                  label="Phương thức thanh toán"
                  rules={[{ required: true, message: 'Chọn phương thức thanh toán.' }]}
                >
                  <Radio.Group
                    className="sales-payment-radio-group"
                    optionType="button"
                    buttonStyle="solid"
                    options={PAYMENT_OPTIONS}
                  />
                </Form.Item>
              </div>

              <Form.Item
                name="note"
                label="Ghi chú bàn giao"
                style={{ marginBottom: 20 }}
              >
                <Input.TextArea
                  rows={2}
                  maxLength={500}
                  showCount
                  placeholder="Ví dụ: Khách kiểm tra ngoại quan và quét tem QR tại quầy"
                />
              </Form.Item>
            </Card>
          </div>

          {/* Cột phải Sticky: Tóm tắt hóa đơn & Xem trước kích hoạt bảo hành */}
          <div className="sales-summary-rail">
            <Card
              className="app-card"
              title="Tóm tắt hóa đơn & Bảo hành"
              styles={{ body: { padding: 20 } }}
            >
              {!resolvedSelectedDevice ? (
                <Empty
                  image={Empty.PRESENTED_IMAGE_SIMPLE}
                  description="Chọn một thiết bị bên trái để xem trước bảo hành và thanh toán."
                />
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
                  <div>
                    <div style={{ fontWeight: 700, fontSize: 15, color: '#0F172A' }}>
                      {[
                        resolvedSelectedDevice.device_model?.brand,
                        resolvedSelectedDevice.device_model?.model_name,
                        resolvedSelectedDevice.device_model?.storage_capacity,
                      ]
                        .filter(Boolean)
                        .join(' ')}
                    </div>
                    <div
                      style={{
                        fontSize: 12.5,
                        color: '#64748B',
                        marginTop: 4,
                        display: 'flex',
                        flexWrap: 'wrap',
                        gap: '2px 10px',
                      }}
                    >
                      <span>
                        IMEI: <span className="mono-nowrap">{resolvedSelectedDevice.imei_1}</span>
                      </span>
                      {resolvedSelectedDevice.latest_score !== null &&
                      resolvedSelectedDevice.latest_score !== undefined ? (
                        <span className="tabular-nums">
                          {resolvedSelectedDevice.latest_score}/100 điểm
                        </span>
                      ) : null}
                    </div>
                  </div>

                  {warrantyPreview ? (
                    <div
                      style={{
                        padding: 14,
                        borderRadius: 10,
                        backgroundColor: '#F0FDFA',
                        border: '1px solid #99F6E4',
                      }}
                    >
                      <div
                        style={{
                          display: 'flex',
                          alignItems: 'center',
                          justifyContent: 'space-between',
                          gap: 8,
                        }}
                      >
                        <span
                          style={{
                            display: 'inline-flex',
                            alignItems: 'center',
                            gap: 6,
                            fontWeight: 700,
                            color: '#0F766E',
                            fontSize: 13.5,
                          }}
                        >
                          <ShieldCheck size={16} aria-hidden="true" />
                          <span>Bảo hành điện tử dự kiến</span>
                        </span>
                        <span
                          className="tabular-nums"
                          style={{ fontWeight: 700, color: '#0F766E', fontSize: 14 }}
                        >
                          {warrantyPreview.months} tháng
                        </span>
                      </div>
                      <div style={{ fontSize: 12.5, color: '#115E59', marginTop: 6 }}>
                        Áp dụng theo {warrantyPreview.gradeLabel} (A: 12 · B: 6 · C: 3 tháng).
                      </div>
                      <div
                        className="tabular-nums"
                        style={{
                          marginTop: 8,
                          paddingTop: 8,
                          borderTop: '1px dashed #99F6E4',
                          display: 'flex',
                          justifyContent: 'space-between',
                          fontSize: 12.5,
                          color: '#0F172A',
                        }}
                      >
                        <span>Hiệu lực dự kiến</span>
                        <strong>
                          {formatDateVi(warrantyPreview.startIso)} –{' '}
                          {formatDateVi(warrantyPreview.endIso)}
                        </strong>
                      </div>
                    </div>
                  ) : null}

                  <div
                    style={{
                      display: 'flex',
                      flexDirection: 'column',
                      gap: 8,
                      paddingTop: 4,
                      borderTop: '1px solid #E2E8F0',
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 13.5 }}>
                      <span style={{ color: '#64748B' }}>Giá bán lẻ niêm yết</span>
                      <span className="tabular-nums" style={{ fontWeight: 500 }}>
                        {formatVnd(listedPriceNumber)}
                      </span>
                    </div>
                    <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 13.5 }}>
                      <span style={{ color: '#64748B' }}>Thanh toán bằng</span>
                      <span style={{ fontWeight: 500 }}>
                        {PAYMENT_METHOD_META[watchedPaymentMethod] || 'Chuyển khoản'}
                      </span>
                    </div>
                    <div
                      style={{
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'baseline',
                        paddingTop: 8,
                        borderTop: '1px solid #E2E8F0',
                      }}
                    >
                      <span style={{ fontWeight: 600, color: '#0F172A' }}>Tổng thanh toán</span>
                      <span
                        className="tabular-nums"
                        style={{ fontSize: 22, fontWeight: 700, color: '#0F766E' }}
                      >
                        {effectiveSummaryPrice !== null &&
                        Number.isFinite(effectiveSummaryPrice) &&
                        effectiveSummaryPrice >= 0
                          ? formatVnd(effectiveSummaryPrice)
                          : '—'}
                      </span>
                    </div>
                  </div>

                  <Button
                    type="primary"
                    htmlType="submit"
                    size="large"
                    block
                    icon={<ReceiptText size={17} />}
                    loading={submitting}
                    disabled={devDataMode !== 'live' || !resolvedSelectedDevice}
                  >
                    Xuất hóa đơn & Kích hoạt bảo hành
                  </Button>
                  {!isFormReady && devDataMode === 'live' ? (
                    <Typography.Text type="secondary" style={{ fontSize: 12, textAlign: 'center' }}>
                      Điền họ tên và số điện thoại người mua để hoàn tất thanh toán.
                    </Typography.Text>
                  ) : null}
                </div>
              )}
            </Card>
          </div>
        </div>
      </Form>
    );
  };

  const renderHistoryTab = () => (
    <Card className="app-card" styles={{ body: { padding: 16 } }}>
      <div
        style={{
          display: 'flex',
          flexWrap: 'wrap',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 10,
          marginBottom: 14,
        }}
      >
        <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 8, flex: 1 }}>
          <Input
            value={historySearchInput}
            onChange={(e) => setHistorySearchInput(e.target.value)}
            onPressEnter={() => {
              setHistoryPage(1);
              setHistorySearchApplied(normalizeScannerValue(historySearchInput));
            }}
            allowClear
            onClear={() => {
              setHistorySearchInput('');
              setHistorySearchApplied('');
              setHistoryPage(1);
            }}
            prefix={<Search size={15} color="#64748B" />}
            placeholder="Tìm mã hóa đơn, IMEI, mã phiếu hoặc tên khách..."
            aria-label="Tìm hóa đơn bán lẻ"
            style={{ width: 320, maxWidth: '100%' }}
          />
          <Select
            value={historyPaymentFilter || undefined}
            allowClear
            placeholder="Phương thức thanh toán"
            style={{ width: 195, maxWidth: '100%' }}
            options={PAYMENT_OPTIONS}
            onChange={(val) => {
              setHistoryPaymentFilter(val || '');
              setHistoryPage(1);
            }}
          />
          {historySearchApplied || historyPaymentFilter ? (
            <Button
              size="small"
              onClick={() => {
                setHistorySearchInput('');
                setHistorySearchApplied('');
                setHistoryPaymentFilter('');
                setHistoryPage(1);
              }}
            >
              Xóa bộ lọc
            </Button>
          ) : null}
          <Tooltip title="Tải lại lịch sử hóa đơn">
            <Button
              icon={<RefreshCw size={15} />}
              aria-label="Tải lại lịch sử hóa đơn"
              loading={effectiveHistory.loading}
              onClick={() => fetchInvoices()}
            />
          </Tooltip>
        </div>

        <div
          className="tabular-nums"
          style={{
            fontSize: 13.5,
            color: '#475569',
            whiteSpace: 'nowrap',
          }}
        >
          Tổng thu:{' '}
          <strong style={{ color: '#0F766E', fontSize: 15 }}>
            {formatVnd(effectiveHistory.totalRevenue)}
          </strong>
        </div>
      </div>

      {effectiveHistory.error ? (
        <Alert
          type="error"
          showIcon
          message={effectiveHistory.error}
          action={
            <Button size="small" onClick={() => fetchInvoices()}>
              Thử lại
            </Button>
          }
        />
      ) : (
        <>
          <div className="device-desktop-table">
            <Table
              rowKey="invoice_id"
              className="devices-compact-table"
              loading={effectiveHistory.loading}
              columns={historyColumns}
              dataSource={effectiveHistory.items}
              pagination={false}
              locale={{
                emptyText: (
                  <Empty
                    image={Empty.PRESENTED_IMAGE_SIMPLE}
                    description="Chưa có hóa đơn bán lẻ nào khớp bộ lọc."
                  />
                ),
              }}
            />
          </div>

          <div className="device-mobile-cards">
            {effectiveHistory.loading ? (
              <Skeleton active paragraph={{ rows: 4 }} />
            ) : effectiveHistory.items.length === 0 ? (
              <Empty
                image={Empty.PRESENTED_IMAGE_SIMPLE}
                description="Chưa có hóa đơn bán lẻ nào khớp bộ lọc."
              />
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                {effectiveHistory.items.map((rec) => {
                  const model = rec.device_model || {};
                  return (
                    <div
                      key={rec.invoice_id}
                      style={{
                        border: '1px solid #E2E8F0',
                        borderRadius: 10,
                        padding: 12,
                        backgroundColor: '#FFFFFF',
                        display: 'flex',
                        flexDirection: 'column',
                        gap: 8,
                      }}
                    >
                      <div
                        style={{
                          display: 'flex',
                          justifyContent: 'space-between',
                          alignItems: 'center',
                          gap: 8,
                        }}
                      >
                        <span className="mono-nowrap" style={{ fontWeight: 700, fontSize: 13.5 }}>
                          {rec.invoice_code}
                        </span>
                        <span
                          className="tabular-nums"
                          style={{ fontWeight: 700, color: '#0F766E', fontSize: 14 }}
                        >
                          {formatVnd(rec.sale_price)}
                        </span>
                      </div>
                      <Link
                        to={`/admin/devices/${rec.device_id}`}
                        style={{ fontWeight: 600, color: '#0F172A' }}
                      >
                        {[model.brand, model.model_name, model.storage_capacity]
                          .filter(Boolean)
                          .join(' ')}
                      </Link>
                      <div style={{ fontSize: 12.5, color: '#64748B' }}>
                        <span className="mono-nowrap">{rec.imei_1}</span> ·{' '}
                        {rec.buyer?.full_name} ({rec.buyer?.masked_phone_number})
                      </div>
                      <div
                        className="tabular-nums"
                        style={{
                          display: 'flex',
                          justifyContent: 'space-between',
                          alignItems: 'center',
                          flexWrap: 'wrap',
                          gap: 8,
                          fontSize: 12.5,
                        }}
                      >
                        <span>
                          BH {rec.warranty_months} tháng ({formatDateVi(rec.warranty_start_date)} –{' '}
                          {formatDateVi(rec.warranty_end_date)})
                        </span>
                        <div style={{ display: 'inline-flex', gap: 6 }}>
                          <Button
                            size="small"
                            icon={<Printer size={14} />}
                            onClick={() => printSalesInvoiceReceipt(rec)}
                          >
                            In
                          </Button>
                          <LinkButton
                            size="small"
                            to={`/admin/warranties?query=${encodeURIComponent(rec.imei_1)}`}
                          >
                            Bảo hành
                          </LinkButton>
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          {effectiveHistory.total > 20 ? (
            <div style={{ display: 'flex', justifyContent: 'flex-end', marginTop: 14 }}>
              <Pagination
                current={historyPage}
                pageSize={20}
                total={effectiveHistory.total}
                showSizeChanger={false}
                onChange={(nextPage) => setHistoryPage(nextPage)}
              />
            </div>
          ) : null}
        </>
      )}
    </Card>
  );

  return (
    <div style={{ maxWidth: 1360, margin: '0 auto', display: 'flex', flexDirection: 'column', gap: 16 }}>
      <div
        style={{
          display: 'flex',
          flexWrap: 'wrap',
          justifyContent: 'space-between',
          alignItems: 'flex-end',
          gap: 12,
        }}
      >
        <div>
          <Typography.Title level={3} style={{ margin: 0 }}>
            Bán lẻ & Hóa đơn
          </Typography.Title>
          <Typography.Text type="secondary" style={{ display: 'block', marginTop: 2 }}>
            Chọn thiết bị đã dán tem QR để xuất hóa đơn và kích hoạt bảo hành điện tử theo hạng.
          </Typography.Text>
        </div>
        {showDevSwitcher ? (
          <div className="intake-segmented-wrap">
            <Segmented
              size="small"
              value={devDataMode}
              options={DEV_BREAKUI_OPTIONS}
              onChange={handleDevModeChange}
            />
          </div>
        ) : null}
      </div>

      <Tabs
        activeKey={activeTab}
        onChange={handleTabChange}
        items={[
          {
            key: 'create',
            label: `Lập hóa đơn (${effectiveReadyDevices.length})`,
            children: renderCreateInvoiceTab(),
          },
          {
            key: 'history',
            label: `Lịch sử hóa đơn (${effectiveHistory.allTotal})`,
            children: renderHistoryTab(),
          },
        ]}
      />
    </div>
  );
}
