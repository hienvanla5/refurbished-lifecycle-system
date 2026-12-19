import {
  Alert,
  App as AntApp,
  Button,
  Checkbox,
  Empty,
  Input,
  Pagination,
  Popover,
  Segmented,
  Skeleton,
  Table,
  Tooltip,
  Typography,
} from 'antd';
import {
  ChevronRight,
  Plus,
  Printer,
  QrCode,
  RefreshCw,
  ScanBarcode,
  SlidersHorizontal,
  Smartphone,
  Tablet,
  X,
} from 'lucide-react';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';

import { resolveMediaUrl } from '../api/client';
import { devicesApi } from '../api/devicesApi';
import { LinkButton } from '../components/common/LinkButton';
import { StatusBadge } from '../components/common/StatusBadge';
import { QrLabelModal } from '../components/devices/QrLabelModal';
import {
  DEVICE_STAGE_GROUPS,
  DEVICE_STATUS_META,
  DEVICE_STATUS_ORDER,
  OVERALL_GRADE_META,
  formatDateTimeVi,
  formatDeviceModelName,
  formatVnd,
  humanizeApiMessage,
  normalizeScannerValue,
} from '../constants/deviceMeta';
import { useDevFixtureModule } from '../hooks/useDevFixtureModule';
import { printBatchQrStickers } from '../utils/printQrStickers';

const loadDevicesDevFixtures = () =>
  import.meta.env.DEV
    ? import('../components/devices/devicesDevFixtures')
    : Promise.resolve(null);

const QR_ELIGIBLE_STATUSES = new Set(['LOCKED', 'READY_FOR_SALE', 'SOLD', 'IN_WARRANTY']);

const VISIBLE_COLUMNS_STORAGE_KEY = 'refurb_devices_visible_cols_v1';

const OPTIONAL_COLUMN_DEFS = [
  { key: 'identifiers', label: 'IMEI / Serial', defaultVisible: true },
  { key: 'grade', label: 'Hạng & Điểm', defaultVisible: true },
  { key: 'price', label: 'Giá bán / Đề xuất', defaultVisible: true },
  { key: 'seller', label: 'Người bán', defaultVisible: true },
  { key: 'created_at', label: 'Tiếp nhận lúc', defaultVisible: true },
];

const DEV_BREAKUI_OPTIONS = [
  { label: 'Dữ liệu thật', value: 'live' },
  { label: '9 trạng thái & biên dài', value: 'worst' },
  { label: 'Danh sách rỗng', value: 'empty' },
  { label: 'Đang tải', value: 'loading' },
  { label: 'Lỗi kết nối', value: 'error' },
];

function loadSavedVisibleColumns() {
  const defaults = Object.fromEntries(
    OPTIONAL_COLUMN_DEFS.map((col) => [col.key, col.defaultVisible]),
  );
  try {
    const raw = window.localStorage.getItem(VISIBLE_COLUMNS_STORAGE_KEY);
    if (!raw) {
      return defaults;
    }
    const parsed = JSON.parse(raw);
    if (parsed && typeof parsed === 'object') {
      return { ...defaults, ...parsed };
    }
  } catch {
    // Bỏ qua lỗi đọc localStorage ở chế độ ẩn danh
  }
  return defaults;
}

function getEffectivePriceInfo(record) {
  if (record.latest_final_retail_price !== null && record.latest_final_retail_price !== undefined) {
    return {
      amount: record.latest_final_retail_price,
      caption: 'Niêm yết',
      strong: true,
    };
  }
  if (record.latest_suggested_price !== null && record.latest_suggested_price !== undefined) {
    return {
      amount: record.latest_suggested_price,
      caption: 'Đề xuất thu',
      strong: false,
    };
  }
  if (record.device_model?.base_market_price !== undefined) {
    return {
      amount: record.device_model.base_market_price,
      caption: 'Tham khảo',
      strong: false,
      muted: true,
    };
  }
  return null;
}

function formatDateAndTimeParts(isoValue) {
  if (!isoValue) {
    return { dateText: '—', timeText: '' };
  }
  const parsed = new Date(isoValue);
  if (Number.isNaN(parsed.getTime())) {
    return { dateText: formatDateTimeVi(isoValue), timeText: '' };
  }
  const d = String(parsed.getDate()).padStart(2, '0');
  const m = String(parsed.getMonth() + 1).padStart(2, '0');
  const y = String(parsed.getFullYear()).slice(-2);
  const hh = String(parsed.getHours()).padStart(2, '0');
  const mm = String(parsed.getMinutes()).padStart(2, '0');
  return { dateText: `${d}/${m}/${y}`, timeText: `${hh}:${mm}` };
}

function DeviceThumb({ url, deviceType }) {
  const [failed, setFailed] = useState(false);
  const resolved = resolveMediaUrl(url);

  if (!resolved || failed) {
    return (
      <div
        style={{
          width: 36,
          height: 36,
          borderRadius: 8,
          backgroundColor: 'var(--surface-subtle)',
          border: '1px solid var(--border-hairline)',
          display: 'grid',
          placeItems: 'center',
          color: '#64748B',
          flexShrink: 0,
        }}
        aria-hidden="true"
      >
        {deviceType === 'TABLET_SIM' ? <Tablet size={16} /> : <Smartphone size={16} />}
      </div>
    );
  }

  return (
    <img
      src={resolved}
      alt="Ảnh đại diện thiết bị"
      width={36}
      height={36}
      onError={() => setFailed(true)}
      style={{
        width: 36,
        height: 36,
        borderRadius: 8,
        objectFit: 'cover',
        border: '1px solid var(--border-hairline)',
        backgroundColor: 'var(--surface-subtle)',
        flexShrink: 0,
      }}
    />
  );
}

export function DevicesPage() {
  const { message } = AntApp.useApp();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const searchInputRef = useRef(null);

  const devDataMode = import.meta.env.DEV ? searchParams.get('data') || 'live' : 'live';
  const showDevSwitcher = import.meta.env.DEV && searchParams.get('dev') === '1';
  const devicesDevFixtures = useDevFixtureModule(
    devDataMode === 'worst',
    loadDevicesDevFixtures,
  );

  const statusParam = searchParams.get('status') || '';
  const activeStatus = DEVICE_STATUS_ORDER.includes(statusParam) ? statusParam : '';
  const stageParam = searchParams.get('stage') || '';
  const validStageKeys = DEVICE_STAGE_GROUPS.map((g) => g.key);
  const activeStage = validStageKeys.includes(stageParam)
    ? stageParam
    : activeStatus
      ? DEVICE_STATUS_META[activeStatus]?.stage || 'ALL'
      : 'ALL';

  const urlSearch = searchParams.get('q') || '';
  const queueOnly = searchParams.get('queue') === '1';
  const sortByParam = ['created_at', 'latest_score', 'price', 'status'].includes(
    searchParams.get('sortBy'),
  )
    ? searchParams.get('sortBy')
    : 'created_at';
  const sortDirParam = searchParams.get('sortDir') === 'asc' ? 'asc' : 'desc';

  const pageParam = Math.max(1, Number(searchParams.get('page') || 1) || 1);
  const pageSizeParam = [25, 50, 100].includes(Number(searchParams.get('pageSize')))
    ? Number(searchParams.get('pageSize'))
    : 25;

  const [searchInput, setSearchInput] = useState(urlSearch);
  const [visibleCols, setVisibleCols] = useState(loadSavedVisibleColumns);
  const [selectedRowKeys, setSelectedRowKeys] = useState([]);
  const [batchPrinting, setBatchPrinting] = useState(false);
  const [qrModalDevice, setQrModalDevice] = useState(null);
  const [listState, setListState] = useState({
    loading: true,
    items: [],
    total: 0,
    allTotal: 0,
    statusCounts: {},
    error: null,
  });

  useEffect(() => {
    setSearchInput(urlSearch);
  }, [urlSearch]);

  // Hỗ trợ phím F2 để focus nhanh vào ô quét/tìm thiết bị bằng máy quét USB
  useEffect(() => {
    const handleKeyDown = (event) => {
      if (event.key === 'F2') {
        event.preventDefault();
        searchInputRef.current?.focus({ cursor: 'all' });
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, []);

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

  const activeStageMeta = useMemo(
    () => DEVICE_STAGE_GROUPS.find((g) => g.key === activeStage) || DEVICE_STAGE_GROUPS[0],
    [activeStage],
  );

  const fetchDevices = useCallback(async () => {
    setListState((prev) => ({ ...prev, loading: true, error: null }));
    try {
      const stageStatuses =
        !activeStatus && activeStage !== 'ALL' ? activeStageMeta.statuses : undefined;
      const res = await devicesApi.listDevices(
        {
          status: activeStatus || undefined,
          statuses: stageStatuses,
          search: urlSearch || undefined,
          readyForInspectionQueue: queueOnly || undefined,
          sortBy: sortByParam,
          sortDir: sortDirParam,
          page: pageParam,
          pageSize: pageSizeParam,
        },
        { skipGlobalErrorHandler: true },
      );
      setListState({
        loading: false,
        items: Array.isArray(res.data?.items) ? res.data.items : [],
        total: Number(res.data?.total ?? 0),
        allTotal: Number(res.data?.all_total ?? res.data?.total ?? 0),
        statusCounts:
          res.data?.status_counts && typeof res.data.status_counts === 'object'
            ? res.data.status_counts
            : {},
        error: null,
      });
    } catch (err) {
      setListState((prev) => ({
        loading: false,
        items: prev.items,
        total: prev.total,
        allTotal: prev.allTotal,
        statusCounts: prev.statusCounts,
        error: humanizeApiMessage(err.message) || 'Chưa tải được danh sách thiết bị.',
      }));
    }
  }, [
    activeStage,
    activeStageMeta.statuses,
    activeStatus,
    pageParam,
    pageSizeParam,
    queueOnly,
    sortByParam,
    sortDirParam,
    urlSearch,
  ]);

  useEffect(() => {
    if (devDataMode !== 'live') {
      return;
    }
    const timer = window.setTimeout(() => {
      fetchDevices();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [devDataMode, fetchDevices]);

  const displayedResult = useMemo(() => {
    if (devDataMode === 'empty' || devDataMode === 'loading' || devDataMode === 'error') {
      return { items: [], total: 0, allTotal: 0, statusCounts: {} };
    }
    if (devDataMode === 'worst') {
      const worstList = devicesDevFixtures?.WORST_CASE_DEVICE_LIST || [];
      const keyword = urlSearch.trim().toLowerCase();
      const searched = worstList.filter((item) => {
        if (!keyword) {
          return true;
        }
        return [
          item.imei_1,
          item.imei_2,
          item.serial_number,
          item.receipt_code,
          item.seller?.full_name,
        ]
          .filter(Boolean)
          .some((field) => String(field).toLowerCase().includes(keyword));
      });
      const counts = {};
      for (const st of DEVICE_STATUS_ORDER) {
        counts[st] = 0;
      }
      for (const item of searched) {
        counts[item.status] = (counts[item.status] || 0) + 1;
      }
      const filtered = searched.filter((item) => {
        if (activeStatus && item.status !== activeStatus) {
          return false;
        }
        if (
          !activeStatus &&
          activeStage !== 'ALL' &&
          !activeStageMeta.statuses.includes(item.status)
        ) {
          return false;
        }
        if (queueOnly && !item.ready_for_inspection_queue) {
          return false;
        }
        return true;
      });
      return {
        items: filtered,
        total: filtered.length,
        allTotal: searched.length,
        statusCounts: counts,
      };
    }
    return {
      items: listState.items,
      total: listState.total,
      allTotal: listState.allTotal,
      statusCounts: listState.statusCounts,
    };
  }, [
    activeStage,
    activeStageMeta.statuses,
    activeStatus,
    devDataMode,
    devicesDevFixtures,
    listState.allTotal,
    listState.items,
    listState.statusCounts,
    listState.total,
    queueOnly,
    urlSearch,
  ]);

  const getStageCount = useCallback(
    (stageGroup) => {
      if (stageGroup.key === 'ALL') {
        return Number(displayedResult.allTotal || 0);
      }
      return stageGroup.statuses.reduce(
        (sum, st) => sum + Number(displayedResult.statusCounts?.[st] || 0),
        0,
      );
    },
    [displayedResult.allTotal, displayedResult.statusCounts],
  );

  const handleApplySearch = (value) => {
    const cleaned = normalizeScannerValue(value);
    updateQueryParams({ q: cleaned || null, page: 1 });
  };

  const handleStageSelect = (stageKey) => {
    setSelectedRowKeys([]);
    updateQueryParams({
      stage: stageKey === 'ALL' ? null : stageKey,
      status: null,
      queue: stageKey !== 'ALL' && stageKey !== 'INSPECTION' ? null : queueOnly ? '1' : null,
      page: 1,
    });
  };

  const handleSubStatusSelect = (nextStatus) => {
    setSelectedRowKeys([]);
    updateQueryParams({
      status: nextStatus || null,
      queue: nextStatus && nextStatus !== 'PENDING_INSPECTION' ? null : queueOnly ? '1' : null,
      page: 1,
    });
  };

  const handleQueueToggle = (checked) => {
    setSelectedRowKeys([]);
    updateQueryParams({
      queue: checked ? '1' : null,
      stage: checked ? 'INSPECTION' : activeStage === 'ALL' ? null : activeStage,
      status: checked ? 'PENDING_INSPECTION' : null,
      page: 1,
    });
  };

  const handleClearFilters = () => {
    setSearchInput('');
    setSelectedRowKeys([]);
    updateQueryParams({
      stage: null,
      status: null,
      q: null,
      queue: null,
      sortBy: null,
      sortDir: null,
      page: null,
    });
  };

  const handleColumnToggle = (colKey, checked) => {
    setVisibleCols((prev) => {
      const next = { ...prev, [colKey]: checked };
      try {
        window.localStorage.setItem(VISIBLE_COLUMNS_STORAGE_KEY, JSON.stringify(next));
      } catch {
        // Bỏ qua lỗi lưu localStorage
      }
      return next;
    });
  };

  const handleTableChange = (pagination, _filters, sorter) => {
    const singleSorter = Array.isArray(sorter) ? sorter[0] : sorter;
    const nextPatch = {
      page: pagination.current,
      pageSize: pagination.pageSize,
    };
    if (singleSorter && singleSorter.columnKey && singleSorter.order) {
      nextPatch.sortBy = singleSorter.columnKey;
      nextPatch.sortDir = singleSorter.order === 'ascend' ? 'asc' : 'desc';
    } else if (singleSorter && !singleSorter.order) {
      nextPatch.sortBy = null;
      nextPatch.sortDir = null;
    }
    updateQueryParams(nextPatch);
  };

  const handleBatchPrintQr = async () => {
    if (selectedRowKeys.length === 0 || batchPrinting) {
      return;
    }
    setBatchPrinting(true);
    try {
      const responses = await Promise.all(
        selectedRowKeys.map((id) => devicesApi.getQrLabel(id)),
      );
      const labels = responses.map((r) => r.data).filter(Boolean);
      if (labels.length === 0) {
        message.warning('Không lấy được dữ liệu tem QR cho các thiết bị đã chọn.');
        return;
      }
      printBatchQrStickers(labels);
      message.success(
        `Đã dựng bản in cho ${labels.length} tem QR (chỉ đọc, không thay đổi trạng thái máy).`,
      );
    } catch (err) {
      message.error(
        humanizeApiMessage(err.message) ||
          'Chưa thể tải đầy đủ dữ liệu tem QR hàng loạt. Vui lòng thử lại.',
      );
    } finally {
      setBatchPrinting(false);
    }
  };

  const hasActiveFilters = Boolean(activeStatus || activeStage !== 'ALL' || urlSearch || queueOnly);
  const detailQuerySuffix = showDevSwitcher
    ? `?dev=1${devDataMode !== 'live' ? `&data=${encodeURIComponent(devDataMode)}` : ''}`
    : '';

  const getSortOrder = (key) => {
    if (sortByParam !== key) {
      return null;
    }
    return sortDirParam === 'asc' ? 'ascend' : 'descend';
  };

  const allColumns = [
    {
      title: 'Thiết bị & Mã phiếu',
      key: 'device',
      render: (_, record) => {
        const uploadedCount = Array.isArray(record.uploaded_required_image_types)
          ? record.uploaded_required_image_types.length
          : 0;
        return (
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, minWidth: 140 }}>
            <DeviceThumb
              url={record.thumbnail_url}
              deviceType={record.device_model?.device_type}
            />
            <div style={{ minWidth: 0, flex: 1 }}>
              <Link
                to={`/admin/devices/${record.device_id}${detailQuerySuffix}`}
                onClick={(e) => e.stopPropagation()}
                style={{
                  fontWeight: 600,
                  fontSize: 13,
                  color: 'var(--text-primary)',
                  display: 'block',
                  lineHeight: 1.35,
                  overflowWrap: 'anywhere',
                }}
              >
                {formatDeviceModelName(
                  record.device_model?.brand,
                  record.device_model?.model_name,
                )}{' '}
                ({record.device_model?.storage_capacity})
              </Link>
              <div
                style={{
                  display: 'flex',
                  flexWrap: 'wrap',
                  alignItems: 'center',
                  gap: '3px 6px',
                  marginTop: 2,
                  fontSize: 11.5,
                }}
              >
                <span className="mono-nowrap" style={{ color: '#0F766E', fontWeight: 600 }}>
                  {record.receipt_code}
                </span>
                {record.color ? (
                  <span style={{ color: 'var(--text-muted)' }}>· {record.color}</span>
                ) : null}
                {!record.has_required_images ? (
                  <StatusBadge
                    variant="waiting"
                    size="sm"
                    dot={false}
                    label={`Thiếu ảnh (${uploadedCount}/4)`}
                  />
                ) : null}
              </div>
            </div>
          </div>
        );
      },
    },
    {
      title: 'Trạng thái',
      dataIndex: 'status',
      key: 'status',
      sorter: true,
      sortOrder: getSortOrder('status'),
      render: (status) => <StatusBadge status={status} size="sm" />,
    },
    {
      title: 'IMEI / Serial',
      key: 'identifiers',
      optional: true,
      render: (_, record) => (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
          <span className="mono-nowrap" style={{ fontSize: 12, fontWeight: 600 }}>
            {record.imei_1}
          </span>
          {record.serial_number ? (
            <span className="mono-nowrap" style={{ fontSize: 11, color: 'var(--text-muted)' }}>
              {record.serial_number}
            </span>
          ) : null}
        </div>
      ),
    },
    {
      title: 'Hạng & Điểm',
      key: 'latest_score',
      optionalKey: 'grade',
      optional: true,
      sorter: true,
      sortOrder: getSortOrder('latest_score'),
      render: (_, record) => {
        if (!record.latest_grade) {
          return (
            <span style={{ fontSize: 12, color: 'var(--text-muted)', whiteSpace: 'nowrap' }}>
              Chưa kiểm
            </span>
          );
        }
        const gradeMeta = OVERALL_GRADE_META[record.latest_grade] || {
          label: record.latest_grade,
        };
        const repCount = Number(record.replacement_count || 0);
        const subNote =
          repCount > 0
            ? `Đã thay ${repCount} LK`
            : record.latest_grade === 'A'
              ? 'Nguyên bản'
              : null;

        return (
          <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-start', gap: 2 }}>
            <StatusBadge
              grade={record.latest_grade}
              size="sm"
              label={
                record.latest_score !== null && record.latest_score !== undefined
                  ? `${gradeMeta.label} · ${record.latest_score}`
                  : gradeMeta.label
              }
            />
            {subNote ? (
              <Tooltip
                title={
                  repCount > 0
                    ? 'Thiết bị có thay linh kiện nên xếp tối đa Hạng B (bảo hành 6 tháng), kể cả khi đạt trên 90 điểm.'
                    : 'Thiết bị nguyên bản chưa thay thế linh kiện, đủ chuẩn Hạng A (bảo hành 12 tháng).'
                }
              >
                <span
                  style={{
                    fontSize: 11,
                    color: repCount > 0 ? '#0369A1' : 'var(--text-muted)',
                    fontWeight: repCount > 0 ? 500 : 400,
                    cursor: 'help',
                    whiteSpace: 'nowrap',
                  }}
                >
                  {subNote}
                </span>
              </Tooltip>
            ) : null}
          </div>
        );
      },
    },
    {
      title: 'Giá',
      key: 'price',
      optional: true,
      sorter: true,
      sortOrder: getSortOrder('price'),
      align: 'right',
      render: (_, record) => {
        const priceInfo = getEffectivePriceInfo(record);
        if (!priceInfo) {
          return <span style={{ color: 'var(--text-muted)' }}>—</span>;
        }
        return (
          <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-end', gap: 1 }}>
            <span
              className="tabular-nums"
              style={{
                fontSize: 12.5,
                fontWeight: priceInfo.strong ? 700 : 600,
                color: priceInfo.strong
                  ? '#0F766E'
                  : priceInfo.muted
                    ? 'var(--text-secondary)'
                    : 'var(--text-primary)',
                whiteSpace: 'nowrap',
              }}
            >
              {formatVnd(priceInfo.amount)}
            </span>
            <span style={{ fontSize: 10.5, color: 'var(--text-muted)', whiteSpace: 'nowrap' }}>
              {priceInfo.caption}
            </span>
          </div>
        );
      },
    },
    {
      title: 'Người bán',
      key: 'seller',
      optional: true,
      render: (_, record) => (
        <div style={{ maxWidth: 102 }}>
          <div
            style={{
              fontSize: 12.5,
              fontWeight: 500,
              color: 'var(--text-primary)',
              lineHeight: 1.35,
            }}
            className="safe-truncate"
            title={record.seller?.full_name}
          >
            {record.seller?.full_name || 'Chưa rõ'}
          </div>
          <div className="mono-nowrap" style={{ fontSize: 11, color: 'var(--text-muted)' }}>
            {record.seller?.masked_phone_number || '—'}
          </div>
        </div>
      ),
    },
    {
      title: 'Tiếp nhận',
      dataIndex: 'created_at',
      key: 'created_at',
      optional: true,
      sorter: true,
      sortOrder: getSortOrder('created_at'),
      render: (val) => {
        const { dateText, timeText } = formatDateAndTimeParts(val);
        return (
          <div
            className="tabular-nums"
            style={{ display: 'flex', flexDirection: 'column', gap: 1, whiteSpace: 'nowrap' }}
          >
            <span style={{ fontSize: 12, color: 'var(--text-primary)', fontWeight: 500 }}>
              {dateText}
            </span>
            {timeText ? (
              <span style={{ fontSize: 11, color: 'var(--text-muted)' }}>{timeText}</span>
            ) : null}
          </div>
        );
      },
    },
    {
      title: '',
      key: 'actions',
      width: 48,
      align: 'right',
      render: (_, record) => {
        const canPrintQr = QR_ELIGIBLE_STATUSES.has(record.status);
        const needsSticker = record.status === 'LOCKED';
        return (
          <div
            style={{ display: 'inline-flex', alignItems: 'center', justifyContent: 'flex-end', gap: 2 }}
          >
            {canPrintQr ? (
              <Tooltip
                title={needsSticker ? 'In & dán tem QR (chờ lên kệ)' : 'Xem / In lại tem QR'}
              >
                <Button
                  size="small"
                  type="text"
                  aria-label={`Mở tem QR cho ${record.receipt_code}`}
                  data-testid={`row-qr-btn-${record.receipt_code}`}
                  onClick={(e) => {
                    e.stopPropagation();
                    setQrModalDevice(record);
                  }}
                  style={{
                    position: 'relative',
                    width: 28,
                    height: 28,
                    padding: 0,
                    display: 'inline-flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    color: '#0F766E',
                  }}
                  icon={<QrCode size={15} />}
                >
                  {needsSticker ? (
                    <span
                      aria-hidden="true"
                      style={{
                        position: 'absolute',
                        top: 3,
                        right: 3,
                        width: 6,
                        height: 6,
                        borderRadius: '999px',
                        backgroundColor: '#D97706',
                      }}
                    />
                  ) : null}
                </Button>
              </Tooltip>
            ) : null}
            <ChevronRight size={15} color="#94A3B8" aria-hidden="true" />
          </div>
        );
      },
    },
  ];

  const columns = allColumns.filter((col) => {
    if (!col.optional) {
      return true;
    }
    const toggleKey = col.optionalKey || col.key;
    return visibleCols[toggleKey] !== false;
  });

  const isLoading =
    devDataMode === 'loading' ||
    (devDataMode === 'live' && listState.loading && displayedResult.items.length === 0);
  const effectiveError =
    devDataMode === 'error'
      ? 'Không kết nối được tới máy chủ API. Kiểm tra kết nối mạng rồi thử lại.'
      : devDataMode === 'live'
        ? listState.error
        : null;

  const columnPickerContent = (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8, minWidth: 180 }}>
      <div style={{ fontSize: 12, fontWeight: 600, color: 'var(--text-secondary)' }}>
        Hiển thị cột trên bảng
      </div>
      {OPTIONAL_COLUMN_DEFS.map((col) => (
        <Checkbox
          key={col.key}
          checked={visibleCols[col.key] !== false}
          onChange={(e) => handleColumnToggle(col.key, e.target.checked)}
        >
          {col.label}
        </Checkbox>
      ))}
    </div>
  );

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <div
        style={{
          display: 'flex',
          flexWrap: 'wrap',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 12,
        }}
      >
        <div style={{ minWidth: 0 }}>
          <Typography.Title level={2} style={{ margin: '0 0 2px', fontSize: 22, lineHeight: 1.3 }}>
            Danh sách thiết bị
          </Typography.Title>
          <Typography.Text style={{ color: 'var(--text-secondary)', fontSize: 13.5 }}>
            Bấm trực tiếp vào hàng để mở hồ sơ chi tiết hoặc chọn nhiều máy đã khóa để in tem QR hàng loạt.
          </Typography.Text>
        </div>

        <LinkButton
          to="/admin/intake"
          type="primary"
          icon={<Plus size={16} />}
          className="app-touch-target"
        >
          Tiếp nhận máy mới
        </LinkButton>
      </div>

      {/* Bộ lọc 2 tầng: 4 Tab giai đoạn có (n) -> sub-pills + thanh tìm kiếm */}
      <section
        aria-label="Bộ lọc và tìm kiếm thiết bị"
        style={{
          backgroundColor: '#FFFFFF',
          border: '1px solid var(--border-hairline)',
          borderRadius: 12,
          boxShadow: '0 1px 2px rgba(15, 23, 42, 0.04)',
          padding: '14px 16px',
          display: 'flex',
          flexDirection: 'column',
          gap: 12,
        }}
      >
        <div className="devices-stage-tabs" role="tablist" aria-label="Nhóm giai đoạn vòng đời">
          {DEVICE_STAGE_GROUPS.map((group) => {
            const selected = activeStage === group.key;
            const count = getStageCount(group);
            return (
              <button
                key={group.key}
                type="button"
                role="tab"
                aria-selected={selected}
                aria-pressed={selected}
                className="devices-stage-tab"
                data-testid={`stage-tab-${group.key}`}
                onClick={() => handleStageSelect(group.key)}
              >
                <span>{group.label}</span>
                <span className="stage-count-badge">{count}</span>
              </button>
            );
          })}
        </div>

        {activeStage !== 'ALL' ? (
          <div
            className="device-status-pills"
            role="group"
            aria-label={`Trạng thái chi tiết trong nhóm ${activeStageMeta.label}`}
          >
            <button
              type="button"
              className="device-filter-pill"
              aria-pressed={!activeStatus}
              style={{ minHeight: 32, padding: '4px 11px', fontSize: 12.5 }}
              onClick={() => handleSubStatusSelect('')}
            >
              Tất cả {activeStageMeta.label.toLowerCase()} ({getStageCount(activeStageMeta)})
            </button>
            {activeStageMeta.statuses.map((st) => {
              const meta = DEVICE_STATUS_META[st];
              const cnt = Number(displayedResult.statusCounts?.[st] || 0);
              const isSelected = activeStatus === st;
              return (
                <button
                  key={st}
                  type="button"
                  className="device-filter-pill"
                  aria-pressed={isSelected}
                  style={{ minHeight: 32, padding: '4px 11px', fontSize: 12.5 }}
                  onClick={() => handleSubStatusSelect(isSelected ? '' : st)}
                >
                  {meta.label} ({cnt})
                </button>
              );
            })}
          </div>
        ) : null}

        <div
          style={{
            display: 'flex',
            flexWrap: 'wrap',
            alignItems: 'center',
            gap: 12,
          }}
        >
          <Input
            ref={searchInputRef}
            value={searchInput}
            onChange={(event) => {
              const nextVal = event.target.value;
              setSearchInput(nextVal);
              if (nextVal === '' && urlSearch) {
                updateQueryParams({ q: null, page: 1 });
              }
            }}
            onPressEnter={() => handleApplySearch(searchInput)}
            placeholder="Quét hoặc nhập IMEI, Serial, mã phiếu..."
            allowClear
            prefix={<ScanBarcode size={15} color="#64748B" aria-hidden="true" />}
            style={{ flex: '1 1 280px', maxWidth: 420 }}
          />

          <Checkbox
            checked={queueOnly}
            onChange={(e) => handleQueueToggle(e.target.checked)}
            style={{ fontSize: 13.5, color: 'var(--text-primary)', userSelect: 'none' }}
          >
            Chỉ máy đủ 4 ảnh chờ kiểm
          </Checkbox>

          <div
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: 6,
              marginLeft: 'auto',
              flexWrap: 'wrap',
            }}
          >
            {hasActiveFilters ? (
              <Button
                type="text"
                size="small"
                icon={<X size={14} />}
                onClick={handleClearFilters}
                style={{ color: '#0F766E', fontWeight: 600 }}
              >
                Xóa bộ lọc
              </Button>
            ) : null}

            <span className="device-desktop-only">
              <Popover
                content={columnPickerContent}
                trigger="click"
                placement="bottomRight"
              >
                <Button
                  size="small"
                  icon={<SlidersHorizontal size={14} />}
                  className="app-touch-target"
                >
                  Cột hiển thị
                </Button>
              </Popover>
            </span>

            <Tooltip title="Tải lại dữ liệu">
              <Button
                type="text"
                size="small"
                aria-label="Tải lại danh sách thiết bị"
                icon={<RefreshCw size={15} />}
                loading={devDataMode === 'live' && listState.loading}
                onClick={fetchDevices}
                className="app-touch-target"
              />
            </Tooltip>
          </div>
        </div>
      </section>

      {effectiveError ? (
        <Alert
          type="error"
          showIcon
          data-testid="devices-error-alert"
          title="Chưa tải được danh sách thiết bị"
          description={effectiveError}
          action={
            <Button size="small" onClick={fetchDevices}>
              Thử lại
            </Button>
          }
        />
      ) : null}

      <section
        aria-label="Kết quả danh sách thiết bị"
        style={{
          backgroundColor: '#FFFFFF',
          border: '1px solid var(--border-hairline)',
          borderRadius: 12,
          boxShadow: '0 1px 2px rgba(15, 23, 42, 0.04)',
          padding: 16,
          display: 'flex',
          flexDirection: 'column',
          gap: 12,
        }}
      >
        {selectedRowKeys.length > 0 ? (
          <div className="devices-batch-bar" data-testid="devices-batch-qr-bar">
            <span style={{ fontSize: 13.5, fontWeight: 500 }}>
              Đã chọn{' '}
              <strong className="tabular-nums" style={{ color: '#5EEAD4' }}>
                {selectedRowKeys.length}
              </strong>{' '}
              thiết bị có mã QR
            </span>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
              <Button
                type="primary"
                size="small"
                icon={<Printer size={14} />}
                loading={batchPrinting}
                onClick={handleBatchPrintQr}
                data-testid="batch-print-qr-btn"
              >
                In tem QR hàng loạt ({selectedRowKeys.length})
              </Button>
              <Button
                size="small"
                onClick={() => setSelectedRowKeys([])}
                style={{ backgroundColor: 'transparent', color: '#E2E8F0', borderColor: '#475569' }}
              >
                Bỏ chọn
              </Button>
            </div>
          </div>
        ) : null}

        {isLoading ? (
          <div data-testid="devices-loading-skeleton" style={{ paddingBlock: 8 }}>
            <Skeleton active paragraph={{ rows: 7 }} />
          </div>
        ) : displayedResult.items.length === 0 ? (
          <Empty
            data-testid="devices-empty-state"
            image={Empty.PRESENTED_IMAGE_SIMPLE}
            description={
              hasActiveFilters
                ? 'Không tìm thấy thiết bị phù hợp với bộ lọc hiện tại.'
                : 'Chưa có thiết bị nào được tiếp nhận.'
            }
          >
            {hasActiveFilters ? (
              <Button onClick={handleClearFilters} className="app-touch-target">
                Xóa bộ lọc
              </Button>
            ) : (
              <LinkButton to="/admin/intake" type="primary" className="app-touch-target">
                Tiếp nhận thiết bị đầu tiên
              </LinkButton>
            )}
          </Empty>
        ) : (
          <>
            <div className="device-desktop-table devices-compact-table">
              <Table
                rowKey="device_id"
                size="middle"
                columns={columns}
                dataSource={displayedResult.items}
                loading={devDataMode === 'live' && listState.loading}
                onChange={handleTableChange}
                rowSelection={{
                  selectedRowKeys,
                  onChange: (keys) => setSelectedRowKeys(keys),
                  getCheckboxProps: (record) => ({
                    disabled: !QR_ELIGIBLE_STATUSES.has(record.status),
                    title: QR_ELIGIBLE_STATUSES.has(record.status)
                      ? 'Chọn để in tem QR hàng loạt'
                      : 'Chỉ máy đã khóa hồ sơ mới có mã QR để in',
                  }),
                }}
                onRow={(record) => ({
                  className: 'devices-table-row-clickable',
                  onClick: (event) => {
                    const target = event.target;
                    if (
                      target instanceof HTMLElement &&
                      target.closest('button, a, input, label, .ant-table-selection-column')
                    ) {
                      return;
                    }
                    navigate(`/admin/devices/${record.device_id}${detailQuerySuffix}`);
                  },
                })}
                pagination={{
                  current: pageParam,
                  pageSize: pageSizeParam,
                  total: displayedResult.total,
                  showSizeChanger: true,
                  pageSizeOptions: ['25', '50', '100'],
                  showTotal: (total, range) =>
                    hasActiveFilters && displayedResult.allTotal > total
                      ? `${range[0]}–${range[1]} / ${total.toLocaleString('vi-VN')} kết quả (tổng ${displayedResult.allTotal.toLocaleString('vi-VN')} thiết bị)`
                      : `${range[0]}–${range[1]} / ${total.toLocaleString('vi-VN')} thiết bị`,
                }}
              />
            </div>

            <div className="device-mobile-cards">
              {displayedResult.items.map((record) => {
                const gradeMeta = record.latest_grade
                  ? OVERALL_GRADE_META[record.latest_grade] || { label: record.latest_grade }
                  : null;
                const uploadedCount = Array.isArray(record.uploaded_required_image_types)
                  ? record.uploaded_required_image_types.length
                  : 0;
                const priceInfo = getEffectivePriceInfo(record);
                const canPrintQr = QR_ELIGIBLE_STATUSES.has(record.status);

                return (
                  <div
                    key={record.device_id}
                    className="interactive-surface"
                    onClick={() => navigate(`/admin/devices/${record.device_id}${detailQuerySuffix}`)}
                    style={{
                      border: '1px solid var(--border-hairline)',
                      borderRadius: 10,
                      padding: 14,
                      display: 'flex',
                      flexDirection: 'column',
                      gap: 10,
                      minWidth: 0,
                      cursor: 'pointer',
                    }}
                  >
                    <div
                      style={{
                        display: 'flex',
                        alignItems: 'flex-start',
                        justifyContent: 'space-between',
                        gap: 8,
                        minWidth: 0,
                      }}
                    >
                      <div style={{ display: 'flex', alignItems: 'center', gap: 10, minWidth: 0 }}>
                        <DeviceThumb
                          url={record.thumbnail_url}
                          deviceType={record.device_model?.device_type}
                        />
                        <div style={{ minWidth: 0 }}>
                          <div
                            style={{
                              fontWeight: 600,
                              fontSize: 14,
                              color: 'var(--text-primary)',
                              overflowWrap: 'anywhere',
                              lineHeight: 1.35,
                            }}
                          >
                            {formatDeviceModelName(
                              record.device_model?.brand,
                              record.device_model?.model_name,
                            )}{' '}
                            ({record.device_model?.storage_capacity})
                          </div>
                          <span className="mono-nowrap" style={{ fontWeight: 600, fontSize: 12.5, color: '#0F766E' }}>
                            {record.receipt_code}
                          </span>
                        </div>
                      </div>

                      <StatusBadge status={record.status} size="sm" />
                    </div>

                    <div
                      style={{
                        display: 'flex',
                        flexWrap: 'wrap',
                        justifyContent: 'space-between',
                        gap: 6,
                        fontSize: 12.5,
                        color: 'var(--text-secondary)',
                      }}
                    >
                      <span className="mono-nowrap">{record.imei_1}</span>
                      {priceInfo ? (
                        <strong className="tabular-nums" style={{ color: '#0F766E' }}>
                          {formatVnd(priceInfo.amount)}
                        </strong>
                      ) : null}
                    </div>

                    <div
                      style={{
                        display: 'flex',
                        flexWrap: 'wrap',
                        alignItems: 'center',
                        justifyContent: 'space-between',
                        gap: 8,
                      }}
                    >
                      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                        {!record.has_required_images ? (
                          <StatusBadge
                            variant="waiting"
                            size="sm"
                            dot={false}
                            label={`Thiếu ảnh (${uploadedCount}/4)`}
                          />
                        ) : null}
                        {gradeMeta ? (
                          <StatusBadge
                            grade={record.latest_grade}
                            size="sm"
                            label={
                              record.latest_score !== null && record.latest_score !== undefined
                                ? `${gradeMeta.label} · ${record.latest_score}/100`
                                : gradeMeta.label
                            }
                          />
                        ) : null}
                      </div>

                      <div style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                        {canPrintQr ? (
                          <Button
                            size="small"
                            icon={<QrCode size={14} />}
                            onClick={(e) => {
                              e.stopPropagation();
                              setQrModalDevice(record);
                            }}
                            className="app-touch-target"
                          >
                            Tem QR
                          </Button>
                        ) : null}
                        <ChevronRight size={16} color="#94A3B8" aria-hidden="true" />
                      </div>
                    </div>
                  </div>
                );
              })}

              {displayedResult.total > pageSizeParam ? (
                <div style={{ display: 'flex', justifyContent: 'center', paddingTop: 4 }}>
                  <Pagination
                    size="small"
                    current={pageParam}
                    pageSize={pageSizeParam}
                    total={displayedResult.total}
                    onChange={(nextPage, nextPageSize) => {
                      updateQueryParams({ page: nextPage, pageSize: nextPageSize });
                    }}
                  />
                </div>
              ) : null}
            </div>
          </>
        )}
      </section>

      <QrLabelModal
        open={Boolean(qrModalDevice)}
        deviceId={qrModalDevice?.device_id}
        fallbackDevice={qrModalDevice}
        devMode={devDataMode}
        onClose={() => setQrModalDevice(null)}
        onMarkedReady={async () => {
          if (devDataMode === 'live') {
            await fetchDevices();
          }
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
                if (next === 'live') {
                  setSearchParams({ dev: '1' }, { replace: true });
                } else {
                  setSearchParams({ dev: '1', data: next }, { replace: true });
                }
              }}
              options={DEV_BREAKUI_OPTIONS}
            />
          </div>
        </div>
      ) : null}
    </div>
  );
}
