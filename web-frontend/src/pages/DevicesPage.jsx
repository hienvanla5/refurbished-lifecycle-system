import {
  Alert,
  Button,
  Empty,
  Input,
  Pagination,
  Segmented,
  Skeleton,
  Table,
  Tag,
  Typography,
} from 'antd';
import {
  ArrowRight,
  Plus,
  QrCode,
  RefreshCw,
  Search,
  Smartphone,
  Tablet,
} from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';

import { resolveMediaUrl } from '../api/client';
import { devicesApi } from '../api/devicesApi';
import { LinkButton } from '../components/common/LinkButton';
import { QrLabelModal } from '../components/devices/QrLabelModal';
import { WORST_CASE_DEVICE_LIST } from '../components/devices/devicesDevFixtures';
import {
  DEVICE_STATUS_META,
  DEVICE_STATUS_ORDER,
  DEVICE_TYPE_META,
  OVERALL_GRADE_META,
  formatDateTimeVi,
  humanizeApiMessage,
} from '../constants/deviceMeta';

const DEV_BREAKUI_OPTIONS = [
  { label: 'Dữ liệu thật', value: 'live' },
  { label: '9 trạng thái & biên dài', value: 'worst' },
  { label: 'Danh sách rỗng', value: 'empty' },
  { label: 'Một thiết bị', value: 'one' },
];

function DeviceThumb({ url, deviceType }) {
  const [failed, setFailed] = useState(false);
  const resolved = resolveMediaUrl(url);

  if (!resolved || failed) {
    return (
      <div
        style={{
          width: 44,
          height: 44,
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
        {deviceType === 'TABLET_SIM' ? <Tablet size={18} /> : <Smartphone size={18} />}
      </div>
    );
  }

  return (
    <img
      src={resolved}
      alt="Ảnh đại diện thiết bị"
      width={44}
      height={44}
      onError={() => setFailed(true)}
      style={{
        width: 44,
        height: 44,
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
  const [searchParams, setSearchParams] = useSearchParams();

  const devDataMode = import.meta.env.DEV ? searchParams.get('data') || 'live' : 'live';
  const showDevSwitcher = import.meta.env.DEV && searchParams.get('dev') === '1';

  const statusParam = searchParams.get('status') || '';
  const activeStatus = DEVICE_STATUS_ORDER.includes(statusParam) ? statusParam : '';
  const urlSearch = searchParams.get('q') || '';
  const queueOnly = searchParams.get('queue') === '1';
  const pageParam = Math.max(1, Number(searchParams.get('page') || 1) || 1);
  const pageSizeParam = [10, 20, 50].includes(Number(searchParams.get('pageSize')))
    ? Number(searchParams.get('pageSize'))
    : 20;

  const [searchInput, setSearchInput] = useState(urlSearch);
  const [qrModalDevice, setQrModalDevice] = useState(null);
  const [listState, setListState] = useState({
    loading: true,
    items: [],
    total: 0,
    error: null,
  });

  useEffect(() => {
    setSearchInput(urlSearch);
  }, [urlSearch]);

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

  const fetchDevices = useCallback(async () => {
    setListState((prev) => ({ ...prev, loading: true, error: null }));
    try {
      const res = await devicesApi.listDevices(
        {
          status: activeStatus || undefined,
          search: urlSearch || undefined,
          readyForInspectionQueue: queueOnly || undefined,
          page: pageParam,
          pageSize: pageSizeParam,
        },
        { skipGlobalErrorHandler: true },
      );
      setListState({
        loading: false,
        items: Array.isArray(res.data?.items) ? res.data.items : [],
        total: Number(res.data?.total ?? 0),
        error: null,
      });
    } catch (err) {
      setListState((prev) => ({
        loading: false,
        items: prev.items,
        total: prev.total,
        error: humanizeApiMessage(err.message) || 'Chưa tải được danh sách thiết bị.',
      }));
    }
  }, [activeStatus, pageParam, pageSizeParam, queueOnly, urlSearch]);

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
    if (devDataMode === 'empty') {
      return { items: [], total: 0 };
    }
    if (devDataMode === 'one') {
      const oneItem = listState.items.slice(0, 1);
      return {
        items: oneItem.length > 0 ? oneItem : WORST_CASE_DEVICE_LIST.slice(0, 1),
        total: 1,
      };
    }
    if (devDataMode === 'worst') {
      const keyword = urlSearch.trim().toLowerCase();
      const filtered = WORST_CASE_DEVICE_LIST.filter((item) => {
        if (activeStatus && item.status !== activeStatus) {
          return false;
        }
        if (queueOnly && !item.ready_for_inspection_queue) {
          return false;
        }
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
      return {
        items: filtered,
        total: filtered.length === WORST_CASE_DEVICE_LIST.length ? 1284 : filtered.length,
      };
    }
    return { items: listState.items, total: listState.total };
  }, [activeStatus, devDataMode, listState.items, listState.total, queueOnly, urlSearch]);

  const handleApplySearch = (value) => {
    const cleaned = String(value ?? '').replace(/[\r\n]+/g, '').trim();
    updateQueryParams({ q: cleaned || null, page: 1 });
  };

  const handleStatusSelect = (nextStatus) => {
    updateQueryParams({
      status: nextStatus || null,
      queue: nextStatus && nextStatus !== 'PENDING_INSPECTION' ? null : queueOnly ? '1' : null,
      page: 1,
    });
  };

  const handleQueueToggle = () => {
    const nextQueue = !queueOnly;
    updateQueryParams({
      queue: nextQueue ? '1' : null,
      status: nextQueue ? 'PENDING_INSPECTION' : activeStatus || null,
      page: 1,
    });
  };

  const handleClearFilters = () => {
    setSearchInput('');
    updateQueryParams({
      status: null,
      q: null,
      queue: null,
      page: null,
    });
  };

  const hasActiveFilters = Boolean(activeStatus || urlSearch || queueOnly);
  const detailQuerySuffix = showDevSwitcher
    ? `?dev=1${devDataMode !== 'live' ? `&data=${encodeURIComponent(devDataMode)}` : ''}`
    : '';

  const columns = [
    {
      title: 'Thiết bị & Mã phiếu',
      key: 'device',
      render: (_, record) => {
        const typeMeta = DEVICE_TYPE_META[record.device_model?.device_type] || {
          label: 'Thiết bị',
        };
        return (
          <div style={{ display: 'flex', alignItems: 'flex-start', gap: 10, minWidth: 220 }}>
            <DeviceThumb
              url={record.thumbnail_url}
              deviceType={record.device_model?.device_type}
            />
            <div style={{ minWidth: 0 }}>
              <Link
                to={`/admin/devices/${record.device_id}${detailQuerySuffix}`}
                className="mono-nowrap"
                style={{ fontWeight: 600, fontSize: 13.5, color: '#0F766E' }}
              >
                {record.receipt_code}
              </Link>
              <div
                style={{
                  fontWeight: 600,
                  fontSize: 13.5,
                  color: 'var(--text-primary)',
                  overflowWrap: 'anywhere',
                  lineHeight: 1.35,
                  marginTop: 2,
                }}
              >
                {record.device_model?.brand} {record.device_model?.model_name} (
                {record.device_model?.storage_capacity})
              </div>
              <div style={{ fontSize: 12, color: 'var(--text-secondary)', overflowWrap: 'anywhere' }}>
                {typeMeta.label}
                {record.color ? ` · ${record.color}` : ''}
              </div>
            </div>
          </div>
        );
      },
    },
    {
      title: 'IMEI / Số Serial',
      key: 'identifiers',
      render: (_, record) => (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 2, minWidth: 165 }}>
          <span className="mono-nowrap" style={{ fontSize: 13, fontWeight: 600 }}>
            {record.imei_1}
          </span>
          {record.imei_2 ? (
            <span className="mono-nowrap" style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
              IMEI 2: {record.imei_2}
            </span>
          ) : null}
          {record.serial_number ? (
            <span
              className="mono-code"
              style={{ fontSize: 12, color: 'var(--text-secondary)', maxWidth: 210 }}
            >
              Serial: {record.serial_number}
            </span>
          ) : null}
        </div>
      ),
    },
    {
      title: 'Người bán',
      key: 'seller',
      render: (_, record) => (
        <div style={{ minWidth: 140, maxWidth: 240 }}>
          <div style={{ fontWeight: 500, overflowWrap: 'anywhere', lineHeight: 1.35 }}>
            {record.seller?.full_name || 'Chưa rõ'}
          </div>
          <div className="mono-nowrap" style={{ fontSize: 12.5, color: 'var(--text-secondary)' }}>
            {record.seller?.masked_phone_number || '—'}
          </div>
        </div>
      ),
    },
    {
      title: 'Ảnh góc & Đánh giá',
      key: 'readiness',
      render: (_, record) => {
        const uploadedCount = Array.isArray(record.uploaded_required_image_types)
          ? record.uploaded_required_image_types.length
          : 0;
        const gradeMeta = record.latest_grade
          ? OVERALL_GRADE_META[record.latest_grade] || {
              label: record.latest_grade,
              tagColor: 'default',
            }
          : null;

        return (
          <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-start', gap: 4 }}>
            <Tag
              color={record.has_required_images ? 'success' : 'orange'}
              style={{ margin: 0, whiteSpace: 'nowrap' }}
            >
              <span className="tabular-nums">
                {record.has_required_images ? 'Đủ 4/4 ảnh' : `Ảnh ${uploadedCount}/4`}
              </span>
            </Tag>
            {gradeMeta ? (
              <Tag color={gradeMeta.tagColor} style={{ margin: 0, whiteSpace: 'nowrap' }}>
                <span className="tabular-nums">
                  {gradeMeta.label}
                  {record.latest_score !== null && record.latest_score !== undefined
                    ? ` · ${record.latest_score}/100`
                    : ''}
                </span>
              </Tag>
            ) : null}
          </div>
        );
      },
    },
    {
      title: 'Trạng thái',
      dataIndex: 'status',
      key: 'status',
      render: (status) => {
        const meta = DEVICE_STATUS_META[status] || { label: status, tagColor: 'default' };
        return (
          <Tag color={meta.tagColor} style={{ margin: 0, whiteSpace: 'nowrap', fontWeight: 500 }}>
            {meta.label}
          </Tag>
        );
      },
    },
    {
      title: 'Tiếp nhận lúc',
      dataIndex: 'created_at',
      key: 'created_at',
      render: (val) => (
        <span className="tabular-nums" style={{ fontSize: 13, color: 'var(--text-secondary)', whiteSpace: 'nowrap' }}>
          {formatDateTimeVi(val)}
        </span>
      ),
    },
    {
      title: 'Thao tác',
      key: 'actions',
      fixed: 'right',
      render: (_, record) => {
        const canPrintQr = ['LOCKED', 'READY_FOR_SALE', 'SOLD', 'IN_WARRANTY'].includes(
          record.status,
        );
        return (
          <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
            {canPrintQr ? (
              <Button
                size="small"
                type={record.status === 'LOCKED' ? 'primary' : 'default'}
                icon={<QrCode size={13} />}
                onClick={() => setQrModalDevice(record)}
                data-testid={`row-qr-btn-${record.receipt_code}`}
                className="app-touch-target"
              >
                Tem QR
              </Button>
            ) : null}
            <LinkButton
              to={`/admin/devices/${record.device_id}${detailQuerySuffix}`}
              size="small"
              icon={<ArrowRight size={14} />}
              iconPlacement="end"
              className="app-touch-target"
            >
              Xem chi tiết
            </LinkButton>
          </div>
        );
      },
    },
  ];

  const isLoading = devDataMode === 'live' && listState.loading && displayedResult.items.length === 0;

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
        <div style={{ minWidth: 0 }}>
          <Typography.Title level={2} style={{ margin: '0 0 4px', fontSize: 22, lineHeight: 1.3 }}>
            Danh sách thiết bị
          </Typography.Title>
          <Typography.Text style={{ color: 'var(--text-secondary)', fontSize: 14 }}>
            Tìm theo IMEI, số Serial, mã phiếu hoặc lọc theo từng giai đoạn xử lý.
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

      <section
        aria-label="Bộ lọc và tìm kiếm thiết bị"
        style={{
          backgroundColor: '#FFFFFF',
          border: '1px solid var(--border-hairline)',
          borderRadius: 12,
          padding: 16,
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
            gap: 10,
          }}
        >
          <Input
            value={searchInput}
            onChange={(event) => {
              const nextVal = event.target.value;
              setSearchInput(nextVal);
              if (nextVal === '' && urlSearch) {
                updateQueryParams({ q: null, page: 1 });
              }
            }}
            onPressEnter={() => handleApplySearch(searchInput)}
            placeholder="Nhập hoặc quét IMEI, Số Serial, mã phiếu..."
            allowClear
            prefix={<Search size={15} color="#64748B" />}
            style={{ flex: '1 1 280px', maxWidth: 440 }}
          />

          <Button
            type="primary"
            onClick={() => handleApplySearch(searchInput)}
            className="app-touch-target"
          >
            Tìm kiếm
          </Button>

          <button
            type="button"
            aria-pressed={queueOnly}
            className="device-filter-pill"
            onClick={handleQueueToggle}
          >
            Sẵn sàng kiểm định (đủ 4 ảnh)
          </button>

          {hasActiveFilters ? (
            <Button onClick={handleClearFilters} className="app-touch-target">
              Xóa bộ lọc
            </Button>
          ) : null}

          <Button
            icon={<RefreshCw size={14} />}
            loading={devDataMode === 'live' && listState.loading}
            onClick={fetchDevices}
            className="app-touch-target"
            style={{ marginLeft: 'auto' }}
          >
            Làm mới
          </Button>
        </div>

        <div className="device-status-pills" role="group" aria-label="Lọc theo trạng thái xử lý">
          <button
            type="button"
            className="device-filter-pill"
            aria-pressed={!activeStatus}
            onClick={() => handleStatusSelect('')}
          >
            Tất cả trạng thái
          </button>
          {DEVICE_STATUS_ORDER.map((statusCode) => {
            const meta = DEVICE_STATUS_META[statusCode];
            const selected = activeStatus === statusCode;
            return (
              <button
                key={statusCode}
                type="button"
                className="device-filter-pill"
                aria-pressed={selected}
                onClick={() => handleStatusSelect(selected ? '' : statusCode)}
              >
                {meta.label}
              </button>
            );
          })}
        </div>
      </section>

      {devDataMode === 'live' && listState.error ? (
        <Alert
          type="error"
          showIcon
          title="Chưa tải được danh sách thiết bị"
          description={listState.error}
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
          padding: 16,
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
          <Typography.Text style={{ fontSize: 13.5, color: 'var(--text-secondary)' }}>
            Tổng cộng{' '}
            <strong className="tabular-nums" style={{ color: 'var(--text-primary)' }}>
              {Number(displayedResult.total || 0).toLocaleString('vi-VN')}
            </strong>{' '}
            thiết bị
            {activeStatus ? ` · Trạng thái: ${DEVICE_STATUS_META[activeStatus]?.label}` : ''}
            {queueOnly ? ' · Đã đủ 4 ảnh góc chờ kiểm định' : ''}
          </Typography.Text>
        </div>

        {isLoading ? (
          <Skeleton active paragraph={{ rows: 6 }} />
        ) : displayedResult.items.length === 0 ? (
          <Empty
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
            <div className="device-desktop-table">
              <Table
                rowKey="device_id"
                columns={columns}
                dataSource={displayedResult.items}
                loading={devDataMode === 'live' && listState.loading}
                scroll={{ x: 'max-content' }}
                pagination={{
                  current: pageParam,
                  pageSize: pageSizeParam,
                  total: displayedResult.total,
                  showSizeChanger: true,
                  pageSizeOptions: ['10', '20', '50'],
                  showTotal: (total, range) =>
                    `${range[0]}–${range[1]} trên ${total.toLocaleString('vi-VN')} thiết bị`,
                  onChange: (nextPage, nextPageSize) => {
                    updateQueryParams({ page: nextPage, pageSize: nextPageSize });
                  },
                }}
              />
            </div>

            <div className="device-mobile-cards">
              {displayedResult.items.map((record) => {
                const statusMeta = DEVICE_STATUS_META[record.status] || {
                  label: record.status,
                  tagColor: 'default',
                };
                const gradeMeta = record.latest_grade
                  ? OVERALL_GRADE_META[record.latest_grade] || {
                      label: record.latest_grade,
                      tagColor: 'default',
                    }
                  : null;
                const uploadedCount = Array.isArray(record.uploaded_required_image_types)
                  ? record.uploaded_required_image_types.length
                  : 0;

                return (
                  <div
                    key={record.device_id}
                    style={{
                      border: '1px solid var(--border-hairline)',
                      borderRadius: 10,
                      padding: 14,
                      display: 'flex',
                      flexDirection: 'column',
                      gap: 10,
                      minWidth: 0,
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
                          <Link
                            to={`/admin/devices/${record.device_id}${detailQuerySuffix}`}
                            className="mono-nowrap"
                            style={{ fontWeight: 600, fontSize: 13.5, color: '#0F766E' }}
                          >
                            {record.receipt_code}
                          </Link>
                          <div
                            style={{
                              fontWeight: 600,
                              fontSize: 14,
                              color: 'var(--text-primary)',
                              overflowWrap: 'anywhere',
                              lineHeight: 1.35,
                            }}
                          >
                            {record.device_model?.brand} {record.device_model?.model_name} (
                            {record.device_model?.storage_capacity})
                          </div>
                        </div>
                      </div>

                      <Tag color={statusMeta.tagColor} style={{ margin: 0, flexShrink: 0 }}>
                        {statusMeta.label}
                      </Tag>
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
                      <span>
                        IMEI: <span className="mono-nowrap">{record.imei_1}</span>
                      </span>
                      <span className="tabular-nums">{formatDateTimeVi(record.created_at)}</span>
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
                      <span style={{ fontSize: 12.5, color: 'var(--text-secondary)', overflowWrap: 'anywhere' }}>
                        {record.seller?.full_name || 'Chưa rõ'} ·{' '}
                        <span className="mono-nowrap">{record.seller?.masked_phone_number || '—'}</span>
                      </span>

                      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                        <Tag
                          color={record.has_required_images ? 'success' : 'orange'}
                          style={{ margin: 0 }}
                        >
                          {record.has_required_images ? 'Đủ 4/4 ảnh' : `Ảnh ${uploadedCount}/4`}
                        </Tag>
                        {gradeMeta ? (
                          <Tag color={gradeMeta.tagColor} style={{ margin: 0 }}>
                            {gradeMeta.label}
                          </Tag>
                        ) : null}
                      </div>
                    </div>

                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
                      {['LOCKED', 'READY_FOR_SALE', 'SOLD', 'IN_WARRANTY'].includes(
                        record.status,
                      ) ? (
                        <Button
                          type={record.status === 'LOCKED' ? 'primary' : 'default'}
                          icon={<QrCode size={14} />}
                          onClick={() => setQrModalDevice(record)}
                          className="app-touch-target"
                          style={{ flex: '1 1 130px' }}
                        >
                          Tem QR
                        </Button>
                      ) : null}
                      <LinkButton
                        to={`/admin/devices/${record.device_id}${detailQuerySuffix}`}
                        icon={<ArrowRight size={14} />}
                        iconPlacement="end"
                        className="app-touch-target"
                        style={{ flex: '1 1 150px' }}
                      >
                        Xem chi tiết
                      </LinkButton>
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
                    showSizeChanger={false}
                    onChange={(nextPage) => updateQueryParams({ page: nextPage })}
                  />
                </div>
              ) : null}
            </div>
          </>
        )}
      </section>

      <QrLabelModal
        open={Boolean(qrModalDevice)}
        deviceId={qrModalDevice?.device_id || ''}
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
                updateQueryParams({ dev: '1', data: next === 'live' ? null : next });
              }}
              options={DEV_BREAKUI_OPTIONS}
            />
          </div>
        </div>
      ) : null}
    </div>
  );
}
