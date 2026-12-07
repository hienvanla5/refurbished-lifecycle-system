import {
  Alert,
  Button,
  Collapse,
  Empty,
  Image,
  Segmented,
  Skeleton,
  Typography,
} from 'antd';
import {
  ArrowRight,
  Award,
  BatteryCharging,
  BatteryFull,
  BatteryMedium,
  Camera,
  CheckCircle2,
  ClipboardCheck,
  Clock,
  Lock,
  RefreshCw,
  SearchX,
  ShieldCheck,
  Smartphone,
  Tablet,
  Wrench,
} from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useParams, useSearchParams } from 'react-router-dom';

import { resolveMediaUrl } from '../api/client';
import { publicApi } from '../api/publicApi';
import {
  EXPIRED_GRADE_C_PUBLIC_TRACE,
  ORIGINAL_GRADE_A_PUBLIC_TRACE,
  WORST_CASE_PUBLIC_TRACE,
} from '../components/public/publicTraceDevFixtures';
import {
  DEVICE_TYPE_META,
  IMAGE_TYPE_META,
  OVERALL_GRADE_META,
  PUBLIC_BATTERY_STATUS_META,
  PUBLIC_WARRANTY_STATUS_META,
  WARRANTY_TICKET_STATUS_META,
  formatDateTimeVi,
  formatDateVi,
  formatSpecsEntries,
  formatVnd,
  getPartCategoryMeta,
  humanizeApiMessage,
} from '../constants/deviceMeta';

const DEV_BREAKUI_OPTIONS = [
  { label: 'Dữ liệu thật', value: 'live' },
  { label: 'Đủ dữ liệu & biên dài', value: 'worst' },
  { label: 'Hạng A nguyên bản', value: 'original' },
  { label: 'Hạng C hết bảo hành', value: 'expired' },
  { label: 'Không tìm thấy (404)', value: 'notfound' },
];

const PUBLIC_STATUS_SHORT_META = {
  LOCKED: { label: 'Đã niêm phong', tone: 'teal' },
  READY_FOR_SALE: { label: 'Sẵn sàng bán', tone: 'success' },
  SOLD: { label: 'Đã bán lẻ', tone: 'success' },
  IN_WARRANTY: { label: 'Đang bảo hành', tone: 'warning' },
};

const PILL_TONES = {
  success: { backgroundColor: '#DCFCE7', color: '#14532D', borderColor: '#86EFAC' },
  teal: { backgroundColor: '#CCFBF1', color: '#134E4A', borderColor: '#5EEAD4' },
  warning: { backgroundColor: '#FEF3C7', color: '#78350F', borderColor: '#FCD34D' },
  danger: { backgroundColor: '#FEE2E2', color: '#7F1D1D', borderColor: '#FCA5A5' },
  neutral: { backgroundColor: '#F1F5F9', color: '#1E293B', borderColor: '#CBD5E1' },
};

function StatusPill({ tone = 'neutral', children, style = {} }) {
  const palette = PILL_TONES[tone] || PILL_TONES.neutral;
  return (
    <span
      className="public-status-pill"
      style={{
        backgroundColor: palette.backgroundColor,
        color: palette.color,
        borderColor: palette.borderColor,
        ...style,
      }}
    >
      {children}
    </span>
  );
}

function gradeTone(grade) {
  if (grade === 'A') return 'success';
  if (grade === 'B') return 'teal';
  if (grade === 'C') return 'warning';
  return 'danger';
}

function batteryTone(status) {
  if (status === 'REPLACED_NEW') return 'success';
  if (status === 'DEGRADED') return 'warning';
  return 'teal';
}

function warrantyTone(status) {
  if (status === 'ACTIVE') return 'success';
  if (status === 'IN_WARRANTY') return 'warning';
  if (status === 'NOT_ACTIVATED') return 'teal';
  return 'neutral';
}

function PublicAngleTile({ image }) {
  const [broken, setBroken] = useState(false);
  const src = resolveMediaUrl(image.image_url);
  const label = IMAGE_TYPE_META[image.image_type] || 'Ảnh thiết bị';

  return (
    <div className="public-angle-item">
      <div className={`angle-preview-frame${src && !broken ? ' has-image' : ''}`}>
        {src && !broken ? (
          <Image
            src={src}
            alt={`Ảnh ${label.toLowerCase()} của thiết bị`}
            style={{ width: '100%', height: '100%', objectFit: 'cover', display: 'block' }}
            styles={{ root: { width: '100%', height: '100%' } }}
            preview={{ cover: 'Phóng to' }}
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
              color: '#475569',
            }}
          >
            <Camera size={20} color="#9A3412" aria-hidden="true" />
            <span style={{ fontSize: 12 }}>Chưa tải được ảnh xem trước</span>
          </div>
        )}
      </div>

      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 6,
        }}
      >
        <span style={{ fontSize: 13, fontWeight: 600, color: 'var(--text-primary)' }}>
          {label}
        </span>
        <span className="tabular-nums" style={{ fontSize: 11.5, color: '#475569' }}>
          {formatDateVi(image.captured_at)}
        </span>
      </div>
    </div>
  );
}

function PublicEvidenceThumb({ url, criteriaName }) {
  const [broken, setBroken] = useState(false);
  const src = resolveMediaUrl(url);
  if (!src) {
    return null;
  }
  if (broken) {
    return (
      <span
        style={{
          display: 'inline-flex',
          alignItems: 'center',
          gap: 4,
          fontSize: 11.5,
          color: '#78350F',
          backgroundColor: '#FEF3C7',
          borderRadius: 6,
          padding: '3px 8px',
        }}
      >
        <Camera size={12} aria-hidden="true" />
        Không tải được ảnh minh chứng
      </span>
    );
  }
  return (
    <div
      style={{
        width: 56,
        height: 56,
        borderRadius: 8,
        overflow: 'hidden',
        backgroundColor: '#0F172A',
        flexShrink: 0,
      }}
    >
      <Image
        src={src}
        alt={`Ảnh minh chứng hạng mục: ${criteriaName}`}
        width={56}
        height={56}
        style={{ width: 56, height: 56, objectFit: 'cover', display: 'block' }}
        preview={{ cover: 'Xem' }}
        onError={() => setBroken(true)}
      />
    </div>
  );
}

export function PublicTracePage() {
  const { qrCode = '' } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();

  const rawDataParam = import.meta.env.DEV ? searchParams.get('data') || 'live' : 'live';
  const devDataMode = ['live', 'worst', 'original', 'expired', 'notfound'].includes(rawDataParam)
    ? rawDataParam
    : 'live';
  const showDevSwitcher = import.meta.env.DEV && searchParams.get('dev') === '1';

  const trimmedQr = qrCode.trim();
  const [fetchState, setFetchState] = useState({
    loading: Boolean(trimmedQr),
    data: null,
    notFound: !trimmedQr,
    error: null,
  });
  const [criteriaFilter, setCriteriaFilter] = useState('ALL');
  const [openGroups, setOpenGroups] = useState([]);

  const fetchPassport = useCallback(async () => {
    if (!trimmedQr) {
      setFetchState({ loading: false, data: null, notFound: true, error: null });
      return;
    }
    setFetchState((prev) => ({
      loading: true,
      data: prev.data?.qr_code === trimmedQr ? prev.data : null,
      notFound: false,
      error: null,
    }));
    try {
      const res = await publicApi.getTracePassport(trimmedQr);
      setFetchState({
        loading: false,
        data: res.data || null,
        notFound: !res.data,
        error: null,
      });
    } catch (err) {
      if (err.status === 404) {
        setFetchState({
          loading: false,
          data: null,
          notFound: true,
          error: null,
        });
        return;
      }
      setFetchState({
        loading: false,
        data: null,
        notFound: false,
        error:
          humanizeApiMessage(err.message) ||
          'Chưa thể kết nối để tải hồ sơ kiểm định. Vui lòng thử lại.',
      });
    }
  }, [trimmedQr]);

  useEffect(() => {
    if (devDataMode !== 'live') {
      return undefined;
    }
    const timer = window.setTimeout(() => {
      fetchPassport();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [devDataMode, fetchPassport]);

  const passport = useMemo(() => {
    if (devDataMode === 'worst') return WORST_CASE_PUBLIC_TRACE;
    if (devDataMode === 'original') return ORIGINAL_GRADE_A_PUBLIC_TRACE;
    if (devDataMode === 'expired') return EXPIRED_GRADE_C_PUBLIC_TRACE;
    if (devDataMode === 'notfound') return null;
    return fetchState.data;
  }, [devDataMode, fetchState.data]);

  const isNotFound =
    devDataMode === 'notfound' ||
    (devDataMode === 'live' && !fetchState.loading && (fetchState.notFound || !trimmedQr));
  const isNetworkError =
    devDataMode === 'live' && !fetchState.loading && !isNotFound && Boolean(fetchState.error);
  const isLoading = devDataMode === 'live' && fetchState.loading && !passport;

  const rawInspectionDetails = passport?.inspection_details;
  const rawSpecsJson = passport?.device_info?.specs_json;

  const groupedCriteria = useMemo(() => {
    const rawDetails = Array.isArray(rawInspectionDetails) ? rawInspectionDetails : [];
    const filtered =
      criteriaFilter === 'ATTENTION'
        ? rawDetails.filter(
            (item) =>
              item.was_replaced ||
              item.result_status === 'DEGRADED' ||
              item.result_status === 'FAIL_REPLACE',
          )
        : rawDetails;

    const groups = [];
    const byName = new Map();
    for (const item of filtered) {
      const grpName = item.group_name || 'Kiểm tra kỹ thuật';
      let bucket = byName.get(grpName);
      if (!bucket) {
        bucket = {
          groupName: grpName,
          items: [],
          passedCount: 0,
          replacedCount: 0,
          degradedCount: 0,
        };
        byName.set(grpName, bucket);
        groups.push(bucket);
      }
      bucket.items.push(item);
      if (item.was_replaced) {
        bucket.replacedCount += 1;
      } else if (item.result_status === 'PASS') {
        bucket.passedCount += 1;
      } else {
        bucket.degradedCount += 1;
      }
    }
    return groups;
  }, [criteriaFilter, rawInspectionDetails]);

  const defaultExpandedGroups = useMemo(() => {
    const highlighted = groupedCriteria
      .filter((g) => g.replacedCount > 0 || g.degradedCount > 0)
      .map((g) => g.groupName);
    if (highlighted.length > 0) {
      return highlighted;
    }
    return groupedCriteria.length > 0 ? [groupedCriteria[0].groupName] : [];
  }, [groupedCriteria]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setOpenGroups(defaultExpandedGroups);
    }, 0);
    return () => window.clearTimeout(timer);
  }, [defaultExpandedGroups, passport?.qr_code, criteriaFilter]);

  const specsEntries = useMemo(() => formatSpecsEntries(rawSpecsJson), [rawSpecsJson]);
  const batteryCapacitySpec = useMemo(
    () => specsEntries.find((spec) => spec.key === 'battery_design_mah') || null,
    [specsEntries],
  );

  const publicStatusMeta = passport?.device_status
    ? PUBLIC_STATUS_SHORT_META[passport.device_status] || { label: 'Đã niêm phong', tone: 'teal' }
    : { label: 'Không tìm thấy', tone: 'neutral' };

  const gradeMeta = passport?.inspection_summary?.overall_grade
    ? OVERALL_GRADE_META[passport.inspection_summary.overall_grade] || {
        label: `Hạng ${passport.inspection_summary.overall_grade}`,
        description: 'Đã kiểm định đạt tiêu chuẩn',
      }
    : null;

  const batteryMeta = passport?.inspection_summary?.battery_status
    ? PUBLIC_BATTERY_STATUS_META[passport.inspection_summary.battery_status] ||
      PUBLIC_BATTERY_STATUS_META.ORIGINAL_GOOD
    : PUBLIC_BATTERY_STATUS_META.ORIGINAL_GOOD;

  const warrantyMeta = passport?.electronic_warranty?.status
    ? PUBLIC_WARRANTY_STATUS_META[passport.electronic_warranty.status] ||
      PUBLIC_WARRANTY_STATUS_META.NOT_ACTIVATED
    : PUBLIC_WARRANTY_STATUS_META.NOT_ACTIVATED;

  const deviceTypeMeta = passport?.device_info?.device_type
    ? DEVICE_TYPE_META[passport.device_info.device_type] || { label: 'Thiết bị' }
    : { label: 'Thiết bị' };

  const attentionCount =
    (passport?.inspection_summary?.replaced_criteria_count || 0) +
    (passport?.inspection_summary?.degraded_criteria_count || 0);

  const allGroupKeys = useMemo(() => groupedCriteria.map((g) => g.groupName), [groupedCriteria]);
  const allExpanded =
    allGroupKeys.length > 0 && allGroupKeys.every((key) => openGroups.includes(key));

  const collapseItems = useMemo(
    () =>
      groupedCriteria.map((group) => ({
        key: group.groupName,
        label: (
          <div
            style={{
              display: 'flex',
              flexWrap: 'wrap',
              alignItems: 'center',
              justifyContent: 'space-between',
              gap: 8,
              width: '100%',
            }}
          >
            <span style={{ fontWeight: 600, fontSize: 14, color: 'var(--text-primary)' }}>
              {group.groupName}
            </span>
            <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 6 }}>
              {group.replacedCount > 0 ? (
                <StatusPill tone="teal">
                  <span className="tabular-nums">{group.replacedCount} đã thay mới</span>
                </StatusPill>
              ) : null}
              {group.degradedCount > 0 ? (
                <StatusPill tone="warning">
                  <span className="tabular-nums">{group.degradedCount} hao mòn</span>
                </StatusPill>
              ) : null}
              {group.replacedCount === 0 && group.degradedCount === 0 ? (
                <StatusPill tone="success">
                  <span className="tabular-nums">
                    {group.passedCount}/{group.items.length} đạt chuẩn
                  </span>
                </StatusPill>
              ) : null}
            </div>
          </div>
        ),
        children: (
          <Image.PreviewGroup>
            <div className="public-flat-list">
              {group.items.map((item) => {
                const isReplaced = Boolean(item.was_replaced);
                const isDegraded = !isReplaced && item.result_status !== 'PASS';
                const statusLabel = isReplaced
                  ? 'Đã thay mới'
                  : isDegraded
                    ? 'Có hao mòn'
                    : 'Đạt chuẩn';
                const tone = isReplaced ? 'teal' : isDegraded ? 'warning' : 'success';

                return (
                  <div
                    key={item.display_order}
                    data-testid={`public-criteria-row-${item.display_order}`}
                    className={`public-criteria-row${
                      isReplaced ? ' is-replaced' : isDegraded ? ' is-degraded' : ''
                    }`}
                  >
                    <div
                      style={{
                        display: 'flex',
                        alignItems: 'flex-start',
                        justifyContent: 'space-between',
                        gap: 8,
                      }}
                    >
                      <div style={{ display: 'flex', alignItems: 'flex-start', gap: 8, minWidth: 0 }}>
                        <span
                          className="tabular-nums"
                          style={{
                            minWidth: 26,
                            height: 22,
                            borderRadius: 6,
                            backgroundColor: '#E2E8F0',
                            color: '#0F172A',
                            fontSize: 11.5,
                            fontWeight: 700,
                            display: 'inline-flex',
                            alignItems: 'center',
                            justifyContent: 'center',
                            flexShrink: 0,
                          }}
                        >
                          {String(item.display_order).padStart(2, '0')}
                        </span>
                        <div style={{ minWidth: 0 }}>
                          <div
                            style={{
                              fontSize: 13.5,
                              fontWeight: 600,
                              color: 'var(--text-primary)',
                              lineHeight: 1.38,
                              overflowWrap: 'anywhere',
                            }}
                          >
                            {item.criteria_name}
                          </div>
                          {item.pass_standard ? (
                            <div
                              style={{
                                fontSize: 12,
                                color: '#475569',
                                marginTop: 2,
                                lineHeight: 1.4,
                                overflowWrap: 'anywhere',
                              }}
                            >
                              Tiêu chuẩn: {item.pass_standard}
                            </div>
                          ) : null}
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
                        <StatusPill tone={tone}>{statusLabel}</StatusPill>
                        {item.deducted_points > 0 ? (
                          <span
                            className="tabular-nums"
                            style={{ fontSize: 12, fontWeight: 700, color: '#9A3412', whiteSpace: 'nowrap' }}
                          >
                            -{item.deducted_points} điểm
                          </span>
                        ) : null}
                      </div>
                    </div>

                    {item.note || item.evidence_image_url ? (
                      <div
                        style={{
                          display: 'flex',
                          alignItems: 'flex-start',
                          justifyContent: 'space-between',
                          gap: 10,
                          paddingTop: 2,
                        }}
                      >
                        {item.note ? (
                          <div
                            style={{
                              fontSize: 12.5,
                              color: '#334155',
                              lineHeight: 1.45,
                              overflowWrap: 'anywhere',
                              flex: 1,
                              minWidth: 0,
                            }}
                          >
                            {item.note}
                          </div>
                        ) : (
                          <span style={{ flex: 1 }} />
                        )}
                        {item.evidence_image_url ? (
                          <PublicEvidenceThumb
                            url={item.evidence_image_url}
                            criteriaName={item.criteria_name}
                          />
                        ) : null}
                      </div>
                    ) : null}
                  </div>
                );
              })}
            </div>
          </Image.PreviewGroup>
        ),
      })),
    [groupedCriteria],
  );

  return (
    <div className="public-trace-shell">
      <main className="public-trace-container">
        <header className="public-dpp-header">
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, minWidth: 0 }}>
            <div
              style={{
                width: 38,
                height: 38,
                borderRadius: 10,
                backgroundColor: '#0F766E',
                display: 'grid',
                placeItems: 'center',
                flexShrink: 0,
              }}
            >
              <ShieldCheck size={20} color="#FFFFFF" aria-hidden="true" />
            </div>
            <div style={{ minWidth: 0 }}>
              <div style={{ fontWeight: 700, fontSize: 15, color: 'var(--text-primary)', lineHeight: 1.25 }}>
                Hộ chiếu Thiết bị
              </div>
              <div style={{ fontSize: 12, color: '#475569', lineHeight: 1.3 }}>
                Hồ sơ kiểm định minh bạch công khai
              </div>
            </div>
          </div>

          <StatusPill tone={isNotFound ? 'neutral' : publicStatusMeta.tone}>
            {isNotFound ? 'Không tìm thấy' : publicStatusMeta.label}
          </StatusPill>
        </header>

        {isLoading ? (
          <section className="public-dpp-card" aria-label="Đang tải hồ sơ thiết bị">
            <Skeleton active paragraph={{ rows: 4 }} />
            <Skeleton active paragraph={{ rows: 5 }} style={{ marginTop: 12 }} />
          </section>
        ) : isNotFound ? (
          <section
            className="public-dpp-card"
            data-testid="public-trace-not-found"
            aria-label="Không tìm thấy hồ sơ thiết bị hợp lệ"
            style={{ textAlign: 'center', alignItems: 'center', padding: '28px 20px' }}
          >
            <div
              style={{
                width: 56,
                height: 56,
                borderRadius: 14,
                backgroundColor: '#FEF2F2',
                display: 'grid',
                placeItems: 'center',
                color: '#B91C1C',
              }}
            >
              <SearchX size={26} aria-hidden="true" />
            </div>
            <Typography.Title
              level={1}
              style={{ margin: '4px 0 0', fontSize: 20, lineHeight: 1.35, color: 'var(--text-primary)' }}
            >
              Không tìm thấy hồ sơ thiết bị hợp lệ
            </Typography.Title>
            <Typography.Paragraph
              style={{ margin: 0, fontSize: 14, color: '#475569', maxWidth: 360 }}
            >
              Mã QR không tồn tại, bị sai ký tự hoặc thiết bị chưa hoàn tất khóa hồ sơ kiểm định. Vui lòng kiểm tra lại tem QR dán trên máy hoặc hỏi nhân viên cửa hàng.
            </Typography.Paragraph>
            {trimmedQr && devDataMode === 'live' ? (
              <div style={{ marginTop: 6 }}>
                <Button
                  type="primary"
                  icon={<RefreshCw size={15} />}
                  onClick={fetchPassport}
                  className="app-touch-target"
                >
                  Thử tải lại
                </Button>
              </div>
            ) : null}
          </section>
        ) : isNetworkError ? (
          <section className="public-dpp-card" aria-label="Lỗi kết nối">
            <Alert
              type="error"
              showIcon
              title="Chưa thể tải hồ sơ thiết bị"
              description={fetchState.error}
            />
            <Button
              type="primary"
              icon={<RefreshCw size={15} />}
              onClick={fetchPassport}
              className="app-touch-target"
              block
            >
              Thử lại
            </Button>
          </section>
        ) : passport ? (
          <>
            {/* Định danh thiết bị cô đọng */}
            <section className="public-dpp-card" aria-label="Thông tin thiết bị" data-testid="public-device-hero">
              <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between', gap: 8 }}>
                <div style={{ display: 'inline-flex', alignItems: 'center', gap: 6, color: '#0F766E', fontSize: 13, fontWeight: 600 }}>
                  {passport.device_info.device_type === 'TABLET_SIM' ? (
                    <Tablet size={15} aria-hidden="true" />
                  ) : (
                    <Smartphone size={15} aria-hidden="true" />
                  )}
                  <span>{deviceTypeMeta.label}</span>
                </div>
                <span
                  style={{
                    display: 'inline-flex',
                    alignItems: 'center',
                    gap: 4,
                    fontSize: 12,
                    fontWeight: 600,
                    color: '#14532D',
                  }}
                >
                  <Lock size={13} aria-hidden="true" />
                  <span>Hồ sơ đã khóa cố định</span>
                </span>
              </div>

              <div>
                <Typography.Title
                  level={1}
                  style={{
                    margin: 0,
                    fontSize: 22,
                    lineHeight: 1.28,
                    color: 'var(--text-primary)',
                    overflowWrap: 'anywhere',
                  }}
                >
                  {passport.device_info.brand} {passport.device_info.model_name}
                </Typography.Title>
                <div style={{ fontSize: 14, color: '#475569', marginTop: 4, overflowWrap: 'anywhere' }}>
                  {passport.device_info.storage_capacity}
                  {passport.device_info.color ? ` · ${passport.device_info.color}` : ''}
                </div>
              </div>

              <div
                style={{
                  display: 'flex',
                  flexWrap: 'wrap',
                  alignItems: 'baseline',
                  justifyContent: 'space-between',
                  gap: 8,
                  paddingTop: 10,
                  borderTop: '1px solid var(--border-hairline)',
                }}
              >
                {passport.inspection_summary.final_retail_price ? (
                  <div>
                    <div style={{ fontSize: 12, color: '#475569' }}>Giá niêm yết</div>
                    <div className="tabular-nums" style={{ fontSize: 21, fontWeight: 700, color: '#0F766E' }}>
                      {formatVnd(passport.inspection_summary.final_retail_price)}
                    </div>
                  </div>
                ) : null}

                <div style={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
                  <span style={{ fontSize: 12.5, color: '#475569' }}>
                    IMEI đối chiếu:{' '}
                    <strong className="mono-nowrap" style={{ color: 'var(--text-primary)' }}>
                      {passport.device_info.masked_imei}
                    </strong>
                  </span>
                  <span className="tabular-nums" style={{ fontSize: 12, color: '#475569' }}>
                    Niêm phong lúc {formatDateTimeVi(passport.inspection_summary.locked_at)}
                  </span>
                </div>
              </div>
            </section>

            {/* ƯU TIÊN 1 (74,1%): Tình trạng pin thực tế */}
            <section
              className="public-dpp-card"
              data-testid="public-priority-battery"
              aria-label="Tình trạng pin thực tế"
              style={{
                borderColor: batteryMeta.border,
                backgroundColor: batteryMeta.bg,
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
                <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  {passport.inspection_summary.battery_replaced ? (
                    <BatteryCharging size={19} color="#14532D" aria-hidden="true" />
                  ) : passport.inspection_summary.battery_status === 'DEGRADED' ? (
                    <BatteryMedium size={19} color="#78350F" aria-hidden="true" />
                  ) : (
                    <BatteryFull size={19} color="#134E4A" aria-hidden="true" />
                  )}
                  <Typography.Title level={2} style={{ margin: 0, fontSize: 16, color: 'var(--text-primary)' }}>
                    Tình trạng pin thực tế
                  </Typography.Title>
                </div>
                <StatusPill tone={batteryTone(passport.inspection_summary.battery_status)}>
                  {batteryMeta.label}
                </StatusPill>
              </div>

              <div
                style={{
                  fontSize: 14,
                  fontWeight: 500,
                  color: '#0F172A',
                  lineHeight: 1.5,
                  overflowWrap: 'anywhere',
                }}
              >
                {passport.inspection_summary.battery_health_note}
              </div>

              {batteryCapacitySpec ? (
                <div style={{ fontSize: 12.5, color: '#334155' }}>
                  Dung lượng thiết kế tham chiếu:{' '}
                  <strong className="tabular-nums">{batteryCapacitySpec.value}</strong>
                </div>
              ) : null}
            </section>

            {/* ƯU TIÊN 2 (70,4%): Lịch sử linh kiện đã thay thế */}
            <section
              className="public-dpp-card"
              data-testid="public-priority-replacements"
              aria-label="Lịch sử linh kiện đã thay thế"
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
                <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  <Wrench size={18} color="#0F766E" aria-hidden="true" />
                  <Typography.Title level={2} style={{ margin: 0, fontSize: 16 }}>
                    Lịch sử linh kiện đã thay thế
                  </Typography.Title>
                </div>
                <StatusPill tone={passport.replacement_history.length > 0 ? 'teal' : 'success'}>
                  <span className="tabular-nums">
                    {passport.replacement_history.length > 0
                      ? `${passport.replacement_history.length} linh kiện`
                      : 'Nguyên bản 100%'}
                  </span>
                </StatusPill>
              </div>

              {passport.replacement_history.length === 0 ? (
                <div
                  style={{
                    display: 'flex',
                    alignItems: 'flex-start',
                    gap: 8,
                    paddingTop: 10,
                    borderTop: '1px solid var(--border-hairline)',
                    color: '#14532D',
                    fontSize: 13.5,
                    lineHeight: 1.45,
                  }}
                >
                  <CheckCircle2 size={17} style={{ flexShrink: 0, marginTop: 2 }} aria-hidden="true" />
                  <span>
                    Toàn bộ linh kiện trên thiết bị giữ nguyên bản từ nhà sản xuất, không phát sinh thay thế trước khi niêm yết.
                  </span>
                </div>
              ) : (
                <div className="public-flat-list">
                  {passport.replacement_history.map((rep, idx) => {
                    const catMeta = getPartCategoryMeta(rep.part_category);
                    return (
                      <div key={`${rep.criteria_id || 'part'}-${idx}`} className="public-flat-row">
                        <div
                          style={{
                            display: 'flex',
                            flexWrap: 'wrap',
                            alignItems: 'flex-start',
                            justifyContent: 'space-between',
                            gap: 6,
                          }}
                        >
                          <span
                            style={{
                              fontSize: 14,
                              fontWeight: 600,
                              color: 'var(--text-primary)',
                              overflowWrap: 'anywhere',
                              flex: '1 1 200px',
                            }}
                          >
                            {rep.part_name}
                          </span>
                          <StatusPill tone="teal">{catMeta.label}</StatusPill>
                        </div>
                        <div
                          style={{
                            display: 'flex',
                            flexWrap: 'wrap',
                            alignItems: 'center',
                            justifyContent: 'space-between',
                            gap: 6,
                            fontSize: 12.5,
                            color: '#475569',
                          }}
                        >
                          <span>
                            {rep.criteria_name ? `Hạng mục: ${rep.criteria_name}` : 'Thay thế chuẩn kỹ thuật'}
                            {' · '}SL <strong className="tabular-nums">{rep.quantity}</strong>
                          </span>
                          <span className="tabular-nums">{formatDateVi(rep.replaced_at)}</span>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </section>

            {/* ƯU TIÊN 3 (57,4%): Điểm & Hạng chất lượng (phẳng, không lồng card) */}
            <section
              className="public-dpp-card"
              data-testid="public-priority-score"
              aria-label="Điểm và xếp hạng chất lượng"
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
                <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  <Award size={18} color="#0F766E" aria-hidden="true" />
                  <Typography.Title level={2} style={{ margin: 0, fontSize: 16 }}>
                    Điểm &amp; Xếp hạng chất lượng
                  </Typography.Title>
                </div>
                {gradeMeta ? (
                  <StatusPill
                    tone={gradeTone(passport.inspection_summary.overall_grade)}
                    style={{ fontSize: 13, padding: '4px 12px' }}
                  >
                    {gradeMeta.label}
                  </StatusPill>
                ) : null}
              </div>

              <div
                style={{
                  display: 'flex',
                  flexWrap: 'wrap',
                  alignItems: 'baseline',
                  justifyContent: 'space-between',
                  gap: 8,
                }}
              >
                <div className="tabular-nums" style={{ fontSize: 30, fontWeight: 800, color: '#0F766E', lineHeight: 1.1 }}>
                  {passport.inspection_summary.overall_score}
                  <span style={{ fontSize: 15, fontWeight: 600, color: '#334155' }}>/100 điểm</span>
                </div>
                {gradeMeta ? (
                  <span style={{ fontSize: 12.5, color: '#475569' }}>{gradeMeta.description}</span>
                ) : null}
              </div>

              <div className="public-score-strip">
                <div className="public-stat-cell">
                  <span style={{ fontSize: 12, color: '#475569' }}>Đạt chuẩn</span>
                  <strong className="tabular-nums" style={{ fontSize: 17, color: '#14532D' }}>
                    {passport.inspection_summary.passed_criteria_count}
                  </strong>
                </div>
                <div className="public-stat-cell">
                  <span style={{ fontSize: 12, color: '#475569' }}>Đã thay mới</span>
                  <strong className="tabular-nums" style={{ fontSize: 17, color: '#0F766E' }}>
                    {passport.inspection_summary.replaced_criteria_count}
                  </strong>
                </div>
                <div className="public-stat-cell">
                  <span style={{ fontSize: 12, color: '#475569' }}>Có hao mòn</span>
                  <strong className="tabular-nums" style={{ fontSize: 17, color: '#9A3412' }}>
                    {passport.inspection_summary.degraded_criteria_count}
                  </strong>
                </div>
              </div>
            </section>

            {/* ƯU TIÊN 4 (94,4%): Banner Cam kết Ẩn PII */}
            <section
              className="public-pii-banner"
              data-testid="public-pii-shield-banner"
              aria-label="Cam kết ẩn thông tin cá nhân"
            >
              <ShieldCheck size={19} color="#0F766E" style={{ flexShrink: 0, marginTop: 2 }} aria-hidden="true" />
              <div style={{ minWidth: 0 }}>
                <div style={{ fontSize: 14, fontWeight: 700, color: '#0F172A' }}>
                  Cam kết ẩn thông tin cá nhân tuyệt đối
                </div>
                <div style={{ fontSize: 13, color: '#334155', marginTop: 2, lineHeight: 1.48 }}>
                  {passport.privacy_commitment ||
                    'Trang này mở công khai không cần đăng nhập và không hiển thị họ tên, số điện thoại, CCCD hay địa chỉ của chủ máy trước đây cũng như người mua.'}
                </div>
              </div>
            </section>

            {/* ƯU TIÊN 5: Bảo hành điện tử (phẳng, không lồng card) */}
            <section
              className="public-dpp-card"
              data-testid="public-warranty-section"
              aria-label="Bảo hành điện tử"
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
                <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  <Clock size={18} color="#0F766E" aria-hidden="true" />
                  <Typography.Title level={2} style={{ margin: 0, fontSize: 16 }}>
                    Bảo hành điện tử
                  </Typography.Title>
                </div>
                <StatusPill tone={warrantyTone(passport.electronic_warranty.status)}>
                  {warrantyMeta.label}
                </StatusPill>
              </div>

              <div className="public-flat-list">
                <div className="public-kv-row">
                  <span style={{ color: '#475569' }}>Thời hạn bảo hành theo hạng</span>
                  <strong className="tabular-nums" style={{ color: '#0F172A' }}>
                    {passport.electronic_warranty.warranty_months
                      ? `${passport.electronic_warranty.warranty_months} tháng`
                      : 'Theo chính sách cửa hàng'}
                  </strong>
                </div>

                {passport.electronic_warranty.start_date && passport.electronic_warranty.end_date ? (
                  <div className="public-kv-row">
                    <span style={{ color: '#475569' }}>Hiệu lực bảo hành</span>
                    <strong className="tabular-nums" style={{ color: '#0F172A' }}>
                      {formatDateVi(passport.electronic_warranty.start_date)} –{' '}
                      {formatDateVi(passport.electronic_warranty.end_date)}
                    </strong>
                  </div>
                ) : (
                  <div style={{ fontSize: 13, color: '#134E4A', paddingTop: 8, borderTop: '1px solid var(--border-hairline)' }}>
                    Bảo hành điện tử sẽ tự động kích hoạt ngay khi lập hóa đơn bán lẻ tại cửa hàng.
                  </div>
                )}

                <div className="public-kv-row">
                  <span style={{ color: '#475569' }}>Số lần tiếp nhận bảo hành</span>
                  <strong className="tabular-nums" style={{ color: '#0F172A' }}>
                    {passport.electronic_warranty.repair_count} lượt
                  </strong>
                </div>
              </div>

              {Array.isArray(passport.electronic_warranty.warranty_history) &&
              passport.electronic_warranty.warranty_history.length > 0 ? (
                <div className="public-flat-list" style={{ paddingTop: 4 }}>
                  <div style={{ fontSize: 13, fontWeight: 700, color: 'var(--text-primary)' }}>
                    Lịch sử xử lý bảo hành
                  </div>
                  {passport.electronic_warranty.warranty_history.map((item, idx) => {
                    const wtMeta = WARRANTY_TICKET_STATUS_META[item.ticket_status] || {
                      label: 'Đã ghi nhận',
                    };
                    const wtTone =
                      item.ticket_status === 'COMPLETED'
                        ? 'success'
                        : item.ticket_status === 'REJECTED'
                          ? 'danger'
                          : 'warning';
                    return (
                      <div key={`wh-${idx}`} className="public-flat-row">
                        <div
                          style={{
                            display: 'flex',
                            flexWrap: 'wrap',
                            alignItems: 'center',
                            justifyContent: 'space-between',
                            gap: 6,
                          }}
                        >
                          <StatusPill tone={wtTone}>{wtMeta.label}</StatusPill>
                          <span className="tabular-nums" style={{ fontSize: 12, color: '#475569' }}>
                            {formatDateVi(item.created_at)}
                            {item.closed_at ? ` – ${formatDateVi(item.closed_at)}` : ''}
                          </span>
                        </div>
                        <div style={{ fontSize: 13, color: 'var(--text-primary)', overflowWrap: 'anywhere' }}>
                          {item.issue_summary}
                        </div>
                        {item.resolution_note ? (
                          <div style={{ fontSize: 12.5, color: '#475569', overflowWrap: 'anywhere' }}>
                            Kết quả: {item.resolution_note}
                          </div>
                        ) : null}
                      </div>
                    );
                  })}
                </div>
              ) : null}
            </section>

            {/* ƯU TIÊN 6: Accordion 25 hạng mục kiểm định */}
            <section
              className="public-dpp-card"
              data-testid="public-criteria-accordion"
              aria-label="Chi tiết 25 hạng mục kiểm định kỹ thuật"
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
                <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  <ClipboardCheck size={18} color="#0F766E" aria-hidden="true" />
                  <Typography.Title level={2} style={{ margin: 0, fontSize: 16 }}>
                    Chi tiết {passport.inspection_summary.total_criteria_count || 25} hạng mục kiểm tra
                  </Typography.Title>
                </div>

                {allGroupKeys.length > 0 ? (
                  <Button
                    size="small"
                    type="default"
                    onClick={() => setOpenGroups(allExpanded ? [] : allGroupKeys)}
                    className="app-touch-target"
                  >
                    {allExpanded ? 'Thu gọn' : 'Mở tất cả'}
                  </Button>
                ) : null}
              </div>

              <div className="device-status-pills" role="group" aria-label="Lọc hạng mục kiểm tra">
                <button
                  type="button"
                  className="device-filter-pill"
                  aria-pressed={criteriaFilter === 'ALL'}
                  onClick={() => setCriteriaFilter('ALL')}
                >
                  Tất cả ({passport.inspection_summary.total_criteria_count || 25})
                </button>
                <button
                  type="button"
                  className="device-filter-pill"
                  aria-pressed={criteriaFilter === 'ATTENTION'}
                  onClick={() => setCriteriaFilter('ATTENTION')}
                >
                  Đã thay &amp; Hao mòn ({attentionCount})
                </button>
              </div>

              {collapseItems.length === 0 ? (
                <Empty
                  image={Empty.PRESENTED_IMAGE_SIMPLE}
                  description="Tất cả 25 hạng mục đều đạt chuẩn nguyên bản, không có điểm trừ."
                />
              ) : (
                <Collapse
                  ghost
                  className="public-criteria-collapse"
                  activeKey={openGroups}
                  onChange={(keys) => setOpenGroups(Array.isArray(keys) ? keys : [keys])}
                  items={collapseItems}
                />
              )}
            </section>

            {/* ƯU TIÊN 7: Thư viện ảnh thực tế 4 góc */}
            <section
              className="public-dpp-card"
              data-testid="public-four-angle-gallery"
              aria-label="Ảnh thực tế 4 góc thiết bị"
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
                <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  <Camera size={18} color="#0F766E" aria-hidden="true" />
                  <Typography.Title level={2} style={{ margin: 0, fontSize: 16 }}>
                    Ảnh thực tế 4 góc thiết bị
                  </Typography.Title>
                </div>
                <StatusPill tone="neutral">
                  <span className="tabular-nums">{passport.device_images?.length || 0} góc chụp</span>
                </StatusPill>
              </div>

              {!passport.device_images || passport.device_images.length === 0 ? (
                <Empty
                  image={Empty.PRESENTED_IMAGE_SIMPLE}
                  description="Chưa có ảnh hiện trạng được công bố."
                />
              ) : (
                <Image.PreviewGroup>
                  <div className="public-four-angle-grid">
                    {passport.device_images.map((img) => (
                      <PublicAngleTile key={img.image_type} image={img} />
                    ))}
                  </div>
                </Image.PreviewGroup>
              )}

              {passport.device_info.accessories_note || specsEntries.length > 0 ? (
                <div
                  style={{
                    borderTop: '1px solid var(--border-hairline)',
                    paddingTop: 12,
                    display: 'flex',
                    flexDirection: 'column',
                    gap: 8,
                  }}
                >
                  {passport.device_info.accessories_note ? (
                    <div style={{ fontSize: 13, color: '#334155', overflowWrap: 'anywhere' }}>
                      <strong style={{ color: 'var(--text-primary)' }}>Phụ kiện kèm theo: </strong>
                      {passport.device_info.accessories_note}
                    </div>
                  ) : null}
                  {specsEntries.length > 0 ? (
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                      {specsEntries.map((spec) => (
                        <StatusPill key={spec.key} tone="neutral">
                          {spec.label}: {spec.value}
                        </StatusPill>
                      ))}
                    </div>
                  ) : null}
                </div>
              ) : null}
            </section>
          </>
        ) : null}

        {showDevSwitcher ? (
          <div
            style={{
              backgroundColor: '#FFFFFF',
              border: '1px solid var(--border-strong)',
              borderRadius: 12,
              padding: '8px 10px',
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'center',
              gap: 6,
            }}
          >
            <span style={{ fontSize: 11.5, fontWeight: 600, color: '#475569' }}>
              Kiểm thử dữ liệu biên công khai:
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

        <footer
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            gap: 12,
            flexWrap: 'wrap',
            paddingTop: 6,
            fontSize: 13,
            color: '#475569',
          }}
        >
          <span>Hệ thống Kiểm định &amp; Truy xuất Thiết bị</span>
          <Link
            to="/login"
            className="app-touch-target"
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: 6,
              color: '#0F766E',
              fontWeight: 600,
              textDecoration: 'none',
            }}
          >
            <span>Đăng nhập nhân sự</span>
            <ArrowRight size={14} aria-hidden="true" />
          </Link>
        </footer>
      </main>
    </div>
  );
}
