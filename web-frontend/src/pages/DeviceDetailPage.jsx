import {
  Alert,
  Button,
  Descriptions,
  Empty,
  Image,
  Segmented,
  Skeleton,
  Tag,
  Timeline,
  Typography,
} from 'antd';
import {
  ArrowLeft,
  Camera,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
} from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { useParams, useSearchParams } from 'react-router-dom';

import { resolveMediaUrl } from '../api/client';
import { devicesApi } from '../api/devicesApi';
import { Gate3ApprovePartsPanel } from '../components/approvals/Gate3ApprovePartsPanel';
import {
  APPROVALS_DEV_RECORDS_BY_DEVICE_ID,
  WORST_CASE_COMPATIBLE_PARTS,
} from '../components/approvals/approvalsDevFixtures';
import { LinkButton } from '../components/common/LinkButton';
import { FourAngleImageUploader } from '../components/devices/FourAngleImageUploader';
import { QrLabelActionPanel } from '../components/devices/QrLabelActionPanel';
import { SellerDecisionPanel } from '../components/devices/SellerDecisionPanel';
import {
  WORST_CASE_DEVICE_DETAIL,
  WORST_CASE_DEVICE_INSPECTION,
  WORST_CASE_GATE2_DETAIL,
  WORST_CASE_GATE2_INSPECTION,
  WORST_CASE_LOCKED_DETAIL,
  WORST_CASE_REJECTED_DETAIL,
  WORST_CASE_REJECTED_INSPECTION,
} from '../components/devices/devicesDevFixtures';
import { useAuth } from '../context/authContextStore';
import {
  DEVICE_STATUS_META,
  DEVICE_TYPE_META,
  IMAGE_TYPE_META,
  OVERALL_GRADE_META,
  PAYMENT_METHOD_META,
  WARRANTY_TICKET_STATUS_META,
  formatDateTimeVi,
  formatSpecsEntries,
  formatVnd,
  humanizeApiMessage,
  humanizeTimelineEvent,
} from '../constants/deviceMeta';

const DEV_BREAKUI_OPTIONS = [
  { label: 'Dữ liệu thật', value: 'live' },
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
  const { user } = useAuth();
  const { deviceId } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const rawDataParam = import.meta.env.DEV ? searchParams.get('data') || 'live' : 'live';
  const devDataMode = [
    'live',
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

  const [devDecisionOverride, setDevDecisionOverride] = useState(null);
  const [devApproveOverride, setDevApproveOverride] = useState(null);
  const [devLockOverride, setDevLockOverride] = useState(null);
  const [devReadyOverride, setDevReadyOverride] = useState(null);
  const [loadedInspection, setLoadedInspection] = useState(null);
  const [inspectionRefreshNonce, setInspectionRefreshNonce] = useState(0);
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
      setLoadedInspection(null);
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
    user?.full_name,
    user?.role,
  ]);

  const device = devFixtureBundle.device;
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
    () => formatSpecsEntries(rawSpecsJson),
    [rawSpecsJson],
  );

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

  const statusMeta = DEVICE_STATUS_META[device.status] || {
    label: device.status,
    tagColor: 'default',
  };
  const deviceTypeMeta = DEVICE_TYPE_META[device.device_model?.device_type] || {
    label: 'Thiết bị',
    tagColor: 'default',
  };
  const showInteractiveUploader =
    devDataMode === 'live' && device.status === 'PENDING_INSPECTION' && !device.has_required_images;
  const inspectionGradeMeta = device.latest_inspection?.overall_grade
    ? OVERALL_GRADE_META[device.latest_inspection.overall_grade] || {
        label: device.latest_inspection.overall_grade,
        tagColor: 'default',
      }
    : null;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      <div
        style={{
          display: 'flex',
          flexWrap: 'wrap',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 10,
        }}
      >
        <LinkButton to={listBackPath} icon={<ArrowLeft size={15} />} className="app-touch-target">
          Quay lại danh sách thiết bị
        </LinkButton>

        {devDataMode === 'live' ? (
          <Button
            icon={<RefreshCw size={14} />}
            loading={detailState.loading}
            onClick={fetchDetail}
            className="app-touch-target"
          >
            Làm mới hồ sơ
          </Button>
        ) : null}
      </div>

      <section
        aria-label="Tổng quan hồ sơ thiết bị"
        style={{
          backgroundColor: '#FFFFFF',
          border: '1px solid var(--border-hairline)',
          borderRadius: 12,
          padding: 20,
          display: 'flex',
          flexWrap: 'wrap',
          alignItems: 'flex-start',
          justifyContent: 'space-between',
          gap: 14,
        }}
      >
        <div style={{ minWidth: 0, flex: '1 1 300px' }}>
          <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 8 }}>
            <span className="mono-nowrap" style={{ fontSize: 14, fontWeight: 700, color: '#0F766E' }}>
              {device.receipt_code}
            </span>
            <Tag color={deviceTypeMeta.tagColor} style={{ margin: 0 }}>
              {deviceTypeMeta.label}
            </Tag>
            <Tag
              color={device.has_required_images ? 'success' : 'orange'}
              style={{ margin: 0 }}
            >
              {device.has_required_images
                ? 'Đủ 4/4 ảnh góc'
                : `Ảnh ${device.uploaded_required_image_types?.length || 0}/4`}
            </Tag>
          </div>
          <Typography.Title
            level={2}
            style={{ margin: '6px 0 4px', fontSize: 21, lineHeight: 1.3, overflowWrap: 'anywhere' }}
          >
            {device.device_model?.brand} {device.device_model?.model_name} (
            {device.device_model?.storage_capacity})
          </Typography.Title>
          <Typography.Text style={{ color: 'var(--text-secondary)', fontSize: 13.5 }}>
            Tiếp nhận lúc{' '}
            <span className="tabular-nums">{formatDateTimeVi(device.created_at)}</span>
          </Typography.Text>
        </div>

        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, flexShrink: 0 }}>
          {inspectionGradeMeta ? (
            <Tag
              color={inspectionGradeMeta.tagColor}
              style={{ margin: 0, fontSize: 13, padding: '4px 10px', fontWeight: 600 }}
            >
              <span className="tabular-nums">
                {inspectionGradeMeta.label} · {device.latest_inspection.overall_score}/100
              </span>
            </Tag>
          ) : null}
          <Tag color={statusMeta.tagColor} style={{ margin: 0, fontSize: 13, padding: '4px 10px', fontWeight: 600 }}>
            {statusMeta.label}
          </Tag>
        </div>
      </section>

      <div className="device-detail-grid">
        <div style={{ display: 'flex', flexDirection: 'column', gap: 18, minWidth: 0 }}>
          <QrLabelActionPanel
            device={device}
            devMode={devDataMode}
            onMarkedReady={async (readyPayload) => {
              if (devDataMode !== 'live') {
                setDevReadyOverride(readyPayload);
                return;
              }
              setInspectionRefreshNonce((n) => n + 1);
              await fetchDetail();
            }}
          />

          {device.latest_inspection ? (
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
          ) : null}

          {showGate3Panel ? (
            <Gate3ApprovePartsPanel
              device={device}
              inspection={activeInspection}
              userRole={user?.role}
              devMode={devDataMode}
              mockCompatibleParts={devDataMode !== 'live' ? WORST_CASE_COMPATIBLE_PARTS : []}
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
          ) : null}

          <section
            aria-label="Thông số và thông tin tiếp nhận"
            style={{
              backgroundColor: '#FFFFFF',
              border: '1px solid var(--border-hairline)',
              borderRadius: 12,
              padding: 20,
              display: 'flex',
              flexDirection: 'column',
              gap: 14,
            }}
          >
            <Typography.Title level={4} style={{ margin: 0, fontSize: 16 }}>
              Thông tin tiếp nhận và cấu hình
            </Typography.Title>

            <Descriptions
              bordered
              size="small"
              column={{ xs: 1, sm: 2 }}
              styles={{ label: { color: 'var(--text-secondary)', width: 155 } }}
            >
              <Descriptions.Item label="IMEI 1">
                <span className="mono-nowrap">{device.imei_1}</span>
              </Descriptions.Item>
              <Descriptions.Item label="IMEI 2">
                {device.imei_2 ? (
                  <span className="mono-nowrap">{device.imei_2}</span>
                ) : (
                  <span style={{ color: 'var(--text-secondary)' }}>Không có</span>
                )}
              </Descriptions.Item>
              <Descriptions.Item label="Số Serial">
                <span className="mono-code">{device.serial_number || 'Không có'}</span>
              </Descriptions.Item>
              <Descriptions.Item label="Màu sắc">
                <span style={{ overflowWrap: 'anywhere' }}>{device.color || 'Chưa ghi nhận'}</span>
              </Descriptions.Item>
              {!device.latest_inspection ? (
                <Descriptions.Item label="Giá tham khảo">
                  <strong className="tabular-nums" style={{ color: '#0F766E' }}>
                    {formatVnd(device.device_model?.base_market_price)}
                  </strong>
                </Descriptions.Item>
              ) : null}
              <Descriptions.Item
                label="Nhân viên tiếp nhận"
                span={device.latest_inspection ? { xs: 1, sm: 2 } : 1}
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

          <section
            aria-label="Thư viện ảnh thiết bị"
            style={{
              backgroundColor: '#FFFFFF',
              border: '1px solid var(--border-hairline)',
              borderRadius: 12,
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
                    Bộ ảnh hiện trạng thiết bị
                  </Typography.Title>
                  <Tag color="cyan" style={{ margin: 0 }}>
                    <span className="tabular-nums">{device.images?.length || 0} ảnh đã lưu</span>
                  </Tag>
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

          {Array.isArray(device.replacements) && device.replacements.length > 0 ? (
            <section
              aria-label="Lịch sử thay thế linh kiện"
              style={{
                backgroundColor: '#FFFFFF',
                border: '1px solid var(--border-hairline)',
                borderRadius: 12,
                padding: 20,
                display: 'flex',
                flexDirection: 'column',
                gap: 12,
              }}
            >
              <Typography.Title level={4} style={{ margin: 0, fontSize: 16 }}>
                Lịch sử xuất kho và thay thế linh kiện
              </Typography.Title>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                {device.replacements.map((rep) => (
                  <div
                    key={rep.replacement_id}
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
                      <span style={{ fontWeight: 600, fontSize: 14, overflowWrap: 'anywhere' }}>
                        {rep.part_name}{' '}
                        <span className="mono-nowrap" style={{ fontSize: 12.5, color: 'var(--text-secondary)' }}>
                          ({rep.part_code})
                        </span>
                      </span>
                      <span className="tabular-nums" style={{ fontWeight: 600, color: '#0F766E' }}>
                        {formatVnd(rep.unit_cost_snapshot)} × {rep.quantity}
                      </span>
                    </div>
                    <div style={{ fontSize: 12.5, color: 'var(--text-secondary)' }}>
                      Duyệt xuất: {rep.approved_by_name || 'Quản trị viên'} · Lắp đặt:{' '}
                      {rep.replaced_by_name || 'Đang chờ kỹ thuật viên hoàn tất'} ·{' '}
                      <span className="tabular-nums">{formatDateTimeVi(rep.replaced_at)}</span>
                    </div>
                  </div>
                ))}
              </div>
            </section>
          ) : null}

          {device.sales_invoice || (device.warranty_tickets && device.warranty_tickets.length > 0) ? (
            <section
              aria-label="Thông tin bán lẻ và bảo hành"
              style={{
                backgroundColor: '#FFFFFF',
                border: '1px solid var(--border-hairline)',
                borderRadius: 12,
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

        <div style={{ display: 'flex', flexDirection: 'column', gap: 18, minWidth: 0 }}>
          <section
            aria-label="Thông tin người bán đã ẩn bớt"
            style={{
              backgroundColor: '#FFFFFF',
              border: '1px solid var(--border-hairline)',
              borderRadius: 12,
              padding: 20,
              display: 'flex',
              flexDirection: 'column',
              gap: 12,
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <ShieldCheck size={18} color="#0F766E" aria-hidden="true" />
              <Typography.Title level={4} style={{ margin: 0, fontSize: 16 }}>
                Thông tin người bán
              </Typography.Title>
            </div>

            <Alert
              type="info"
              showIcon
              icon={<ShieldAlert size={15} />}
              title="Bảo vệ dữ liệu cá nhân"
              description="Số điện thoại và CCCD được tự động ẩn bớt ký tự đầu khi hiển thị nội bộ."
            />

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
              padding: 20,
              display: 'flex',
              flexDirection: 'column',
              gap: 14,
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
              <Typography.Title level={4} style={{ margin: 0, fontSize: 16 }}>
                Dòng thời gian xử lý
              </Typography.Title>
              <Tag color="default" style={{ margin: 0 }}>
                <span className="tabular-nums">{timelineItems.length} sự kiện</span>
              </Tag>
            </div>

            {timelineItems.length === 0 ? (
              <Empty
                image={Empty.PRESENTED_IMAGE_SIMPLE}
                description="Chưa ghi nhận sự kiện xử lý nào."
              />
            ) : (
              <Timeline items={timelineItems} />
            )}
          </section>
        </div>
      </div>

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
