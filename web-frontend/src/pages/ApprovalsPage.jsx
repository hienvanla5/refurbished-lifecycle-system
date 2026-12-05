import {
  Alert,
  Button,
  Empty,
  Input,
  Pagination,
  Segmented,
  Skeleton,
  Tag,
  Typography,
} from 'antd';
import {
  ArrowRight,
  CheckCircle2,
  PackageSearch,
  RefreshCw,
  Search,
  ShieldCheck,
} from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';

import { devicesApi } from '../api/devicesApi';
import { inspectionsApi } from '../api/inspectionsApi';
import { Gate3ApprovePartsPanel } from '../components/approvals/Gate3ApprovePartsPanel';
import { InspectionCriteriaList } from '../components/approvals/InspectionCriteriaList';
import {
  APPROVALS_DEV_QUEUE_LOCKED,
  APPROVALS_DEV_QUEUE_REFURBISHING,
  APPROVALS_DEV_QUEUE_WAITING,
  APPROVALS_DEV_RECORDS_BY_DEVICE_ID,
  WORST_CASE_COMPATIBLE_PARTS,
} from '../components/approvals/approvalsDevFixtures';
import { LinkButton } from '../components/common/LinkButton';
import {
  DEVICE_STATUS_META,
  OVERALL_GRADE_META,
  formatDateTimeVi,
  formatVnd,
  humanizeApiMessage,
} from '../constants/deviceMeta';
import { useAuth } from '../context/authContextStore';

const QUEUE_STATUS_PILLS = [
  { key: 'WAITING_APPROVAL', label: 'Chờ duyệt xuất kho' },
  { key: 'REFURBISHING', label: 'Đang thay linh kiện' },
  { key: 'LOCKED', label: 'Đã khóa hồ sơ' },
];

const DEV_BREAKUI_OPTIONS = [
  { label: 'Dữ liệu thật', value: 'live' },
  { label: 'Đủ 25 mục & biên dài', value: 'worst' },
  { label: 'Linh kiện hết hàng', value: 'outofstock' },
  { label: 'Chờ thợ thay xong', value: 'refurbishing' },
  { label: 'Đã thay chờ khóa', value: 'refurbishing_ready' },
  { label: 'Không cần thay', value: 'directlock' },
  { label: 'Hàng đợi trống', value: 'empty' },
  { label: 'Một hồ sơ', value: 'one' },
];

function QueueSummaryMetric({ label, value, highlighted = false }) {
  return (
    <div
      style={{
        border: highlighted ? '1px solid #99F6E4' : '1px solid var(--border-hairline)',
        backgroundColor: highlighted ? '#F0FDFA' : '#F8FAFC',
        borderRadius: 10,
        padding: '10px 12px',
        display: 'flex',
        flexDirection: 'column',
        gap: 3,
        minWidth: 0,
      }}
    >
      <span
        style={{
          fontSize: 12,
          fontWeight: 500,
          color: highlighted ? '#115E59' : 'var(--text-secondary)',
        }}
      >
        {label}
      </span>
      <strong
        className="tabular-nums"
        style={{
          fontSize: 15.5,
          color: highlighted ? '#0F766E' : 'var(--text-primary)',
          overflowWrap: 'anywhere',
        }}
      >
        {value}
      </strong>
    </div>
  );
}

export function ApprovalsPage() {
  const { user } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();

  const rawDataParam = import.meta.env.DEV ? searchParams.get('data') || 'live' : 'live';
  const devDataMode = [
    'live',
    'worst',
    'outofstock',
    'refurbishing',
    'refurbishing_ready',
    'directlock',
    'empty',
    'one',
  ].includes(rawDataParam)
    ? rawDataParam
    : 'live';
  const showDevSwitcher = import.meta.env.DEV && searchParams.get('dev') === '1';

  const statusParam = searchParams.get('status') || '';
  const activeStatus = QUEUE_STATUS_PILLS.some((p) => p.key === statusParam)
    ? statusParam
    : devDataMode === 'refurbishing' || devDataMode === 'refurbishing_ready'
      ? 'REFURBISHING'
      : 'WAITING_APPROVAL';
  const urlSearch = searchParams.get('q') || '';
  const urlDeviceId = searchParams.get('deviceId') || '';
  const pageParam = Math.max(1, Number(searchParams.get('page') || 1) || 1);
  const pageSizeParam = 10;

  const [searchInput, setSearchInput] = useState(urlSearch);
  const [queueState, setQueueState] = useState({
    loading: true,
    items: [],
    total: 0,
    error: null,
  });
  const [detailState, setDetailState] = useState({
    deviceId: null,
    loading: false,
    device: null,
    inspection: null,
    error: null,
  });

  // Trạng thái mô phỏng dev khi thao tác duyệt xuất kho / khóa phiếu với fixture break-ui
  const [devApprovedMap, setDevApprovedMap] = useState({});
  const [devLockedMap, setDevLockedMap] = useState({});

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setSearchInput(urlSearch);
    }, 0);
    return () => window.clearTimeout(timer);
  }, [urlSearch]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDevApprovedMap({});
      setDevLockedMap({});
    }, 0);
    return () => window.clearTimeout(timer);
  }, [devDataMode]);

  const updateQueryParams = useCallback(
    (patch) => {
      const next = new URLSearchParams(searchParams);
      for (const [key, val] of Object.entries(patch)) {
        if (val === null || val === undefined || val === '' || val === false) {
          next.delete(key);
        } else {
          next.set(key, String(val));
        }
      }
      setSearchParams(next, { replace: true });
    },
    [searchParams, setSearchParams],
  );

  const fetchQueue = useCallback(async () => {
    if (devDataMode !== 'live') {
      return;
    }
    setQueueState((prev) => ({ ...prev, loading: true, error: null }));
    try {
      const res = await devicesApi.listDevices(
        {
          status: activeStatus,
          search: urlSearch || undefined,
          page: pageParam,
          pageSize: pageSizeParam,
        },
        { skipGlobalErrorHandler: true },
      );
      setQueueState({
        loading: false,
        items: Array.isArray(res.data?.items) ? res.data.items : [],
        total: Number(res.data?.total ?? 0),
        error: null,
      });
    } catch (err) {
      setQueueState((prev) => ({
        loading: false,
        items: prev.items,
        total: prev.total,
        error:
          humanizeApiMessage(err.message) ||
          'Chưa tải được danh sách thiết bị chờ duyệt xuất kho.',
      }));
    }
  }, [activeStatus, devDataMode, pageParam, urlSearch]);

  useEffect(() => {
    if (devDataMode !== 'live') {
      return undefined;
    }
    const timer = window.setTimeout(() => {
      fetchQueue();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [devDataMode, fetchQueue]);

  // Danh sách hiển thị theo chế độ live hoặc dev fixture
  const displayedQueue = useMemo(() => {
    if (devDataMode === 'empty') {
      return { items: [], total: 0 };
    }
    if (devDataMode === 'live') {
      return { items: queueState.items, total: queueState.total };
    }

    const baseAll = [
      ...APPROVALS_DEV_QUEUE_WAITING,
      ...APPROVALS_DEV_QUEUE_REFURBISHING,
      ...APPROVALS_DEV_QUEUE_LOCKED,
    ].map((item) => {
      if (devLockedMap[item.device_id]) {
        return { ...item, status: 'LOCKED' };
      }
      if (devApprovedMap[item.device_id]) {
        return { ...item, status: 'REFURBISHING' };
      }
      return item;
    });

    const scopedBase =
      devDataMode === 'one'
        ? baseAll.slice(0, 1)
        : devDataMode === 'outofstock'
          ? [APPROVALS_DEV_QUEUE_WAITING[1], ...baseAll.filter((d) => d.device_id !== 'dev-app-out-02')]
          : devDataMode === 'directlock'
            ? [APPROVALS_DEV_QUEUE_WAITING[2], ...baseAll.filter((d) => d.device_id !== 'dev-app-direct-03')]
            : baseAll;

    const kw = urlSearch.trim().toLowerCase();
    const filtered = scopedBase.filter((item) => {
      if (item.status !== activeStatus) {
        return false;
      }
      if (!kw) {
        return true;
      }
      return [
        item.receipt_code,
        item.imei_1,
        item.imei_2,
        item.serial_number,
        item.device_model?.model_name,
      ]
        .filter(Boolean)
        .some((v) => String(v).toLowerCase().includes(kw));
    });

    return { items: filtered, total: filtered.length };
  }, [activeStatus, devApprovedMap, devDataMode, devLockedMap, queueState.items, queueState.total, urlSearch]);

  const selectedDeviceId = useMemo(() => {
    if (urlDeviceId) {
      return urlDeviceId;
    }
    if (devDataMode === 'outofstock' && activeStatus === 'WAITING_APPROVAL') {
      return 'dev-app-out-02';
    }
    if (devDataMode === 'directlock' && activeStatus === 'WAITING_APPROVAL') {
      return 'dev-app-direct-03';
    }
    if (devDataMode === 'refurbishing_ready' && activeStatus === 'REFURBISHING') {
      return 'dev-app-ref-ready-06';
    }
    return displayedQueue.items[0]?.device_id || '';
  }, [activeStatus, devDataMode, displayedQueue.items, urlDeviceId]);

  const fetchSelectedInspection = useCallback(async () => {
    if (devDataMode !== 'live' || !selectedDeviceId) {
      return;
    }
    setDetailState((prev) => ({
      deviceId: selectedDeviceId,
      loading: true,
      device: prev.deviceId === selectedDeviceId ? prev.device : null,
      inspection: prev.deviceId === selectedDeviceId ? prev.inspection : null,
      error: null,
    }));
    try {
      const devRes = await devicesApi.getDeviceDetail(selectedDeviceId, {
        skipGlobalErrorHandler: true,
      });
      const devData = devRes.data || null;
      const recordId = devData?.latest_inspection?.record_id;
      let inspData = null;
      if (recordId) {
        const inspRes = await inspectionsApi.getInspectionDetail(recordId, {
          skipGlobalErrorHandler: true,
        });
        inspData = inspRes.data || null;
      }
      setDetailState({
        deviceId: selectedDeviceId,
        loading: false,
        device: devData,
        inspection: inspData,
        error: null,
      });
    } catch (err) {
      setDetailState((prev) => ({
        deviceId: selectedDeviceId,
        loading: false,
        device: prev.deviceId === selectedDeviceId ? prev.device : null,
        inspection: prev.deviceId === selectedDeviceId ? prev.inspection : null,
        error:
          humanizeApiMessage(err.message) ||
          'Chưa tải được chi tiết phiếu kiểm định của thiết bị.',
      }));
    }
  }, [devDataMode, selectedDeviceId]);

  useEffect(() => {
    if (devDataMode !== 'live' || !selectedDeviceId) {
      return undefined;
    }
    const timer = window.setTimeout(() => {
      fetchSelectedInspection();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [devDataMode, fetchSelectedInspection, selectedDeviceId]);

  const activeDetailBundle = useMemo(() => {
    if (!selectedDeviceId) {
      return { device: null, inspection: null };
    }
    if (devDataMode !== 'live') {
      const base = APPROVALS_DEV_RECORDS_BY_DEVICE_ID[selectedDeviceId];
      if (!base) {
        return { device: null, inspection: null };
      }
      const approveResult = devApprovedMap[selectedDeviceId];
      const lockResult = devLockedMap[selectedDeviceId];
      const deviceAfterApprove = approveResult
        ? {
            ...base.device,
            status: 'REFURBISHING',
            replacements: approveResult.items || [],
          }
        : base.device;
      const inspAfterApprove = approveResult
        ? {
            ...base.inspection,
            device_status: 'REFURBISHING',
            total_replacements: approveResult.total_items_issued || 1,
            completed_replacements: 0,
            pending_replacements: approveResult.total_items_issued || 1,
            is_refurbish_completed: false,
            ready_for_lock: false,
          }
        : base.inspection;

      if (!lockResult) {
        return { device: deviceAfterApprove, inspection: inspAfterApprove };
      }
      return {
        device: {
          ...deviceAfterApprove,
          status: 'LOCKED',
          qr_code: lockResult.qr_code,
          latest_inspection: {
            ...deviceAfterApprove.latest_inspection,
            final_retail_price: lockResult.final_retail_price,
            is_locked: true,
            locked_at: lockResult.locked_at,
          },
        },
        inspection: {
          ...inspAfterApprove,
          device_status: 'LOCKED',
          final_retail_price: lockResult.final_retail_price,
          is_locked: true,
          locked_at: lockResult.locked_at,
          approved_by: lockResult.approved_by,
          approved_by_name: lockResult.approved_by_name,
          ready_for_lock: false,
        },
      };
    }

    if (detailState.deviceId !== selectedDeviceId) {
      return { device: null, inspection: null };
    }
    return {
      device: detailState.device,
      inspection: detailState.inspection,
    };
  }, [detailState.device, detailState.deviceId, detailState.inspection, devApprovedMap, devDataMode, devLockedMap, selectedDeviceId]);

  const activeDevice = activeDetailBundle.device;
  const activeInspection = activeDetailBundle.inspection;
  const activeStatusMeta = activeDevice
    ? DEVICE_STATUS_META[activeDevice.status] || { label: activeDevice.status, tagColor: 'default' }
    : null;
  const activeGradeMeta = activeInspection?.overall_grade
    ? OVERALL_GRADE_META[activeInspection.overall_grade] || {
        label: activeInspection.overall_grade,
        tagColor: 'default',
      }
    : null;

  const devCompatibleParts = useMemo(() => {
    if (devDataMode === 'live') {
      return [];
    }
    if (!activeDevice?.device_id) {
      return WORST_CASE_COMPATIBLE_PARTS;
    }
    return WORST_CASE_COMPATIBLE_PARTS;
  }, [activeDevice?.device_id, devDataMode]);

  const handleApplySearch = (val) => {
    const cleaned = String(val ?? '').replace(/[\r\n]+/g, '').trim();
    updateQueryParams({ q: cleaned || null, page: 1, deviceId: null });
  };

  const handleSelectStatusPill = (nextStatus) => {
    updateQueryParams({
      status: nextStatus === 'WAITING_APPROVAL' ? null : nextStatus,
      deviceId: null,
      page: 1,
    });
  };

  const handleRefreshAll = async () => {
    await fetchQueue();
    await fetchSelectedInspection();
  };

  const handleApproveSuccess = async (approvePayload) => {
    if (devDataMode !== 'live') {
      if (selectedDeviceId) {
        setDevApprovedMap((prev) => ({ ...prev, [selectedDeviceId]: approvePayload }));
      }
      return;
    }
    await Promise.all([fetchQueue(), fetchSelectedInspection()]);
  };

  const handleLockSuccess = async (lockPayload) => {
    if (devDataMode !== 'live') {
      if (selectedDeviceId) {
        setDevLockedMap((prev) => ({ ...prev, [selectedDeviceId]: lockPayload }));
      }
      return;
    }
    await Promise.all([fetchQueue(), fetchSelectedInspection()]);
  };

  const detailLinkSuffix = showDevSwitcher
    ? `?dev=1${devDataMode !== 'live' ? `&data=${encodeURIComponent(devDataMode)}` : ''}`
    : '';

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      <div
        style={{
          display: 'flex',
          flexWrap: 'wrap',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 12,
        }}
      >
        <div style={{ minWidth: 0, flex: '1 1 260px' }}>
          <Typography.Title level={2} style={{ margin: '0 0 4px', fontSize: 22, lineHeight: 1.3 }}>
            Duyệt kho &amp; Chi tiết kiểm định
          </Typography.Title>
          <Typography.Text style={{ color: 'var(--text-secondary)', fontSize: 14 }}>
            Đối chiếu đủ 25 hạng mục phần cứng, ảnh minh chứng lỗi và duyệt xuất linh kiện thay thế từ kho.
          </Typography.Text>
        </div>

        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
          {devDataMode === 'live' ? (
            <Button
              icon={<RefreshCw size={14} />}
              loading={queueState.loading || detailState.loading}
              onClick={handleRefreshAll}
              className="app-touch-target"
            >
              Làm mới dữ liệu
            </Button>
          ) : null}
          <LinkButton to="/admin/parts" className="app-touch-target">
            Mở Kho linh kiện
          </LinkButton>
        </div>
      </div>

      <section
        aria-label="Bộ lọc hàng đợi duyệt xuất kho"
        style={{
          backgroundColor: '#FFFFFF',
          border: '1px solid var(--border-hairline)',
          borderRadius: 12,
          padding: 16,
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
            gap: 10,
          }}
        >
          <div className="device-status-pills" role="group" aria-label="Lọc trạng thái hồ sơ">
            {QUEUE_STATUS_PILLS.map((pill) => {
              const active = activeStatus === pill.key;
              return (
                <button
                  key={pill.key}
                  type="button"
                  className="device-filter-pill"
                  aria-pressed={active}
                  onClick={() => handleSelectStatusPill(pill.key)}
                >
                  {pill.label}
                </button>
              );
            })}
          </div>

          <div style={{ display: 'flex', gap: 8, flex: '1 1 220px', maxWidth: '100%', minWidth: 0 }}>
            <Input
              allowClear
              prefix={<Search size={14} color="#64748B" />}
              value={searchInput}
              onChange={(e) => {
                const next = e.target.value;
                setSearchInput(next);
                if (!next && urlSearch) {
                  handleApplySearch('');
                }
              }}
              onPressEnter={(e) => handleApplySearch(e.currentTarget.value)}
              placeholder="Tìm mã phiếu REC-..., IMEI hoặc Serial..."
            />
            <Button onClick={() => handleApplySearch(searchInput)}>Tìm</Button>
          </div>
        </div>
      </section>

      {devDataMode === 'live' && queueState.error ? (
        <Alert
          type="error"
          showIcon
          title="Chưa tải được danh sách thiết bị chờ duyệt"
          description={
            <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10 }}>
              <span>{queueState.error}</span>
              <Button size="small" onClick={fetchQueue}>
                Thử lại
              </Button>
            </div>
          }
        />
      ) : null}

      <div className="approvals-workspace-grid">
        <aside
          aria-label="Hàng đợi hồ sơ cần xử lý"
          style={{
            backgroundColor: '#FFFFFF',
            border: '1px solid var(--border-hairline)',
            borderRadius: 12,
            padding: 16,
            display: 'flex',
            flexDirection: 'column',
            gap: 12,
            minWidth: 0,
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
            <Typography.Title level={4} style={{ margin: 0, fontSize: 15.5 }}>
              Hồ sơ ({Number(displayedQueue.total || 0).toLocaleString('vi-VN')})
            </Typography.Title>
            <Tag color="default" style={{ margin: 0 }}>
              {DEVICE_STATUS_META[activeStatus]?.label || activeStatus}
            </Tag>
          </div>

          {devDataMode === 'live' && queueState.loading && displayedQueue.items.length === 0 ? (
            <Skeleton active paragraph={{ rows: 6 }} />
          ) : displayedQueue.items.length === 0 ? (
            <Empty
              image={Empty.PRESENTED_IMAGE_SIMPLE}
              description={
                activeStatus === 'WAITING_APPROVAL'
                  ? 'Hiện chưa có thiết bị nào đang chờ duyệt xuất kho.'
                  : 'Không có thiết bị nào trong mục trạng thái này.'
              }
            >
              <LinkButton to="/admin/devices" type="primary" size="small">
                Xem tất cả thiết bị
              </LinkButton>
            </Empty>
          ) : (
            <>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                {displayedQueue.items.map((item) => {
                  const isSelected = item.device_id === selectedDeviceId;
                  const itemStatusMeta = DEVICE_STATUS_META[item.status] || {
                    label: item.status,
                    tagColor: 'default',
                  };
                  const itemGradeMeta = item.latest_grade
                    ? OVERALL_GRADE_META[item.latest_grade] || {
                        label: item.latest_grade,
                        tagColor: 'default',
                      }
                    : null;

                  return (
                    <button
                      key={item.device_id}
                      type="button"
                      className="interactive-surface"
                      aria-pressed={isSelected}
                      data-testid={`queue-item-${item.receipt_code}`}
                      onClick={() => updateQueryParams({ deviceId: item.device_id })}
                      style={{
                        textAlign: 'left',
                        width: '100%',
                        padding: '12px 14px',
                        borderRadius: 10,
                        border: isSelected
                          ? '1.5px solid #0F766E'
                          : '1px solid var(--border-hairline)',
                        backgroundColor: isSelected ? '#F0FDFA' : '#FFFFFF',
                        display: 'flex',
                        flexDirection: 'column',
                        gap: 6,
                        cursor: 'pointer',
                        fontFamily: 'var(--font-sans)',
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
                        <span className="mono-nowrap" style={{ fontSize: 13, fontWeight: 700, color: '#0F766E' }}>
                          {item.receipt_code}
                        </span>
                        {itemGradeMeta ? (
                          <Tag color={itemGradeMeta.tagColor} style={{ margin: 0, whiteSpace: 'nowrap' }}>
                            <span className="tabular-nums">
                              {itemGradeMeta.label} · {item.latest_score ?? '—'}/100
                            </span>
                          </Tag>
                        ) : null}
                      </div>

                      <div
                        style={{
                          fontWeight: 600,
                          fontSize: 13.5,
                          color: 'var(--text-primary)',
                          overflowWrap: 'anywhere',
                          lineHeight: 1.35,
                        }}
                      >
                        {item.device_model?.brand} {item.device_model?.model_name} (
                        {item.device_model?.storage_capacity})
                      </div>

                      <div
                        style={{
                          display: 'flex',
                          flexWrap: 'wrap',
                          alignItems: 'center',
                          justifyContent: 'space-between',
                          gap: 6,
                          fontSize: 12,
                          color: 'var(--text-secondary)',
                        }}
                      >
                        <span className="mono-nowrap">IMEI: {item.imei_1}</span>
                        <Tag color={itemStatusMeta.tagColor} style={{ margin: 0 }}>
                          {itemStatusMeta.label}
                        </Tag>
                      </div>
                    </button>
                  );
                })}
              </div>

              {displayedQueue.total > pageSizeParam ? (
                <div style={{ display: 'flex', justifyContent: 'center', paddingTop: 4 }}>
                  <Pagination
                    size="small"
                    current={pageParam}
                    pageSize={pageSizeParam}
                    total={displayedQueue.total}
                    showSizeChanger={false}
                    onChange={(nextPage) => updateQueryParams({ page: nextPage, deviceId: null })}
                  />
                </div>
              ) : null}
            </>
          )}
        </aside>

        <div style={{ display: 'flex', flexDirection: 'column', gap: 18, minWidth: 0 }}>
          {!selectedDeviceId ? (
            <div
              style={{
                backgroundColor: '#FFFFFF',
                border: '1px solid var(--border-hairline)',
                borderRadius: 12,
                padding: 36,
              }}
            >
              <Empty
                image={Empty.PRESENTED_IMAGE_SIMPLE}
                description="Chọn một thiết bị ở danh sách bên cạnh để xem chi tiết 25 hạng mục kiểm định và duyệt xuất kho."
              />
            </div>
          ) : devDataMode === 'live' && detailState.loading && !activeDevice ? (
            <div
              style={{
                backgroundColor: '#FFFFFF',
                border: '1px solid var(--border-hairline)',
                borderRadius: 12,
                padding: 20,
              }}
            >
              <Skeleton active paragraph={{ rows: 10 }} />
            </div>
          ) : devDataMode === 'live' && detailState.error && !activeDevice ? (
            <Alert
              type="error"
              showIcon
              title="Chưa tải được phiếu kiểm định"
              description={
                <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10 }}>
                  <span>{detailState.error}</span>
                  <Button size="small" onClick={fetchSelectedInspection}>
                    Thử lại
                  </Button>
                </div>
              }
            />
          ) : activeDevice ? (
            <>
              <section
                aria-label="Tóm tắt thiết bị đang xét duyệt"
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
                    alignItems: 'flex-start',
                    justifyContent: 'space-between',
                    gap: 12,
                  }}
                >
                  <div style={{ minWidth: 0, flex: '1 1 260px' }}>
                    <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 8 }}>
                      <span className="mono-nowrap" style={{ fontSize: 13.5, fontWeight: 700, color: '#0F766E' }}>
                        {activeDevice.receipt_code}
                      </span>
                      {activeStatusMeta ? (
                        <Tag color={activeStatusMeta.tagColor} style={{ margin: 0, fontWeight: 600 }}>
                          {activeStatusMeta.label}
                        </Tag>
                      ) : null}
                      {activeGradeMeta && activeInspection ? (
                        <Tag color={activeGradeMeta.tagColor} style={{ margin: 0, fontWeight: 600 }}>
                          <span className="tabular-nums">
                            {activeGradeMeta.label} · {activeInspection.overall_score}/100
                          </span>
                        </Tag>
                      ) : null}
                    </div>

                    <Typography.Title
                      level={3}
                      style={{ margin: '6px 0 4px', fontSize: 19, lineHeight: 1.35, overflowWrap: 'anywhere' }}
                    >
                      {activeDevice.device_model?.brand} {activeDevice.device_model?.model_name} (
                      {activeDevice.device_model?.storage_capacity})
                    </Typography.Title>

                    <Typography.Text style={{ fontSize: 13, color: 'var(--text-secondary)' }}>
                      IMEI 1: <span className="mono-nowrap">{activeDevice.imei_1}</span>
                      {activeInspection?.technician_name
                        ? ` · Kiểm định bởi ${activeInspection.technician_name}`
                        : ''}
                      {activeInspection?.created_at
                        ? ` lúc ${formatDateTimeVi(activeInspection.created_at)}`
                        : ''}
                    </Typography.Text>
                  </div>

                  <LinkButton
                    to={`/admin/devices/${activeDevice.device_id}${detailLinkSuffix}`}
                    icon={<ArrowRight size={14} />}
                    iconPlacement="end"
                    className="app-touch-target"
                  >
                    Hồ sơ thiết bị
                  </LinkButton>
                </div>

                {activeInspection ? (
                  <div className="approvals-summary-grid">
                    <QueueSummaryMetric
                      label="Giá thu mua đã thỏa thuận"
                      value={formatVnd(activeInspection.suggested_price)}
                      highlighted
                    />
                    <QueueSummaryMetric
                      label="Chi phí linh kiện dự kiến"
                      value={formatVnd(activeInspection.total_replacement_cost)}
                    />
                    <QueueSummaryMetric
                      label="Điểm & Bảo hành dự kiến"
                      value={`${activeInspection.overall_score}/100 · ${
                        activeInspection.recommended_warranty_months
                          ? `BH ${activeInspection.recommended_warranty_months} tháng`
                          : 'Không đạt'
                      }`}
                    />
                  </div>
                ) : (
                  <Alert
                    type="info"
                    showIcon
                    icon={<PackageSearch size={16} />}
                    title="Thiết bị chưa có phiếu kiểm định"
                    description="Hồ sơ này chưa được kỹ thuật viên hoàn tất chấm điểm 25 hạng mục."
                  />
                )}

                {activeInspection?.seller_agreed === true ? (
                  <div
                    style={{
                      display: 'inline-flex',
                      alignItems: 'center',
                      gap: 6,
                      fontSize: 13,
                      color: '#15803D',
                      fontWeight: 500,
                    }}
                  >
                    <CheckCircle2 size={15} aria-hidden="true" />
                    <span>Người bán đã xác nhận đồng ý giá thu mua tại quầy.</span>
                  </div>
                ) : activeInspection?.is_locked ? (
                  <div
                    style={{
                      display: 'inline-flex',
                      alignItems: 'center',
                      gap: 6,
                      fontSize: 13,
                      color: '#0F766E',
                      fontWeight: 500,
                    }}
                  >
                    <ShieldCheck size={15} aria-hidden="true" />
                    <span>Hồ sơ kiểm định đã được khóa cố định và niêm phong.</span>
                  </div>
                ) : null}
              </section>

              {activeInspection ? (
                <>
                  <Gate3ApprovePartsPanel
                    device={activeDevice}
                    inspection={activeInspection}
                    userRole={user?.role}
                    devMode={devDataMode}
                    mockCompatibleParts={devCompatibleParts}
                    onApproveSuccess={handleApproveSuccess}
                    onLockSuccess={handleLockSuccess}
                    onReloadRequest={fetchSelectedInspection}
                  />

                  <InspectionCriteriaList
                    details={activeInspection.details || []}
                    loading={devDataMode === 'live' && detailState.loading}
                  />
                </>
              ) : null}
            </>
          ) : null}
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
