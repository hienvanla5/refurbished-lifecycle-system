import {
  App as AntApp,
  Button,
  Descriptions,
  Empty,
  Image,
  Segmented,
  Skeleton,
  Tag,
  Timeline,
  Tooltip,
  Typography,
} from 'antd';
import {
  ArrowLeft,
  Camera,
  Check,
  Copy,
  ExternalLink,
  QrCode,
  ReceiptText,
  RefreshCw,
  ShieldCheck,
  Unlock,
  Wrench,
} from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { useParams, useSearchParams } from 'react-router-dom';

import { resolveMediaUrl } from '../api/client';
import { devicesApi } from '../api/devicesApi';
import { Gate3ApprovePartsPanel } from '../components/approvals/Gate3ApprovePartsPanel';
import { LinkButton } from '../components/common/LinkButton';
import { StatusBadge } from '../components/common/StatusBadge';
import { FourAngleImageUploader } from '../components/devices/FourAngleImageUploader';
import { QrLabelModal } from '../components/devices/QrLabelModal';
import { ReleaseInspectionModal } from '../components/devices/ReleaseInspectionModal';
import { SellerDecisionPanel } from '../components/devices/SellerDecisionPanel';
import {
  DEVICE_TYPE_META,
  IMAGE_TYPE_META,
  OVERALL_GRADE_META,
  PAYMENT_METHOD_META,
  WARRANTY_TICKET_STATUS_META,
  formatDateTimeVi,
  formatDeviceModelName,
  formatSpecsEntries,
  formatVnd,
  humanizeApiMessage,
  humanizeTimelineEvent,
} from '../constants/deviceMeta';
import { useDevFixtureModule } from '../hooks/useDevFixtureModule';

const loadDeviceDetailDevFixtures = () =>
  import.meta.env.DEV
    ? Promise.all([
        import('../components/approvals/approvalsDevFixtures'),
        import('../components/devices/devicesDevFixtures'),
      ]).then(([approvalsMod, devicesMod]) => ({ ...approvalsMod, ...devicesMod }))
    : Promise.resolve(null);
import { useAuth } from '../context/authContextStore';
import { useBreadcrumbLabel } from '../context/breadcrumbContextStore';

const QR_ELIGIBLE_STATUSES = new Set(['LOCKED', 'READY_FOR_SALE', 'SOLD', 'IN_WARRANTY']);

const DEV_BREAKUI_OPTIONS = [
  { label: 'Dữ liệu thật', value: 'live' },
  { label: 'Kẹt kiểm định', value: 'stuck' },
  { label: 'Chờ thỏa thuận giá', value: 'gate2' },
  { label: 'Chờ duyệt xuất kho', value: 'gate3' },
  { label: 'Đã thay chờ khóa', value: 'refready' },
  { label: 'Đã khóa chờ dán tem', value: 'locked' },
  { label: 'Loại đầu vào', value: 'rejected' },
  { label: 'Hồ sơ đầy đủ & biên dài', value: 'worst' },
];

function GalleryThumbnail({ image }) {
  const [broken, setBroken] = useState(false);
  const src = resolveMediaUrl(image.image_url);
  const label = IMAGE_TYPE_META[image.image_type] || 'Ảnh thiết bị';

  return (
    <div
      style={{
        border: '1px solid var(--border-hairline)',
        borderRadius: 10,
        padding: 10,
        backgroundColor: '#FFFFFF',
        display: 'flex',
        flexDirection: 'column',
        gap: 8,
        minWidth: 0,
      }}
    >
      <div
        style={{
          display: 'flex',
          flexWrap: 'wrap',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 6,
        }}
      >
        <span style={{ fontWeight: 600, fontSize: 13.5, color: 'var(--text-primary)' }}>
          {label}
        </span>
        <span className="tabular-nums" style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
          {formatDateTimeVi(image.created_at)}
        </span>
      </div>

      <div className={`angle-preview-frame${src && !broken ? ' has-image' : ''}`}>
        {src && !broken ? (
          <Image
            src={src}
            alt={`Ảnh ${label.toLowerCase()} của thiết bị`}
            style={{
              width: '100%',
              height: '100%',
              objectFit: 'cover',
              display: 'block',
            }}
            styles={{
              root: { width: '100%', height: '100%' },
            }}
            preview={{
              cover: 'Xem lớn',
            }}
            onError={() => setBroken(true)}
          />
        ) : (
          <div
            style={{
              padding: 12,
              textAlign: 'center',
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'center',
              gap: 6,
              color: 'var(--text-secondary)',
            }}
          >
            <Camera size={20} color="#B45309" aria-hidden="true" />
            <span style={{ fontSize: 12.5 }}>Chưa tải được ảnh xem trước.</span>
          </div>
        )}
      </div>
    </div>
  );
}

export function DeviceDetailPage() {
  const { message } = AntApp.useApp();
  const { user } = useAuth();
  const { deviceId } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const rawDataParam = import.meta.env.DEV ? searchParams.get('data') || 'live' : 'live';
  const devDataMode = [
    'live',
    'stuck',
    'gate2',
    'gate3',
    'refready',
    'locked',
    'rejected',
    'worst',
  ].includes(rawDataParam)
    ? rawDataParam
    : 'live';
  const showDevSwitcher = import.meta.env.DEV && searchParams.get('dev') === '1';
  const deviceDetailDevFixtures = useDevFixtureModule(
    devDataMode !== 'live',
    loadDeviceDetailDevFixtures,
  );

  const [devDecisionOverride, setDevDecisionOverride] = useState(null);
  const [devApproveOverride, setDevApproveOverride] = useState(null);
  const [devLockOverride, setDevLockOverride] = useState(null);
  const [devReadyOverride, setDevReadyOverride] = useState(null);
  const [devReleaseOverride, setDevReleaseOverride] = useState(null);
  const [loadedInspection, setLoadedInspection] = useState(null);
  const [inspectionRefreshNonce, setInspectionRefreshNonce] = useState(0);
  const [qrModalOpen, setQrModalOpen] = useState(false);
  const [releaseModalOpen, setReleaseModalOpen] = useState(false);
  const [copiedImei, setCopiedImei] = useState(false);
  const [activeAnchor, setActiveAnchor] = useState('section-valuation');
  const [timelineExpanded, setTimelineExpanded] = useState(false);

  const [detailState, setDetailState] = useState({
    loading: true,
    data: null,
    error: null,
    notFound: false,
  });

  const fetchDetail = useCallback(async () => {
    if (!deviceId) {
      return;
    }
    setDetailState((prev) => ({ ...prev, loading: true, error: null, notFound: false }));
    try {
      const res = await devicesApi.getDeviceDetail(deviceId, {
        skipGlobalErrorHandler: true,
      });
      setDetailState({
        loading: false,
        data: res.data || null,
        error: null,
        notFound: !res.data,
      });
    } catch (err) {
      setDetailState({
        loading: false,
        data: null,
        error: humanizeApiMessage(err.message) || 'Chưa tải được chi tiết hồ sơ thiết bị.',
        notFound: err.status === 404,
      });
    }
  }, [deviceId]);

  useEffect(() => {
    const clearTimer = window.setTimeout(() => {
      setDevDecisionOverride(null);
      setDevApproveOverride(null);
      setDevLockOverride(null);
      setDevReadyOverride(null);
      setDevReleaseOverride(null);
      setLoadedInspection(null);
      setTimelineExpanded(false);
    }, 0);
    if (devDataMode !== 'live') {
      return () => window.clearTimeout(clearTimer);
    }
    const timer = window.setTimeout(() => {
      fetchDetail();
    }, 0);
    return () => {
      window.clearTimeout(clearTimer);
      window.clearTimeout(timer);
    };
  }, [devDataMode, fetchDetail]);

  const devFixtureBundle = useMemo(() => {
    if (!import.meta.env.DEV || devDataMode === 'live') {
      return {
        device: detailState.data,
        inspection: null,
      };
    }
    if (!deviceDetailDevFixtures) {
      return { device: null, inspection: null };
    }
    const {
      APPROVALS_DEV_RECORDS_BY_DEVICE_ID,
      WORST_CASE_DEVICE_DETAIL,
      WORST_CASE_DEVICE_INSPECTION,
      WORST_CASE_GATE2_DETAIL,
      WORST_CASE_GATE2_INSPECTION,
      WORST_CASE_LOCKED_DETAIL,
      WORST_CASE_REJECTED_DETAIL,
      WORST_CASE_REJECTED_INSPECTION,
      WORST_CASE_STUCK_INSPECTING_DETAIL,
    } = deviceDetailDevFixtures;
    if (devDataMode === 'stuck') {
      if (devReleaseOverride) {
        return {
          device: {
            ...WORST_CASE_STUCK_INSPECTING_DETAIL,
            status: devReleaseOverride.status || 'PENDING_INSPECTION',
            ready_for_inspection_queue: true,
            timeline: [
              ...(WORST_CASE_STUCK_INSPECTING_DETAIL.timeline || []),
              {
                event_id: 'ev-dev-release-inspection',
                event_type: 'RELEASE_INSPECTION',
                source_table: 'audit_logs',
                source_id: 'log-dev-release-inspection',
                title: 'Quản trị viên nhả khóa kiểm định',
                description: devReleaseOverride.reason || 'Nhả khóa kiểm định về hàng đợi.',
                actor_name: user?.full_name || 'Quản trị viên',
                actor_role: user?.role || 'ADMIN',
                occurred_at: devReleaseOverride.released_at || new Date().toISOString(),
                metadata: {
                  previous_holder_name: devReleaseOverride.previous_holder_name || null,
                  reason: devReleaseOverride.reason || null,
                },
              },
            ],
          },
          inspection: null,
        };
      }
      return {
        device: WORST_CASE_STUCK_INSPECTING_DETAIL,
        inspection: null,
      };
    }
    if (devDataMode === 'refready') {
      const refReadyBase = APPROVALS_DEV_RECORDS_BY_DEVICE_ID['dev-app-ref-ready-06'];
      if (devLockOverride) {
        return {
          device: {
            ...WORST_CASE_DEVICE_DETAIL,
            ...refReadyBase.device,
            status: 'LOCKED',
            qr_code: devLockOverride.qr_code,
            latest_inspection: {
              ...refReadyBase.device.latest_inspection,
              final_retail_price: devLockOverride.final_retail_price,
              is_locked: true,
              locked_at: devLockOverride.locked_at,
            },
            timeline: WORST_CASE_DEVICE_DETAIL.timeline.slice(0, 5),
          },
          inspection: {
            ...refReadyBase.inspection,
            device_status: 'LOCKED',
            final_retail_price: devLockOverride.final_retail_price,
            is_locked: true,
            locked_at: devLockOverride.locked_at,
            approved_by_name: devLockOverride.approved_by_name,
            ready_for_lock: false,
          },
        };
      }
      return {
        device: {
          ...WORST_CASE_DEVICE_DETAIL,
          ...refReadyBase.device,
          timeline: WORST_CASE_DEVICE_DETAIL.timeline.slice(0, 4),
        },
        inspection: refReadyBase.inspection,
      };
    }
    if (devDataMode === 'gate3') {
      const gate3Base = APPROVALS_DEV_RECORDS_BY_DEVICE_ID['dev-app-wait-01'];
      if (devApproveOverride) {
        return {
          device: {
            ...gate3Base.device,
            status: 'REFURBISHING',
            replacements: devApproveOverride.items || [],
            timeline: WORST_CASE_DEVICE_DETAIL.timeline.slice(0, 4),
          },
          inspection: {
            ...gate3Base.inspection,
            device_status: 'REFURBISHING',
            total_replacements: devApproveOverride.total_items_issued || 1,
            completed_replacements: 0,
            pending_replacements: devApproveOverride.total_items_issued || 1,
          },
        };
      }
      return {
        device: {
          ...WORST_CASE_DEVICE_DETAIL,
          ...gate3Base.device,
          timeline: WORST_CASE_DEVICE_DETAIL.timeline.slice(0, 4),
        },
        inspection: gate3Base.inspection,
      };
    }
    if (devDataMode === 'gate2') {
      if (devDecisionOverride) {
        const agreed = devDecisionOverride.seller_agreed;
        return {
          device: {
            ...WORST_CASE_GATE2_DETAIL,
            status: devDecisionOverride.device_status,
            latest_inspection: {
              ...WORST_CASE_GATE2_DETAIL.latest_inspection,
              seller_agreed: agreed,
            },
            timeline: [
              ...(WORST_CASE_GATE2_DETAIL.timeline || []),
              {
                event_id: 'ev-dev-seller-decision',
                event_type: 'SELLER_DECISION',
                source_table: 'audit_logs',
                source_id: 'log-dev-gate2',
                title: 'Cập nhật thỏa thuận với người bán',
                description: devDecisionOverride.next_step_hint || '',
                actor_name: user?.full_name || 'Nhân viên kinh doanh',
                actor_role: user?.role || 'SALESPERSON',
                occurred_at: new Date().toISOString(),
                metadata: {
                  seller_agreed: agreed,
                  suggested_price: WORST_CASE_GATE2_DETAIL.latest_inspection.suggested_price,
                  requires_refurbish: WORST_CASE_GATE2_INSPECTION.requires_refurbish,
                  note: devDecisionOverride.note,
                },
              },
            ],
          },
          inspection: {
            ...WORST_CASE_GATE2_INSPECTION,
            device_status: devDecisionOverride.device_status,
            seller_agreed: agreed,
          },
        };
      }
      return {
        device: WORST_CASE_GATE2_DETAIL,
        inspection: WORST_CASE_GATE2_INSPECTION,
      };
    }
    if (devDataMode === 'locked') {
      return {
        device: devReadyOverride
          ? {
              ...WORST_CASE_LOCKED_DETAIL,
              status: devReadyOverride.status || 'READY_FOR_SALE',
              timeline: [
                ...WORST_CASE_LOCKED_DETAIL.timeline,
                {
                  event_id: 'ev-dev-mark-ready',
                  event_type: 'DEVICE_MARK_READY',
                  source_table: 'audit_logs',
                  source_id: 'log-dev-mark-ready',
                  title: 'Xác nhận dán tem QR sẵn sàng bán',
                  description: devReadyOverride.note || 'Đã dán tem QR và đưa lên kệ bán lẻ.',
                  actor_name: user?.full_name || 'Nhân viên kinh doanh',
                  actor_role: user?.role || 'SALESPERSON',
                  occurred_at: devReadyOverride.marked_at || new Date().toISOString(),
                  metadata: {},
                },
              ],
            }
          : WORST_CASE_LOCKED_DETAIL,
        inspection: {
          ...WORST_CASE_DEVICE_INSPECTION,
          device_id: WORST_CASE_LOCKED_DETAIL.device_id,
          receipt_code: WORST_CASE_LOCKED_DETAIL.receipt_code,
          device_status: devReadyOverride?.status || 'LOCKED',
        },
      };
    }
    if (devDataMode === 'rejected') {
      return {
        device: WORST_CASE_REJECTED_DETAIL,
        inspection: WORST_CASE_REJECTED_INSPECTION,
      };
    }
    if (devDataMode === 'worst') {
      return {
        device: WORST_CASE_DEVICE_DETAIL,
        inspection: WORST_CASE_DEVICE_INSPECTION,
      };
    }
    return {
      device: detailState.data,
      inspection: null,
    };
  }, [
    detailState.data,
    devApproveOverride,
    devDataMode,
    devDecisionOverride,
    devLockOverride,
    devReadyOverride,
    devReleaseOverride,
    deviceDetailDevFixtures,
    user?.full_name,
    user?.role,
  ]);

  const device = devFixtureBundle.device;
  useBreadcrumbLabel(device?.receipt_code || null);

  const mockInspectionDetail = devFixtureBundle.inspection;
  const activeInspection =
    devDataMode !== 'live'
      ? mockInspectionDetail
      : loadedInspection?.record_id === device?.latest_inspection?.record_id
        ? loadedInspection
        : null;
  const showGate3Panel =
    user?.role === 'ADMIN' &&
    Boolean(device?.latest_inspection) &&
    Boolean(activeInspection) &&
    ['WAITING_APPROVAL', 'REFURBISHING'].includes(device?.status);
  const rawTimeline = device?.timeline;
  const rawSpecsJson = device?.specs_json;

  const timelineItems = useMemo(() => {
    if (!Array.isArray(rawTimeline)) {
      return [];
    }
    return rawTimeline
      .map(humanizeTimelineEvent)
      .filter(Boolean)
      .map((item) => ({
        key: item.id,
        color: item.color,
        content: (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 2, paddingBottom: 6 }}>
            <div
              style={{
                display: 'flex',
                flexWrap: 'wrap',
                alignItems: 'baseline',
                justifyContent: 'space-between',
                gap: 6,
              }}
            >
              <span style={{ fontWeight: 600, fontSize: 13.5, color: 'var(--text-primary)' }}>
                {item.title}
              </span>
              <span className="tabular-nums" style={{ fontSize: 12, color: 'var(--text-muted)' }}>
                {formatDateTimeVi(item.occurredAt)}
              </span>
            </div>
            <div style={{ fontSize: 13, color: 'var(--text-secondary)', lineHeight: 1.45, overflowWrap: 'anywhere' }}>
              {item.description}
            </div>
          </div>
        ),
      }));
  }, [rawTimeline]);

  const specsEntries = useMemo(
    () => formatSpecsEntries(rawSpecsJson, { excludeKeys: ['storage', 'device_type'] }),
    [rawSpecsJson],
  );

  const navSections = useMemo(() => {
    if (!device) {
      return [];
    }
    const list = [];
    if (device.latest_inspection) {
      list.push({ id: 'section-valuation', label: 'Định giá & Kiểm định' });
    }
    if (showGate3Panel) {
      list.push({ id: 'section-gate3', label: 'Duyệt xuất kho' });
    }
    list.push({ id: 'section-photos', label: `Ảnh thiết bị (${device.images?.length || 0})` });
    list.push({ id: 'section-specs', label: 'Thông số tiếp nhận' });
    if (device.sales_invoice || (device.warranty_tickets && device.warranty_tickets.length > 0)) {
      list.push({ id: 'section-sales', label: 'Bán lẻ & Bảo hành' });
    }
    return list;
  }, [device, showGate3Panel]);

  const scrollToSection = (sectionId) => {
    setActiveAnchor(sectionId);
    const el = document.getElementById(sectionId);
    if (el) {
      el.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  };

  const handleCopyImei = async () => {
    if (!device?.imei_1) {
      return;
    }
    try {
      if (navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
        await navigator.clipboard.writeText(device.imei_1);
        setCopiedImei(true);
        message.success(`Đã sao chép IMEI ${device.imei_1}`);
        window.setTimeout(() => setCopiedImei(false), 1800);
        return;
      }
      message.info('Trình duyệt không hỗ trợ sao chép tự động.');
    } catch {
      message.info('Chưa thể sao chép vào khay nhớ tạm.');
    }
  };

  const listBackPath = showDevSwitcher
    ? `/admin/devices?dev=1${devDataMode !== 'live' ? `&data=${encodeURIComponent(devDataMode)}` : ''}`
    : '/admin/devices';

  if (devDataMode === 'live' && detailState.loading && !device) {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
        <LinkButton to={listBackPath} icon={<ArrowLeft size={15} />} className="app-touch-target">
          Quay lại danh sách thiết bị
        </LinkButton>
        <div
          style={{
            backgroundColor: '#FFFFFF',
            border: '1px solid var(--border-hairline)',
            borderRadius: 12,
            padding: 20,
          }}
        >
          <Skeleton active paragraph={{ rows: 8 }} />
        </div>
      </div>
    );
  }

  if (devDataMode === 'live' && (detailState.notFound || (!device && detailState.error))) {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
        <LinkButton to={listBackPath} icon={<ArrowLeft size={15} />} className="app-touch-target">
          Quay lại danh sách thiết bị
        </LinkButton>
        <div
          style={{
            backgroundColor: '#FFFFFF',
            border: '1px solid var(--border-hairline)',
            borderRadius: 12,
            padding: 28,
          }}
        >
          <Empty
            image={Empty.PRESENTED_IMAGE_SIMPLE}
            description={
              detailState.notFound
                ? 'Không tìm thấy hồ sơ thiết bị này trong hệ thống.'
                : detailState.error
            }
          >
            <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'center', gap: 10 }}>
              <LinkButton to={listBackPath} type="primary" className="app-touch-target">
                Về danh sách thiết bị
              </LinkButton>
              {!detailState.notFound ? (
                <Button onClick={fetchDetail} className="app-touch-target">
                  Thử lại
                </Button>
              ) : null}
            </div>
          </Empty>
        </div>
      </div>
    );
  }

  if (!device) {
    return null;
  }

  const deviceTypeMeta = DEVICE_TYPE_META[device.device_model?.device_type] || {
    label: 'Thiết bị',
    tagColor: 'default',
  };
  const showInteractiveUploader =
    devDataMode === 'live' && device.status === 'PENDING_INSPECTION' && !device.has_required_images;
  const inspectionGradeMeta = device.latest_inspection?.overall_grade
    ? OVERALL_GRADE_META[device.latest_inspection.overall_grade] || {
        label: device.latest_inspection.overall_grade,
      }
    : null;

  const canOpenQr =
    Boolean(device.latest_inspection?.is_locked) && QR_ELIGIBLE_STATUSES.has(device.status);
  const canReleaseInspection =
    user?.role === 'ADMIN' && device.status === 'INSPECTING' && !device.latest_inspection;
  const inspectionHolderInfo = (() => {
    if (!canReleaseInspection || !Array.isArray(device.timeline)) {
      return null;
    }
    const startEvents = device.timeline.filter(
      (ev) => ev?.event_type === 'START_INSPECTION' || ev?.event_type === 'INSPECTION_START',
    );
    const latestStart = startEvents[startEvents.length - 1];
    if (!latestStart) {
      return null;
    }
    return {
      name: latestStart.actor_name || null,
      startedAt: latestStart.occurred_at || null,
    };
  })();
  const needsStickerConfirmation = device.status === 'LOCKED';
  const publicTracePath = device.qr_code ? `/trace/${encodeURIComponent(device.qr_code)}` : '';
  const replacementCount = Array.isArray(device.replacements) ? device.replacements.length : 0;
  const showReferencePriceInSpecs = !device.latest_inspection;
  const currentActiveAnchor = navSections.some((s) => s.id === activeAnchor)
    ? activeAnchor
    : navSections[0]?.id;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16, minWidth: 0, maxWidth: '100%' }}>
      {/* Header tổng quan + Thanh hành động chính + Dải định danh IMEI 1-click Copy */}
      <section
        aria-label="Tổng quan hồ sơ thiết bị"
        style={{
          backgroundColor: '#FFFFFF',
          border: '1px solid var(--border-hairline)',
          borderRadius: 12,
          boxShadow: '0 1px 2px rgba(15, 23, 42, 0.04)',
          padding: '18px 20px',
          display: 'flex',
          flexDirection: 'column',
          gap: 14,
        }}
      >
        <div
          style={{
            display: 'flex',
            flexWrap: 'wrap',
            alignItems: 'flex-start',
            justifyContent: 'space-between',
            gap: 12,
          }}
        >
          <div style={{ minWidth: 0, flex: '1 1 240px', maxWidth: '100%' }}>
            <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 8 }}>
              <Typography.Title
                level={2}
                style={{ margin: 0, fontSize: 21, lineHeight: 1.3, overflowWrap: 'anywhere' }}
              >
                {formatDeviceModelName(
                  device.device_model?.brand,
                  device.device_model?.model_name,
                )}{' '}
                ({device.device_model?.storage_capacity})
              </Typography.Title>
              <StatusBadge status={device.status} />
              {inspectionGradeMeta ? (
                <StatusBadge
                  grade={device.latest_inspection.overall_grade}
                  label={
                    replacementCount > 0
                      ? `${inspectionGradeMeta.label} · ${device.latest_inspection.overall_score}/100 · Đã thay ${replacementCount} LK`
                      : `${inspectionGradeMeta.label} · ${device.latest_inspection.overall_score}/100`
                  }
                />
              ) : null}
              {!device.has_required_images ? (
                <StatusBadge
                  variant="waiting"
                  size="sm"
                  dot={false}
                  label={`Thiếu ảnh (${device.uploaded_required_image_types?.length || 0}/4)`}
                />
              ) : null}
            </div>

            {/* Dải định danh quan trọng ngay dưới tiêu đề */}
            <div
              data-testid="detail-identity-strip"
              style={{
                display: 'flex',
                flexWrap: 'wrap',
                alignItems: 'center',
                gap: '6px 14px',
                marginTop: 8,
                fontSize: 13,
                color: 'var(--text-secondary)',
              }}
            >
              <span className="mono-nowrap" style={{ fontWeight: 700, color: '#0F766E' }}>
                {device.receipt_code}
              </span>

              <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                <span>IMEI:</span>
                <strong className="mono-nowrap" style={{ color: 'var(--text-primary)' }}>
                  {device.imei_1}
                </strong>
                <Tooltip title={copiedImei ? 'Đã sao chép' : 'Sao chép IMEI 1'}>
                  <Button
                    type="text"
                    size="small"
                    aria-label="Sao chép IMEI 1"
                    data-testid="detail-copy-imei-btn"
                    onClick={handleCopyImei}
                    style={{ width: 26, height: 26, padding: 0, display: 'inline-flex', alignItems: 'center', justifyContent: 'center' }}
                    icon={
                      copiedImei ? (
                        <Check size={13} color="#16A34A" />
                      ) : (
                        <Copy size={13} color="#64748B" />
                      )
                    }
                  />
                </Tooltip>
              </span>

              {device.imei_2 ? (
                <span>
                  IMEI 2: <span className="mono-nowrap">{device.imei_2}</span>
                </span>
              ) : null}

              {device.serial_number ? (
                <span style={{ minWidth: 0, overflowWrap: 'anywhere' }}>
                  Serial:{' '}
                  <span
                    style={{
                      fontFamily: 'var(--font-mono)',
                      fontVariantNumeric: 'tabular-nums',
                      overflowWrap: 'anywhere',
                    }}
                  >
                    {device.serial_number}
                  </span>
                </span>
              ) : null}

              <span>
                Tiếp nhận: <span className="tabular-nums">{formatDateTimeVi(device.created_at)}</span>
              </span>

              {device.latest_inspection?.final_retail_price !== null &&
              device.latest_inspection?.final_retail_price !== undefined ? (
                <span>
                  Giá bán lẻ:{' '}
                  <strong className="tabular-nums" style={{ color: '#0F766E', fontSize: 14 }}>
                    {formatVnd(device.latest_inspection.final_retail_price)}
                  </strong>
                </span>
              ) : null}
            </div>
          </div>

          {/* Thanh hành động chính theo ngữ cảnh */}
          <div
            style={{
              display: 'flex',
              flexWrap: 'wrap',
              alignItems: 'center',
              gap: 8,
              minWidth: 0,
              maxWidth: '100%',
            }}
          >
            {canOpenQr ? (
              <>
                <Button
                  type={needsStickerConfirmation ? 'primary' : 'default'}
                  icon={<QrCode size={15} />}
                  onClick={() => setQrModalOpen(true)}
                  data-testid="detail-open-qr-btn"
                  className="app-touch-target"
                >
                  {needsStickerConfirmation ? 'In tem QR & Dán tem' : 'Tem QR'}
                </Button>
                {publicTracePath ? (
                  <Button
                    icon={<ExternalLink size={15} />}
                    href={publicTracePath}
                    target="_blank"
                    rel="noopener noreferrer"
                    data-testid="detail-public-trace-btn"
                    className="app-touch-target"
                  >
                    Trang công khai
                  </Button>
                ) : null}
              </>
            ) : null}

            {canReleaseInspection ? (
              <Button
                icon={<Unlock size={15} />}
                onClick={() => setReleaseModalOpen(true)}
                data-testid="detail-release-inspection-btn"
                className="app-touch-target"
                style={{ borderColor: '#D97706', color: '#92400E', fontWeight: 600 }}
              >
                Nhả khóa kiểm định
              </Button>
            ) : null}

            {user?.role === 'ADMIN' && ['WAITING_APPROVAL', 'REFURBISHING'].includes(device.status) ? (
              <LinkButton
                to={
                  devDataMode === 'live'
                    ? `/admin/approvals?deviceId=${encodeURIComponent(device.device_id)}`
                    : '/admin/approvals?dev=1&data=worst'
                }
                type="primary"
                className="app-touch-target"
              >
                Mở màn duyệt kho
              </LinkButton>
            ) : null}

            {['ADMIN', 'SALESPERSON'].includes(user?.role) && device.status === 'READY_FOR_SALE' ? (
              <LinkButton
                to={`/admin/sales?deviceId=${encodeURIComponent(device.device_id)}`}
                type="primary"
                icon={<ReceiptText size={15} />}
                className="app-touch-target"
              >
                Lập hóa đơn bán lẻ
              </LinkButton>
            ) : null}

            {['ADMIN', 'SALESPERSON'].includes(user?.role) &&
            ['SOLD', 'IN_WARRANTY'].includes(device.status) ? (
              <LinkButton
                to={`/admin/warranties?query=${encodeURIComponent(device.imei_1)}`}
                type="primary"
                icon={<Wrench size={15} />}
                className="app-touch-target"
              >
                Tra cứu bảo hành
              </LinkButton>
            ) : null}

            {devDataMode === 'live' ? (
              <Tooltip title="Làm mới hồ sơ">
                <Button
                  type="text"
                  aria-label="Làm mới hồ sơ thiết bị"
                  icon={<RefreshCw size={15} />}
                  loading={detailState.loading}
                  onClick={fetchDetail}
                  className="app-touch-target"
                />
              </Tooltip>
            ) : null}
          </div>
        </div>
      </section>

      {/* Thanh mục lục dính nội trang */}
      {navSections.length > 1 ? (
        <nav className="detail-section-nav" aria-label="Điều hướng nhanh trong hồ sơ thiết bị">
          {navSections.map((sec) => (
            <button
              key={sec.id}
              type="button"
              className="detail-section-nav-btn"
              aria-current={currentActiveAnchor === sec.id ? 'true' : undefined}
              onClick={() => scrollToSection(sec.id)}
            >
              {sec.label}
            </button>
          ))}
        </nav>
      ) : null}

      <div className="device-detail-grid">
        {/* Cột trái: Định giá -> Duyệt kho -> Ảnh hiện trạng (sát định giá!) -> Thông số -> Bán lẻ */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 16, minWidth: 0 }}>
          {device.latest_inspection ? (
            <div id="section-valuation" className="detail-anchor-section">
              <SellerDecisionPanel
                device={device}
                devMode={devDataMode}
                mockInspectionDetail={mockInspectionDetail}
                userRole={user?.role}
                refreshNonce={inspectionRefreshNonce}
                onInspectionLoaded={setLoadedInspection}
                onDecisionCompleted={async (decisionPayload) => {
                  if (devDataMode !== 'live') {
                    if (decisionPayload) {
                      setDevDecisionOverride(decisionPayload);
                    }
                    return;
                  }
                  setInspectionRefreshNonce((n) => n + 1);
                  await fetchDetail();
                }}
              />
            </div>
          ) : null}

          {showGate3Panel ? (
            <div id="section-gate3" className="detail-anchor-section">
              <Gate3ApprovePartsPanel
                device={device}
                inspection={activeInspection}
                userRole={user?.role}
                devMode={devDataMode}
                mockCompatibleParts={
                  import.meta.env.DEV && devDataMode !== 'live'
                    ? deviceDetailDevFixtures?.WORST_CASE_COMPATIBLE_PARTS || []
                    : []
                }
                detailLink={
                  devDataMode === 'live'
                    ? `/admin/approvals?deviceId=${encodeURIComponent(device.device_id)}`
                    : `/admin/approvals?dev=1&data=worst`
                }
                onApproveSuccess={async (approvePayload) => {
                  if (devDataMode !== 'live') {
                    if (approvePayload) {
                      setDevApproveOverride(approvePayload);
                    }
                    return;
                  }
                  setInspectionRefreshNonce((n) => n + 1);
                  await fetchDetail();
                }}
                onLockSuccess={async (lockPayload) => {
                  if (devDataMode !== 'live') {
                    if (lockPayload) {
                      setDevLockOverride(lockPayload);
                    }
                    return;
                  }
                  setInspectionRefreshNonce((n) => n + 1);
                  await fetchDetail();
                }}
                onReloadRequest={async () => {
                  setInspectionRefreshNonce((n) => n + 1);
                  await fetchDetail();
                }}
              />
            </div>
          ) : null}

          {/* Ảnh hiện trạng kéo sát khu Định giá để đối chiếu trực quan */}
          <section
            id="section-photos"
            aria-label="Thư viện ảnh thiết bị"
            className="detail-anchor-section"
            style={{
              backgroundColor: '#FFFFFF',
              border: '1px solid var(--border-hairline)',
              borderRadius: 12,
              boxShadow: '0 1px 2px rgba(15, 23, 42, 0.04)',
              padding: 20,
              display: 'flex',
              flexDirection: 'column',
              gap: 14,
            }}
          >
            {showInteractiveUploader ? (
              <FourAngleImageUploader
                deviceId={device.device_id}
                deviceStatus={device.status}
                initialImages={device.images}
                initialUploadedAngles={device.uploaded_required_image_types}
                onStatusChange={() => {
                  fetchDetail();
                }}
              />
            ) : (
              <>
                <div
                  style={{
                    display: 'flex',
                    flexWrap: 'wrap',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    gap: 8,
                  }}
                >
                  <Typography.Title level={4} style={{ margin: 0, fontSize: 16 }}>
                    Bộ ảnh hiện trạng thiết bị ({device.images?.length || 0})
                  </Typography.Title>
                </div>

                {!device.images || device.images.length === 0 ? (
                  <Empty
                    image={Empty.PRESENTED_IMAGE_SIMPLE}
                    description="Chưa có hình ảnh nào được tải lên cho thiết bị này."
                  />
                ) : (
                  <Image.PreviewGroup>
                    <div className="four-angle-grid">
                      {device.images.map((img) => (
                        <GalleryThumbnail key={img.image_id} image={img} />
                      ))}
                    </div>
                  </Image.PreviewGroup>
                )}
              </>
            )}
          </section>

          {/* Thông số & tiếp nhận: không lặp lại IMEI/Serial đã nổi ở Header */}
          <section
            id="section-specs"
            aria-label="Thông số và thông tin tiếp nhận"
            className="detail-anchor-section"
            style={{
              backgroundColor: '#FFFFFF',
              border: '1px solid var(--border-hairline)',
              borderRadius: 12,
              boxShadow: '0 1px 2px rgba(15, 23, 42, 0.04)',
              padding: 20,
              display: 'flex',
              flexDirection: 'column',
              gap: 14,
            }}
          >
            <Typography.Title level={4} style={{ margin: 0, fontSize: 16 }}>
              Thông tin tiếp nhận &amp; cấu hình
            </Typography.Title>

            <Descriptions
              bordered
              size="small"
              column={{ xs: 1, sm: 2 }}
              styles={{ label: { color: 'var(--text-secondary)', width: 155 } }}
            >
              <Descriptions.Item label="Loại thiết bị">
                {deviceTypeMeta.label}
              </Descriptions.Item>
              <Descriptions.Item label="Màu sắc">
                <span style={{ overflowWrap: 'anywhere' }}>{device.color || 'Chưa ghi nhận'}</span>
              </Descriptions.Item>
              {showReferencePriceInSpecs ? (
                <Descriptions.Item label="Giá tham khảo">
                  <strong className="tabular-nums" style={{ color: '#0F766E' }}>
                    {formatVnd(device.device_model?.base_market_price)}
                  </strong>
                </Descriptions.Item>
              ) : null}
              <Descriptions.Item
                label="Nhân viên tiếp nhận"
                span={showReferencePriceInSpecs ? 1 : { xs: 1, sm: 2 }}
              >
                {device.received_by_name || 'Nhân viên quầy'}
              </Descriptions.Item>
              <Descriptions.Item label="Phụ kiện đi kèm" span={{ xs: 1, sm: 2 }}>
                <span style={{ overflowWrap: 'anywhere' }}>
                  {device.accessories_note || 'Không có phụ kiện kèm theo'}
                </span>
              </Descriptions.Item>
              <Descriptions.Item label="Tình trạng ban đầu" span={{ xs: 1, sm: 2 }}>
                <span style={{ overflowWrap: 'anywhere' }}>
                  {device.initial_condition_note || 'Chưa ghi chú thêm'}
                </span>
              </Descriptions.Item>
              {specsEntries.length > 0 ? (
                <Descriptions.Item label="Thông số bổ sung" span={{ xs: 1, sm: 2 }}>
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
                    {specsEntries.map((spec) => (
                      <Tag key={spec.key} style={{ margin: 0 }}>
                        {spec.label}: {spec.value}
                      </Tag>
                    ))}
                  </div>
                </Descriptions.Item>
              ) : null}
            </Descriptions>
          </section>

          {device.sales_invoice || (device.warranty_tickets && device.warranty_tickets.length > 0) ? (
            <section
              id="section-sales"
              aria-label="Thông tin bán lẻ và bảo hành"
              className="detail-anchor-section"
              style={{
                backgroundColor: '#FFFFFF',
                border: '1px solid var(--border-hairline)',
                borderRadius: 12,
                boxShadow: '0 1px 2px rgba(15, 23, 42, 0.04)',
                padding: 20,
                display: 'flex',
                flexDirection: 'column',
                gap: 14,
              }}
            >
              <Typography.Title level={4} style={{ margin: 0, fontSize: 16 }}>
                Bán lẻ và bảo hành điện tử
              </Typography.Title>

              {device.sales_invoice ? (
                <Descriptions bordered size="small" column={{ xs: 1, sm: 2 }}>
                  <Descriptions.Item label="Mã hóa đơn">
                    <span className="mono-nowrap">{device.sales_invoice.invoice_code}</span>
                  </Descriptions.Item>
                  <Descriptions.Item label="Giá bán lẻ">
                    <strong className="tabular-nums" style={{ color: '#0F766E' }}>
                      {formatVnd(device.sales_invoice.sale_price)}
                    </strong>
                  </Descriptions.Item>
                  <Descriptions.Item label="Người mua (ẩn thông tin)">
                    {device.sales_invoice.buyer?.full_name || 'Khách hàng'} ·{' '}
                    <span className="mono-nowrap">
                      {device.sales_invoice.buyer?.masked_phone_number || '—'}
                    </span>
                  </Descriptions.Item>
                  <Descriptions.Item label="Thanh toán">
                    {PAYMENT_METHOD_META[device.sales_invoice.payment_method] ||
                      device.sales_invoice.payment_method}
                  </Descriptions.Item>
                  <Descriptions.Item label="Thời hạn bảo hành" span={{ xs: 1, sm: 2 }}>
                    <span className="tabular-nums">
                      {device.sales_invoice.warranty_months} tháng ({device.sales_invoice.warranty_start_date} đến{' '}
                      {device.sales_invoice.warranty_end_date})
                    </span>
                  </Descriptions.Item>
                </Descriptions>
              ) : null}

              {Array.isArray(device.warranty_tickets) && device.warranty_tickets.length > 0 ? (
                <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                  {device.warranty_tickets.map((wt) => {
                    const wtMeta = WARRANTY_TICKET_STATUS_META[wt.ticket_status] || {
                      label: wt.ticket_status,
                      tagColor: 'default',
                    };
                    return (
                      <div
                        key={wt.ticket_id}
                        style={{
                          border: '1px solid var(--border-hairline)',
                          borderRadius: 10,
                          padding: 12,
                          display: 'flex',
                          flexDirection: 'column',
                          gap: 4,
                        }}
                      >
                        <div
                          style={{
                            display: 'flex',
                            flexWrap: 'wrap',
                            justifyContent: 'space-between',
                            gap: 8,
                          }}
                        >
                          <span className="mono-nowrap" style={{ fontWeight: 600 }}>
                            {wt.ticket_code}
                          </span>
                          <Tag color={wtMeta.tagColor} style={{ margin: 0 }}>
                            {wtMeta.label}
                          </Tag>
                        </div>
                        <div style={{ fontSize: 13, overflowWrap: 'anywhere' }}>
                          {wt.issue_description}
                        </div>
                        <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
                          Tiếp nhận: {wt.received_by_name || 'Nhân viên'} · Kỹ thuật viên:{' '}
                          {wt.technician_name || 'Chưa phân công'} ·{' '}
                          <span className="tabular-nums">{formatDateTimeVi(wt.created_at)}</span>
                        </div>
                      </div>
                    );
                  })}
                </div>
              ) : null}
            </section>
          ) : null}
        </div>

        {/* Cột phải dính (sticky) với timeline cuộn nội bộ để cân bằng 2 cột */}
        <aside className="detail-sticky-rail" aria-label="Thông tin người bán và dòng thời gian">
          <section
            aria-label="Thông tin người bán đã ẩn bớt"
            style={{
              backgroundColor: '#FFFFFF',
              border: '1px solid var(--border-hairline)',
              borderRadius: 12,
              boxShadow: '0 1px 2px rgba(15, 23, 42, 0.04)',
              padding: 18,
              display: 'flex',
              flexDirection: 'column',
              gap: 10,
            }}
          >
            <div>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <ShieldCheck size={17} color="#0F766E" aria-hidden="true" />
                <Typography.Title level={4} style={{ margin: 0, fontSize: 15.5 }}>
                  Thông tin người bán
                </Typography.Title>
              </div>
              <div style={{ fontSize: 12, color: 'var(--text-muted)', marginTop: 3 }}>
                SĐT và CCCD được tự động ẩn bớt bảo vệ dữ liệu cá nhân.
              </div>
            </div>

            <Descriptions bordered size="small" column={1}>
              <Descriptions.Item label="Họ và tên">
                <span style={{ fontWeight: 600, overflowWrap: 'anywhere' }}>
                  {device.seller?.full_name || 'Chưa rõ'}
                </span>
              </Descriptions.Item>
              <Descriptions.Item label="Số điện thoại">
                <span className="mono-nowrap" style={{ fontWeight: 600 }}>
                  {device.seller?.masked_phone_number || 'Chưa cung cấp'}
                </span>
              </Descriptions.Item>
              <Descriptions.Item label="Số CCCD">
                <span className="mono-nowrap">
                  {device.seller?.masked_cccd_number || 'Chưa cung cấp'}
                </span>
              </Descriptions.Item>
            </Descriptions>
          </section>

          <section
            aria-label="Dòng thời gian vòng đời thiết bị"
            style={{
              backgroundColor: '#FFFFFF',
              border: '1px solid var(--border-hairline)',
              borderRadius: 12,
              boxShadow: '0 1px 2px rgba(15, 23, 42, 0.04)',
              padding: 18,
              display: 'flex',
              flexDirection: 'column',
              gap: 12,
            }}
          >
            <div
              style={{
                display: 'flex',
                flexWrap: 'wrap',
                alignItems: 'center',
                justifyContent: 'space-between',
                gap: 8,
              }}
            >
              <Typography.Title level={4} style={{ margin: 0, fontSize: 15.5 }}>
                Dòng thời gian xử lý ({timelineItems.length})
              </Typography.Title>
              {timelineItems.length > 5 ? (
                <Button
                  type="link"
                  size="small"
                  onClick={() => setTimelineExpanded((prev) => !prev)}
                  style={{ paddingInline: 2, fontSize: 12.5 }}
                >
                  {timelineExpanded ? 'Thu gọn' : 'Mở rộng hết'}
                </Button>
              ) : null}
            </div>

            {timelineItems.length === 0 ? (
              <Empty
                image={Empty.PRESENTED_IMAGE_SIMPLE}
                description="Chưa ghi nhận sự kiện xử lý nào."
              />
            ) : (
              <div className={`detail-timeline-scroll${timelineExpanded ? ' is-expanded' : ''}`}>
                <Timeline items={timelineItems} />
              </div>
            )}
          </section>
        </aside>
      </div>

      <QrLabelModal
        open={qrModalOpen}
        deviceId={device.device_id}
        fallbackDevice={device}
        devMode={devDataMode}
        onClose={() => setQrModalOpen(false)}
        onMarkedReady={async (readyPayload) => {
          if (devDataMode !== 'live') {
            setDevReadyOverride(readyPayload);
            return;
          }
          setInspectionRefreshNonce((n) => n + 1);
          await fetchDetail();
        }}
      />

      <ReleaseInspectionModal
        open={releaseModalOpen}
        device={device}
        holderInfo={inspectionHolderInfo}
        devMode={devDataMode}
        onClose={() => setReleaseModalOpen(false)}
        onReleased={async (releasePayload) => {
          if (devDataMode !== 'live') {
            setDevReleaseOverride(releasePayload);
            return;
          }
          setInspectionRefreshNonce((n) => n + 1);
          await fetchDetail();
        }}
      />

      {showDevSwitcher ? (
        <div
          style={{
            marginInline: 'auto',
            maxWidth: '100%',
            backgroundColor: '#FFFFFF',
            border: '1px solid var(--border-strong)',
            borderRadius: 12,
            padding: '6px 10px',
            display: 'flex',
            flexWrap: 'wrap',
            alignItems: 'center',
            justifyContent: 'center',
            gap: 8,
          }}
        >
          <span
            style={{
              fontSize: 11.5,
              fontWeight: 600,
              color: 'var(--text-secondary)',
              whiteSpace: 'nowrap',
            }}
          >
            Kiểm thử dữ liệu biên:
          </span>
          <div className="intake-segmented-wrap">
            <Segmented
              size="small"
              value={devDataMode}
              onChange={(next) => {
                setSearchParams(
                  next === 'live' ? { dev: '1' } : { dev: '1', data: next },
                  { replace: true },
                );
              }}
              options={DEV_BREAKUI_OPTIONS}
            />
          </div>
        </div>
      ) : null}
    </div>
  );
}
