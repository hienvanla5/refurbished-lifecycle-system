import {
  Alert,
  App as AntApp,
  Button,
  Card,
  Divider,
  Empty,
  Form,
  Image,
  Input,
  Pagination,
  Segmented,
  Select,
  Skeleton,
  Table,
  Tabs,
  Tooltip,
  Typography,
  Upload,
} from 'antd';
import {
  AlertTriangle,
  Camera,
  CheckCircle2,
  ChevronRight,
  Clock,
  ExternalLink,
  RefreshCw,
  Search,
  ShieldAlert,
  ShieldCheck,
  Trash2,
  Wrench,
} from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';

import { resolveMediaUrl } from '../api/client';
import { devicesApi } from '../api/devicesApi';
import { warrantiesApi } from '../api/warrantiesApi';
import { LinkButton } from '../components/common/LinkButton';
import { StatusBadge } from '../components/common/StatusBadge';
import {
  WarrantyStatusPill,
  WarrantyTicketModal,
} from '../components/warranties/WarrantyTicketModal';
import {
  PAYMENT_METHOD_META,
  WARRANTY_TICKET_STATUS_META,
  WARRANTY_TICKET_STATUS_ORDER,
  formatDateTimeVi,
  formatDateVi,
  formatDeviceModelName,
  formatVnd,
  humanizeApiMessage,
  normalizeScannerValue,
} from '../constants/deviceMeta';
import { useAuth } from '../context/authContextStore';
import { useDevFixtureModule } from '../hooks/useDevFixtureModule';

const loadWarrantiesDevFixtures = () =>
  import.meta.env.DEV
    ? import('../components/warranties/warrantiesDevFixtures')
    : Promise.resolve(null);

const DEV_BREAKUI_OPTIONS = [
  { label: 'Dữ liệu thật', value: 'live' },
  { label: 'Còn hạn BH', value: 'lookup-active' },
  { label: 'Hết hạn BH', value: 'lookup-expired' },
  { label: 'Danh sách biên', value: 'tickets-worst' },
  { label: 'Rỗng', value: 'empty' },
];

const ACCEPTED_IMAGE_TYPES = new Set(['image/jpeg', 'image/png', 'image/webp']);
const MAX_IMAGE_SIZE_BYTES = 10 * 1024 * 1024;

function WarrantyCreateForm({
  deviceId,
  canUploadIntake,
  techSelectOptions,
  devDataMode,
  onCreated,
}) {
  const { message } = AntApp.useApp();
  const [form] = Form.useForm();
  const [uploadingIntake, setUploadingIntake] = useState(false);
  const [intakeImageUrl, setIntakeImageUrl] = useState(null);
  const [creatingTicket, setCreatingTicket] = useState(false);
  const [createError, setCreateError] = useState(null);

  const handleUploadIntakeImage = async ({ file, onSuccess, onError }) => {
    if (!ACCEPTED_IMAGE_TYPES.has(file.type)) {
      message.error('Chỉ hỗ trợ ảnh JPG, PNG hoặc WEBP.');
      onError?.(new Error('Invalid type'));
      return;
    }
    if (file.size > MAX_IMAGE_SIZE_BYTES) {
      message.error('Ảnh vượt quá giới hạn 10MB.');
      onError?.(new Error('File too large'));
      return;
    }
    setUploadingIntake(true);
    try {
      const res = await devicesApi.uploadDeviceImage(deviceId, {
        imageType: 'WARRANTY_INTAKE',
        file,
      });
      const url = res?.data?.image?.image_url || null;
      setIntakeImageUrl(url);
      message.success('Đã tải ảnh hiện trạng tiếp nhận bảo hành.');
      onSuccess?.(res?.data);
    } catch (err) {
      message.error(humanizeApiMessage(err.message) || 'Chưa tải được ảnh tiếp nhận.');
      onError?.(err);
    } finally {
      setUploadingIntake(false);
    }
  };

  const handleCreateTicket = async (values) => {
    setCreatingTicket(true);
    setCreateError(null);
    try {
      const res = await warrantiesApi.createTicket({
        device_id: deviceId,
        issue_description: values.issue_description?.trim(),
        technician_id: values.technician_id || undefined,
        intake_image_url: intakeImageUrl || undefined,
      });
      const created = res?.data;
      message.success(`Đã lập phiếu bảo hành ${created.ticket_code}.`);
      form.resetFields();
      setIntakeImageUrl(null);
      await onCreated?.(created);
    } catch (err) {
      setCreateError(
        humanizeApiMessage(err.message) || 'Chưa thể tạo phiếu bảo hành. Vui lòng thử lại.',
      );
    } finally {
      setCreatingTicket(false);
    }
  };

  return (
    <Form
      form={form}
      layout="vertical"
      onFinish={handleCreateTicket}
      requiredMark="optional"
    >
      {createError ? (
        <Alert
          type="error"
          showIcon
          message={createError}
          style={{ marginBottom: 14 }}
          closable
          onClose={() => setCreateError(null)}
        />
      ) : null}

      <Form.Item
        name="issue_description"
        label="Mô tả tình trạng lỗi khách phản ánh"
        style={{ marginBottom: 20 }}
        validateTrigger={['onBlur', 'onSubmit']}
        rules={[
          {
            required: true,
            whitespace: true,
            message: 'Nhập mô tả lỗi để kỹ thuật viên kiểm tra.',
          },
          { min: 5, message: 'Mô tả sự cố cần tối thiểu 5 ký tự.' },
        ]}
      >
        <Input.TextArea
          rows={4}
          maxLength={2000}
          showCount
          placeholder="Ví dụ: Loa ngoài bị rè khi bật lớn, ngoại quan không rơi vỡ hay vào nước..."
        />
      </Form.Item>

      <Form.Item name="technician_id" label="Phân công kỹ thuật viên">
        <Select
          allowClear
          placeholder="Để trống nếu chuyển vào hàng chờ tự nhận"
          options={techSelectOptions}
        />
      </Form.Item>

      {canUploadIntake ? (
        <Form.Item label="Ảnh hiện trạng tiếp nhận">
          {intakeImageUrl ? (
            <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
              <Image
                src={resolveMediaUrl(intakeImageUrl)}
                alt="Ảnh tiếp nhận bảo hành"
                width={88}
                height={66}
                style={{ objectFit: 'cover', borderRadius: 8, border: '1px solid #CBD5E1' }}
              />
              <Button
                size="small"
                danger
                icon={<Trash2 size={14} />}
                onClick={() => setIntakeImageUrl(null)}
              >
                Gỡ ảnh
              </Button>
            </div>
          ) : (
            <Upload
              accept="image/jpeg,image/png,image/webp"
              showUploadList={false}
              customRequest={handleUploadIntakeImage}
              disabled={devDataMode !== 'live' || uploadingIntake}
            >
              <Button
                icon={<Camera size={15} />}
                loading={uploadingIntake}
                disabled={devDataMode !== 'live'}
              >
                Tải ảnh ngoại quan lúc nhận
              </Button>
            </Upload>
          )}
        </Form.Item>
      ) : null}

      <Button
        type="primary"
        htmlType="submit"
        size="large"
        block
        icon={<Wrench size={16} />}
        loading={creatingTicket}
        disabled={devDataMode !== 'live'}
      >
        Tạo phiếu bảo hành
      </Button>
    </Form>
  );
}

export function WarrantiesPage() {
  const { user } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();

  const initialQuery = searchParams.get('query') || '';
  const initialTicketSearch = searchParams.get('q') || '';
  const initialTab = searchParams.get('tab');
  const devDataMode = import.meta.env.DEV ? searchParams.get('data') || 'live' : 'live';
  const showDevSwitcher = import.meta.env.DEV && searchParams.get('dev') === '1';
  const warrantiesDevFixtures = useDevFixtureModule(
    devDataMode !== 'live' && devDataMode !== 'empty',
    loadWarrantiesDevFixtures,
  );

  const [activeTab, setActiveTab] = useState(
    initialQuery ||
      initialTab === 'lookup' ||
      devDataMode === 'lookup-active' ||
      devDataMode === 'lookup-expired'
      ? 'lookup'
      : 'tickets',
  );

  // State tra cứu & lập phiếu (WEB-017)
  const [lookupInput, setLookupInput] = useState(initialQuery);
  const [lookupState, setLookupState] = useState({
    loading: false,
    data: null,
    error: null,
    notFound: false,
  });

  // State danh sách & xử lý phiếu (WEB-018)
  const [technicians, setTechnicians] = useState([]);
  const [statusFilter, setStatusFilter] = useState('OPEN');
  const [techFilter, setTechFilter] = useState('');
  const [ticketSearchInput, setTicketSearchInput] = useState(initialTicketSearch);
  const [ticketSearchApplied, setTicketSearchApplied] = useState(initialTicketSearch);
  const [ticketPage, setTicketPage] = useState(1);
  const [ticketsState, setTicketsState] = useState({
    loading: true,
    items: [],
    total: 0,
    allTotal: 0,
    openCount: 0,
    unassignedCount: 0,
    statusCounts: {},
    error: null,
  });
  const [activeTicket, setActiveTicket] = useState(null);

  const fetchTechnicians = useCallback(async () => {
    try {
      const res = await warrantiesApi.listTechnicians();
      setTechnicians(Array.isArray(res?.data?.items) ? res.data.items : []);
    } catch {
      // Giữ danh sách rỗng nếu không tải được
    }
  }, []);

  const fetchTickets = useCallback(
    async ({
      page = ticketPage,
      statusKey = statusFilter,
      techKey = techFilter,
      search = ticketSearchApplied,
    } = {}) => {
      setTicketsState((prev) => ({ ...prev, loading: true, error: null }));
      try {
        const res = await warrantiesApi.listTickets({
          ticketStatus:
            statusKey && statusKey !== 'ALL' && statusKey !== 'OPEN' ? statusKey : undefined,
          openOnly: statusKey === 'OPEN',
          technicianId: techKey && techKey !== 'UNASSIGNED' ? techKey : undefined,
          unassignedOnly: techKey === 'UNASSIGNED',
          search: search || undefined,
          page,
          pageSize: 20,
        });
        const data = res?.data || {};
        setTicketsState({
          loading: false,
          items: Array.isArray(data.items) ? data.items : [],
          total: Number(data.total || 0),
          allTotal: Number(data.all_total || 0),
          openCount: Number(data.open_count || 0),
          unassignedCount: Number(data.unassigned_count || 0),
          statusCounts: data.status_counts || {},
          error: null,
        });
      } catch (err) {
        setTicketsState((prev) => ({
          ...prev,
          loading: false,
          error: humanizeApiMessage(err.message) || 'Chưa tải được danh sách phiếu bảo hành.',
        }));
      }
    },
    [statusFilter, techFilter, ticketPage, ticketSearchApplied],
  );

  const runLookup = useCallback(
    async (rawTerm) => {
      const cleaned = normalizeScannerValue(rawTerm);
      if (!cleaned) {
        setLookupState({
          loading: false,
          data: null,
          error: 'Nhập IMEI 15 số, mã QR hoặc mã hóa đơn trước khi tra cứu.',
          notFound: false,
        });
        return;
      }
      setLookupInput(cleaned);
      setLookupState({ loading: true, data: null, error: null, notFound: false });
      try {
        const res = await warrantiesApi.lookupWarranty(cleaned);
        setLookupState({
          loading: false,
          data: res?.data || null,
          error: null,
          notFound: !res?.data,
        });
        if (Array.isArray(res?.data?.available_technicians)) {
          setTechnicians(res.data.available_technicians);
        }
      } catch (err) {
        setLookupState({
          loading: false,
          data: null,
          error:
            humanizeApiMessage(err.message) ||
            'Không tìm thấy hồ sơ thiết bị hoặc hóa đơn khớp mã tra cứu.',
          notFound: err.status === 404,
        });
      }
    },
    [],
  );

  useEffect(() => {
    if (devDataMode !== 'live') {
      return;
    }
    const timer = window.setTimeout(() => {
      fetchTechnicians();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [devDataMode, fetchTechnicians]);

  useEffect(() => {
    if (devDataMode !== 'live') {
      return;
    }
    const timer = window.setTimeout(() => {
      fetchTickets({
        page: ticketPage,
        statusKey: statusFilter,
        techKey: techFilter,
        search: ticketSearchApplied,
      });
    }, 0);
    return () => window.clearTimeout(timer);
  }, [devDataMode, fetchTickets, statusFilter, techFilter, ticketPage, ticketSearchApplied]);

  useEffect(() => {
    if (devDataMode !== 'live' || !initialQuery) {
      return;
    }
    const timer = window.setTimeout(() => {
      setActiveTab('lookup');
      runLookup(initialQuery);
    }, 0);
    return () => window.clearTimeout(timer);
  }, [devDataMode, initialQuery, runLookup]);

  useEffect(() => {
    if (devDataMode !== 'live' || !initialTicketSearch) {
      return;
    }
    const timer = window.setTimeout(() => {
      setActiveTab('tickets');
      setStatusFilter('ALL');
      setTicketPage(1);
      setTicketSearchInput(initialTicketSearch);
      setTicketSearchApplied(initialTicketSearch);
    }, 0);
    return () => window.clearTimeout(timer);
  }, [devDataMode, initialTicketSearch]);

  const effectiveLookup = useMemo(() => {
    if (devDataMode === 'lookup-active') {
      return {
        loading: false,
        data: warrantiesDevFixtures?.WORST_CASE_LOOKUP_ACTIVE || null,
        error: null,
        notFound: false,
      };
    }
    if (devDataMode === 'lookup-expired') {
      return {
        loading: false,
        data: warrantiesDevFixtures?.WORST_CASE_LOOKUP_EXPIRED || null,
        error: null,
        notFound: false,
      };
    }
    if (devDataMode === 'empty') {
      return { loading: false, data: null, error: null, notFound: false };
    }
    return lookupState;
  }, [devDataMode, lookupState, warrantiesDevFixtures]);

  const effectiveTechnicians = useMemo(() => {
    if (devDataMode !== 'live') {
      return warrantiesDevFixtures?.WORST_CASE_TECHNICIANS || [];
    }
    if (effectiveLookup.data?.available_technicians?.length) {
      return effectiveLookup.data.available_technicians;
    }
    return technicians;
  }, [devDataMode, effectiveLookup.data, technicians, warrantiesDevFixtures]);

  const effectiveTickets = useMemo(() => {
    if (devDataMode === 'empty') {
      return {
        loading: false,
        items: [],
        total: 0,
        allTotal: 0,
        openCount: 0,
        unassignedCount: 0,
        statusCounts: {},
        error: null,
      };
    }
    if (devDataMode !== 'live') {
      const devTickets = warrantiesDevFixtures?.WORST_CASE_WARRANTY_TICKETS || [];
      return {
        loading: false,
        items: devTickets,
        total: devTickets.length,
        allTotal: devTickets.length,
        openCount: 2,
        unassignedCount: 1,
        statusCounts: { RECEIVED: 1, DIAGNOSING: 0, REPAIRING: 1, COMPLETED: 0, REJECTED: 1 },
        error: null,
      };
    }
    return ticketsState;
  }, [devDataMode, ticketsState, warrantiesDevFixtures]);

  const techSelectOptions = useMemo(
    () =>
      effectiveTechnicians.map((tech) => ({
        value: tech.user_id,
        label: `${tech.full_name} (${tech.open_ticket_count} phiếu mở)`,
      })),
    [effectiveTechnicians],
  );

  const handleTicketCreatedFromLookup = useCallback(async () => {
    const imei = effectiveLookup.data?.imei_1;
    await Promise.all([
      imei ? runLookup(imei) : Promise.resolve(),
      fetchTickets({ page: 1 }),
      fetchTechnicians(),
    ]);
    setTicketPage(1);
  }, [effectiveLookup.data?.imei_1, fetchTechnicians, fetchTickets, runLookup]);

  const handleTabChange = (nextKey) => {
    setActiveTab(nextKey);
    const next = new URLSearchParams(searchParams);
    next.set('tab', nextKey);
    setSearchParams(next, { replace: true });
  };

  const handleDevModeChange = (mode) => {
    const next = new URLSearchParams(searchParams);
    next.set('dev', '1');
    next.set('data', mode);
    setSearchParams(next, { replace: true });
    if (mode === 'lookup-active' || mode === 'lookup-expired') {
      setActiveTab('lookup');
    } else if (mode === 'tickets-worst') {
      setActiveTab('tickets');
    }
  };

  const handleTicketModalUpdated = async (updated) => {
    setActiveTicket(updated);
    await Promise.all([fetchTickets(), fetchTechnicians()]);
    if (effectiveLookup.data && effectiveLookup.data.device_id === updated?.device_id) {
      runLookup(effectiveLookup.data.imei_1);
    }
  };

  const ticketColumns = useMemo(
    () => [
      {
        title: 'Phiếu bảo hành',
        key: 'ticket',
        width: 170,
        render: (_, rec) => (
          <div style={{ minWidth: 0 }}>
            <div className="mono-nowrap" style={{ fontWeight: 700, fontSize: 13.5, color: '#0F172A' }}>
              {rec.ticket_code}
            </div>
            <div className="tabular-nums" style={{ fontSize: 12, color: '#64748B', marginTop: 2 }}>
              {formatDateTimeVi(rec.created_at)}
            </div>
          </div>
        ),
      },
      {
        title: 'Thiết bị & Khách hàng',
        key: 'device',
        render: (_, rec) => {
          const model = rec.device_model || {};
          return (
            <div style={{ minWidth: 0 }}>
              <div style={{ fontWeight: 600, color: '#0F172A' }}>
                {[formatDeviceModelName(model.brand, model.model_name), model.storage_capacity]
                  .filter(Boolean)
                  .join(' ')}
              </div>
              <div style={{ fontSize: 12, color: '#64748B', marginTop: 2 }}>
                <span className="mono-nowrap">{rec.imei_1}</span> · {rec.buyer?.full_name} (
                <span className="mono-nowrap">{rec.buyer?.masked_phone_number}</span>)
              </div>
            </div>
          );
        },
      },
      {
        title: 'Trạng thái',
        key: 'status',
        width: 160,
        render: (_, rec) => <WarrantyStatusPill status={rec.ticket_status} size="sm" />,
      },
      {
        title: 'Sự cố phản ánh',
        key: 'issue',
        render: (_, rec) => (
          <div
            style={{
              fontSize: 13,
              color: '#334155',
              display: '-webkit-box',
              WebkitLineClamp: 2,
              WebkitBoxOrient: 'vertical',
              overflow: 'hidden',
            }}
            title={rec.issue_description}
          >
            {rec.issue_description}
          </div>
        ),
      },
      {
        title: 'Kỹ thuật viên',
        key: 'technician',
        width: 165,
        render: (_, rec) =>
          rec.technician_name ? (
            <span style={{ fontWeight: 500, color: '#0F172A', fontSize: 13 }}>
              {rec.technician_name}
            </span>
          ) : (
            <span style={{ color: '#D97706', fontSize: 12.5, fontWeight: 500 }}>
              Chưa phân công
            </span>
          ),
      },
      {
        title: 'Xử lý',
        key: 'actions',
        width: 96,
        align: 'right',
        render: (_, rec) => {
          const isOpen = (rec.allowed_next_statuses || []).length > 0;
          return (
            <Button
              type={isOpen ? 'primary' : 'default'}
              ghost={isOpen}
              size="small"
              onClick={(e) => {
                e.stopPropagation();
                setActiveTicket(rec);
              }}
            >
              {isOpen ? 'Cập nhật' : 'Xem'}
            </Button>
          );
        },
      },
    ],
    [],
  );

  const renderLookupTab = () => {
    const data = effectiveLookup.data;
    const invoice = data?.sales_invoice || null;
    const model = data?.device_model || {};
    const deviceTitle = [
      formatDeviceModelName(model.brand, model.model_name),
      model.storage_capacity,
    ]
      .filter(Boolean)
      .join(' ');
    const canUploadIntake = user?.role === 'SALESPERSON' || user?.role === 'ADMIN';

    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
        <Card className="app-card" styles={{ body: { padding: 16 } }}>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10, alignItems: 'center' }}>
            <Input
              value={lookupInput}
              onChange={(e) => setLookupInput(e.target.value)}
              onPressEnter={() => runLookup(lookupInput)}
              allowClear
              size="large"
              prefix={<Search size={16} color="#64748B" />}
              placeholder="Quét hoặc nhập IMEI 15 số, mã QR, đường dẫn /trace/... hoặc mã hóa đơn INV-..."
              aria-label="Tra cứu hạn bảo hành theo IMEI, mã QR hoặc mã hóa đơn"
              style={{ flex: 1, minWidth: 240 }}
            />
            <Button
              type="primary"
              size="large"
              icon={<Search size={16} />}
              loading={effectiveLookup.loading}
              onClick={() => runLookup(lookupInput)}
              disabled={devDataMode !== 'live'}
            >
              Tra cứu bảo hành
            </Button>
          </div>
        </Card>

        {effectiveLookup.loading ? (
          <Card className="app-card">
            <Skeleton active paragraph={{ rows: 5 }} />
          </Card>
        ) : effectiveLookup.error ? (
          <Card className="app-card">
            <Empty
              image={Empty.PRESENTED_IMAGE_SIMPLE}
              description={effectiveLookup.error}
            />
          </Card>
        ) : !data ? (
          <Card className="app-card">
            <Empty
              image={Empty.PRESENTED_IMAGE_SIMPLE}
              description="Quét tem QR hoặc nhập IMEI 15 số để kiểm tra hạn bảo hành điện tử và lập phiếu tiếp nhận."
            />
          </Card>
        ) : (
          <div className="warranty-lookup-grid">
            {/* Cột trái: Kết quả kiểm tra hạn bảo hành + lịch sử */}
            <div style={{ display: 'flex', flexDirection: 'column', gap: 16, minWidth: 0 }}>
              <Card className="app-card" styles={{ body: { padding: 20 } }}>
                <div
                  style={{
                    display: 'flex',
                    justifyContent: 'space-between',
                    alignItems: 'flex-start',
                    flexWrap: 'wrap',
                    gap: 10,
                  }}
                >
                  <div>
                    <Typography.Title level={4} style={{ margin: 0 }}>
                      {deviceTitle}
                    </Typography.Title>
                    <div
                      style={{
                        fontSize: 13,
                        color: '#475569',
                        marginTop: 4,
                        display: 'flex',
                        flexWrap: 'wrap',
                        gap: '2px 10px',
                      }}
                    >
                      <span>
                        IMEI: <span className="mono-nowrap">{data.imei_1}</span>
                      </span>
                      <span>
                        Phiếu: <span className="mono-nowrap">{data.receipt_code}</span>
                      </span>
                      {data.color ? <span>{data.color}</span> : null}
                    </div>
                  </div>
                  <div style={{ display: 'inline-flex', gap: 6, flexWrap: 'wrap' }}>
                    {data.overall_grade ? <StatusBadge grade={data.overall_grade} /> : null}
                    <StatusBadge status={data.device_status} />
                  </div>
                </div>

                {/* Banner trạng thái bảo hành điện tử nổi bật */}
                <div style={{ marginTop: 16 }}>
                  {data.warranty_status === 'ACTIVE' ? (
                    <div
                      style={{
                        padding: '14px 16px',
                        borderRadius: 10,
                        backgroundColor: '#ECFDF5',
                        border: '1px solid #A7F3D0',
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'center',
                        flexWrap: 'wrap',
                        gap: 10,
                      }}
                    >
                      <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                        <ShieldCheck size={22} color="#16A34A" aria-hidden="true" />
                        <div>
                          <div style={{ fontWeight: 700, color: '#15803D', fontSize: 15 }}>
                            Đang trong thời hạn bảo hành miễn phí
                          </div>
                          <div className="tabular-nums" style={{ fontSize: 13, color: '#166534' }}>
                            Còn <strong>{data.days_remaining} ngày</strong> · Hết hạn{' '}
                            {formatDateVi(invoice?.warranty_end_date)}
                          </div>
                        </div>
                      </div>
                      <span
                        className="tabular-nums"
                        style={{
                          padding: '4px 10px',
                          borderRadius: 999,
                          backgroundColor: '#FFFFFF',
                          border: '1px solid #A7F3D0',
                          color: '#15803D',
                          fontWeight: 700,
                          fontSize: 13,
                        }}
                      >
                        Gói {invoice?.warranty_months} tháng
                      </span>
                    </div>
                  ) : data.warranty_status === 'EXPIRED' ? (
                    <div
                      style={{
                        padding: '14px 16px',
                        borderRadius: 10,
                        backgroundColor: '#FEF2F2',
                        border: '1px solid #FECACA',
                        display: 'flex',
                        alignItems: 'flex-start',
                        gap: 10,
                      }}
                    >
                      <ShieldAlert size={22} color="#DC2626" style={{ flexShrink: 0, marginTop: 2 }} aria-hidden="true" />
                      <div>
                        <div style={{ fontWeight: 700, color: '#B91C1C', fontSize: 15 }}>
                          Đã hết hạn bảo hành miễn phí (quá hạn {data.days_expired} ngày)
                        </div>
                        <div style={{ fontSize: 13, color: '#7F1D1D', marginTop: 4 }}>
                          {data.ineligible_reason}
                        </div>
                      </div>
                    </div>
                  ) : data.warranty_status === 'IN_WARRANTY' ? (
                    <div
                      style={{
                        padding: '14px 16px',
                        borderRadius: 10,
                        backgroundColor: '#EEF2FF',
                        border: '1px solid #C7D2FE',
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'center',
                        flexWrap: 'wrap',
                        gap: 10,
                      }}
                    >
                      <div style={{ display: 'flex', alignItems: 'flex-start', gap: 10 }}>
                        <Clock size={20} color="#3730A3" style={{ flexShrink: 0, marginTop: 2 }} aria-hidden="true" />
                        <div>
                          <div style={{ fontWeight: 700, color: '#3730A3', fontSize: 14.5 }}>
                            Đang có phiếu bảo hành chưa đóng
                            {data.open_ticket ? ` (${data.open_ticket.ticket_code})` : ''}
                          </div>
                          <div style={{ fontSize: 13, color: '#312E81', marginTop: 2 }}>
                            {data.ineligible_reason}
                          </div>
                        </div>
                      </div>
                      {data.open_ticket ? (
                        <Button
                          type="primary"
                          size="small"
                          onClick={() => setActiveTicket(data.open_ticket)}
                        >
                          Mở phiếu đang xử lý
                        </Button>
                      ) : null}
                    </div>
                  ) : (
                    <div
                      style={{
                        padding: '14px 16px',
                        borderRadius: 10,
                        backgroundColor: '#FFFBEB',
                        border: '1px solid #FDE68A',
                        display: 'flex',
                        alignItems: 'center',
                        gap: 10,
                      }}
                    >
                      <AlertTriangle size={20} color="#D97706" aria-hidden="true" />
                      <div style={{ fontSize: 13.5, color: '#92400E' }}>
                        {data.ineligible_reason || 'Thiết bị chưa có hóa đơn bán lẻ.'}
                      </div>
                    </div>
                  )}
                </div>

                {/* Chi tiết hóa đơn bán lẻ gắn liền */}
                {invoice ? (
                  <>
                    <Divider style={{ marginBlock: 16 }} />
                    <div className="sales-receipt-grid">
                      <div>
                        <div className="sales-meta-label">Hóa đơn bán lẻ</div>
                        <div className="mono-nowrap" style={{ fontWeight: 700, marginTop: 2 }}>
                          {invoice.invoice_code}
                        </div>
                        <div className="tabular-nums" style={{ fontSize: 13, color: '#475569', marginTop: 4 }}>
                          Ngày bán: {formatDateTimeVi(invoice.sold_at)}
                        </div>
                        <div className="tabular-nums" style={{ fontSize: 13, color: '#475569', marginTop: 2 }}>
                          Giá bán: <strong>{formatVnd(invoice.sale_price)}</strong> (
                          {PAYMENT_METHOD_META[invoice.payment_method]})
                        </div>
                      </div>

                      <div>
                        <div className="sales-meta-label">Khách mua & Hiệu lực BH</div>
                        <div style={{ fontWeight: 600, marginTop: 2 }}>
                          {invoice.buyer?.full_name || '—'}
                        </div>
                        <div className="mono-nowrap" style={{ fontSize: 13, color: '#475569', marginTop: 4 }}>
                          SĐT: {invoice.buyer?.masked_phone_number || '—'}
                          {invoice.buyer?.masked_cccd_number
                            ? ` · CCCD: ${invoice.buyer.masked_cccd_number}`
                            : ''}
                        </div>
                        <div className="tabular-nums" style={{ fontSize: 13, color: '#475569', marginTop: 2 }}>
                          Hiệu lực: {formatDateVi(invoice.warranty_start_date)} –{' '}
                          {formatDateVi(invoice.warranty_end_date)}
                        </div>
                      </div>
                    </div>
                  </>
                ) : null}

                <div style={{ marginTop: 14, display: 'flex', flexWrap: 'wrap', gap: 8 }}>
                  <LinkButton to={`/admin/devices/${data.device_id}`} size="small">
                    Xem hồ sơ vòng đời máy
                  </LinkButton>
                  {data.qr_code ? (
                    <Button
                      href={`/trace/${data.qr_code}`}
                      target="_blank"
                      rel="noopener noreferrer"
                      size="small"
                      icon={<ExternalLink size={14} />}
                    >
                      Mở trang QR công khai
                    </Button>
                  ) : null}
                </div>
              </Card>

              {/* Lịch sử bảo hành của riêng thiết bị này */}
              <Card
                className="app-card"
                title={`Lịch sử bảo hành của thiết bị (${data.warranty_tickets?.length || 0})`}
                styles={{ body: { padding: 16 } }}
              >
                {!data.warranty_tickets?.length ? (
                  <Typography.Text type="secondary">
                    Thiết bị này chưa phát sinh phiếu bảo hành nào trước đây.
                  </Typography.Text>
                ) : (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                    {data.warranty_tickets.map((wt) => (
                      <button
                        key={wt.ticket_id}
                        type="button"
                        className="warranty-history-row"
                        onClick={() => setActiveTicket(wt)}
                      >
                        <div style={{ flex: 1, minWidth: 0, textAlign: 'left' }}>
                          <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                            <span className="mono-nowrap" style={{ fontWeight: 700, fontSize: 13.5 }}>
                              {wt.ticket_code}
                            </span>
                            <WarrantyStatusPill status={wt.ticket_status} size="sm" />
                            <span className="tabular-nums" style={{ fontSize: 12, color: '#64748B' }}>
                              {formatDateTimeVi(wt.created_at)}
                            </span>
                          </div>
                          <div style={{ fontSize: 13, color: '#334155', marginTop: 4 }}>
                            {wt.issue_description}
                          </div>
                          {wt.resolution_note ? (
                            <div style={{ fontSize: 12.5, color: '#0F766E', marginTop: 4 }}>
                              Kết quả: {wt.resolution_note}
                            </div>
                          ) : null}
                        </div>
                        <ChevronRight size={16} color="#94A3B8" style={{ flexShrink: 0 }} />
                      </button>
                    ))}
                  </div>
                )}
              </Card>
            </div>

            {/* Cột phải: Form tiếp nhận phiếu bảo hành mới */}
            <div className="sales-summary-rail">
              <Card
                className="app-card"
                title="Lập phiếu tiếp nhận bảo hành"
                styles={{ body: { padding: 20 } }}
              >
                {!data.can_create_ticket ? (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
                    <Typography.Text type="secondary">
                      Không thể tạo phiếu bảo hành miễn phí cho thiết bị này ở thời điểm hiện tại.
                    </Typography.Text>
                    {data.open_ticket ? (
                      <Button
                        type="primary"
                        onClick={() => setActiveTicket(data.open_ticket)}
                      >
                        Cập nhật phiếu {data.open_ticket.ticket_code}
                      </Button>
                    ) : null}
                  </div>
                ) : (
                  <WarrantyCreateForm
                    key={data.device_id}
                    deviceId={data.device_id}
                    canUploadIntake={canUploadIntake}
                    techSelectOptions={techSelectOptions}
                    devDataMode={devDataMode}
                    onCreated={handleTicketCreatedFromLookup}
                  />
                )}
              </Card>
            </div>
          </div>
        )}
      </div>
    );
  };

  const renderTicketsTab = () => {
    const statusPills = [
      { key: 'OPEN', label: 'Đang xử lý', count: effectiveTickets.openCount },
      { key: 'ALL', label: 'Tất cả', count: effectiveTickets.allTotal },
      ...WARRANTY_TICKET_STATUS_ORDER.map((st) => ({
        key: st,
        label: WARRANTY_TICKET_STATUS_META[st]?.label || st,
        count: effectiveTickets.statusCounts?.[st] || 0,
      })),
    ];

    const hasActiveFilters = Boolean(
      ticketSearchApplied || techFilter || (statusFilter && statusFilter !== 'OPEN'),
    );

    return (
      <Card className="app-card" styles={{ body: { padding: 16 } }}>
        {/* Hàng lọc trạng thái kèm số đếm */}
        <div
          style={{
            display: 'flex',
            flexWrap: 'wrap',
            gap: 8,
            marginBottom: 14,
          }}
        >
          {statusPills.map((pill) => {
            const isActive = statusFilter === pill.key;
            return (
              <button
                key={pill.key}
                type="button"
                className={`warranty-filter-pill${isActive ? ' is-active' : ''}`}
                onClick={() => {
                  setStatusFilter(pill.key);
                  setTicketPage(1);
                }}
              >
                <span>{pill.label}</span>
                <span className="tabular-nums warranty-filter-count">{pill.count}</span>
              </button>
            );
          })}
        </div>

        {/* Hàng tìm kiếm & lọc kỹ thuật viên */}
        <div
          style={{
            display: 'flex',
            flexWrap: 'wrap',
            alignItems: 'center',
            gap: 8,
            marginBottom: 14,
          }}
        >
          <Input
            value={ticketSearchInput}
            onChange={(e) => setTicketSearchInput(e.target.value)}
            onPressEnter={() => {
              setTicketPage(1);
              setTicketSearchApplied(normalizeScannerValue(ticketSearchInput));
            }}
            allowClear
            onClear={() => {
              setTicketSearchInput('');
              setTicketSearchApplied('');
              setTicketPage(1);
            }}
            prefix={<Search size={15} color="#64748B" />}
            placeholder="Tìm mã phiếu, hóa đơn, IMEI hoặc khách..."
            aria-label="Tìm kiếm phiếu bảo hành"
            style={{ width: 320, maxWidth: '100%' }}
          />
          <Select
            value={techFilter || undefined}
            allowClear
            placeholder="Lọc theo kỹ thuật viên"
            style={{ width: 230, maxWidth: '100%' }}
            options={[
              {
                value: 'UNASSIGNED',
                label: `Chưa phân công (${effectiveTickets.unassignedCount})`,
              },
              ...techSelectOptions,
            ]}
            onChange={(val) => {
              setTechFilter(val || '');
              setTicketPage(1);
            }}
          />
          {hasActiveFilters ? (
            <Button
              size="small"
              onClick={() => {
                setStatusFilter('OPEN');
                setTechFilter('');
                setTicketSearchInput('');
                setTicketSearchApplied('');
                setTicketPage(1);
              }}
            >
              Đặt lại bộ lọc
            </Button>
          ) : null}
          <Tooltip title="Tải lại danh sách phiếu bảo hành">
            <Button
              icon={<RefreshCw size={15} />}
              aria-label="Tải lại danh sách phiếu bảo hành"
              loading={effectiveTickets.loading}
              onClick={() => fetchTickets()}
            />
          </Tooltip>
        </div>

        {effectiveTickets.error ? (
          <Alert
            type="error"
            showIcon
            message={effectiveTickets.error}
            action={
              <Button size="small" onClick={() => fetchTickets()}>
                Thử lại
              </Button>
            }
          />
        ) : (
          <>
            <div className="device-desktop-table">
              <Table
                rowKey="ticket_id"
                className="devices-compact-table"
                loading={effectiveTickets.loading}
                columns={ticketColumns}
                dataSource={effectiveTickets.items}
                pagination={false}
                onRow={(record) => ({
                  className: 'devices-table-row-clickable',
                  onClick: () => setActiveTicket(record),
                })}
                locale={{
                  emptyText: (
                    <Empty
                      image={Empty.PRESENTED_IMAGE_SIMPLE}
                      description="Không có phiếu bảo hành nào khớp bộ lọc hiện tại."
                    >
                      <Button
                        type="primary"
                        size="small"
                        onClick={() => handleTabChange('lookup')}
                      >
                        Tra cứu & Tiếp nhận phiếu mới
                      </Button>
                    </Empty>
                  ),
                }}
              />
            </div>

            <div className="device-mobile-cards">
              {effectiveTickets.loading ? (
                <Skeleton active paragraph={{ rows: 4 }} />
              ) : effectiveTickets.items.length === 0 ? (
                <Empty
                  image={Empty.PRESENTED_IMAGE_SIMPLE}
                  description="Không có phiếu bảo hành nào khớp bộ lọc."
                />
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                  {effectiveTickets.items.map((rec) => {
                    const model = rec.device_model || {};
                    return (
                      <div
                        key={rec.ticket_id}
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
                            flexWrap: 'wrap',
                          }}
                        >
                          <span className="mono-nowrap" style={{ fontWeight: 700, fontSize: 13.5 }}>
                            {rec.ticket_code}
                          </span>
                          <WarrantyStatusPill status={rec.ticket_status} size="sm" />
                        </div>
                        <div style={{ fontWeight: 600, color: '#0F172A' }}>
                          {[
                            formatDeviceModelName(model.brand, model.model_name),
                            model.storage_capacity,
                          ]
                            .filter(Boolean)
                            .join(' ')}
                        </div>
                        <div style={{ fontSize: 12.5, color: '#64748B' }}>
                          <span className="mono-nowrap">{rec.imei_1}</span> · {rec.buyer?.full_name}
                        </div>
                        <div style={{ fontSize: 13, color: '#334155' }}>{rec.issue_description}</div>
                        <div
                          style={{
                            display: 'flex',
                            justifyContent: 'space-between',
                            alignItems: 'center',
                            gap: 8,
                          }}
                        >
                          <span style={{ fontSize: 12.5, color: '#475569' }}>
                            Kỹ thuật viên: {rec.technician_name || 'Chưa phân công'}
                          </span>
                          <Button size="small" type="primary" onClick={() => setActiveTicket(rec)}>
                            {(rec.allowed_next_statuses || []).length > 0 ? 'Cập nhật' : 'Xem'}
                          </Button>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>

            {effectiveTickets.total > 20 ? (
              <div style={{ display: 'flex', justifyContent: 'flex-end', marginTop: 14 }}>
                <Pagination
                  current={ticketPage}
                  pageSize={20}
                  total={effectiveTickets.total}
                  showSizeChanger={false}
                  onChange={(nextPage) => setTicketPage(nextPage)}
                />
              </div>
            ) : null}
          </>
        )}
      </Card>
    );
  };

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
            Bảo hành điện tử
          </Typography.Title>
          <Typography.Text type="secondary" style={{ display: 'block', marginTop: 2 }}>
            Tra cứu hạn bảo hành bằng IMEI hoặc tem QR, lập phiếu tiếp nhận và theo dõi tiến độ sửa chữa.
          </Typography.Text>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap', maxWidth: '100%', minWidth: 0 }}>
          {showDevSwitcher ? (
            <div className="intake-segmented-wrap" style={{ minWidth: 0 }}>
              <Segmented
                size="small"
                value={devDataMode}
                options={DEV_BREAKUI_OPTIONS}
                onChange={handleDevModeChange}
              />
            </div>
          ) : null}
          {activeTab !== 'lookup' ? (
            <Button
              type="primary"
              icon={<CheckCircle2 size={16} />}
              onClick={() => handleTabChange('lookup')}
            >
              Tra cứu & Tiếp nhận mới
            </Button>
          ) : null}
        </div>
      </div>

      <Tabs
        activeKey={activeTab}
        onChange={handleTabChange}
        items={[
          {
            key: 'tickets',
            label: `Theo dõi phiếu (${effectiveTickets.allTotal})`,
            children: renderTicketsTab(),
          },
          {
            key: 'lookup',
            label: 'Tra cứu & Tiếp nhận',
            children: renderLookupTab(),
          },
        ]}
      />

      <WarrantyTicketModal
        open={Boolean(activeTicket)}
        ticket={activeTicket}
        technicians={effectiveTechnicians}
        readOnlyDemo={devDataMode !== 'live'}
        onClose={() => setActiveTicket(null)}
        onUpdated={handleTicketModalUpdated}
      />
    </div>
  );
}
