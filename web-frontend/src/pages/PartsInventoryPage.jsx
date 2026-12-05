import {
  Alert,
  Button,
  Empty,
  Input,
  Pagination,
  Segmented,
  Select,
  Skeleton,
  Table,
  Tabs,
  Tag,
  Typography,
} from 'antd';
import {
  AlertTriangle,
  Boxes,
  Link2,
  PackageX,
  Pencil,
  Plus,
  RefreshCw,
  Search,
  Wrench,
} from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';

import { devicesApi } from '../api/devicesApi';
import { partsApi } from '../api/partsApi';
import { ImeiReplacementLookupTab } from '../components/parts/ImeiReplacementLookupTab';
import { PartCompatibilityModal } from '../components/parts/PartCompatibilityModal';
import { PartFormModal } from '../components/parts/PartFormModal';
import { WORST_CASE_PARTS_LIST, WORST_CASE_PARTS_MODELS } from '../components/parts/partsDevFixtures';
import {
  PART_CATEGORY_META,
  PART_CATEGORY_ORDER,
  STOCK_WARNING_META,
  formatDateTimeVi,
  formatVnd,
  getPartCategoryMeta,
  humanizeApiMessage,
} from '../constants/deviceMeta';

const DEV_BREAKUI_OPTIONS = [
  { label: 'Dữ liệu thật', value: 'live' },
  { label: 'Cảnh báo & tên siêu dài', value: 'worst' },
  { label: 'Kho rỗng', value: 'empty' },
  { label: 'Một linh kiện', value: 'one' },
];

const STOCK_FILTER_PILLS = [
  { key: '', label: 'Tất cả mức tồn' },
  { key: 'low', label: 'Sắp hết hàng' },
  { key: 'out', label: 'Đang hết hàng' },
  { key: 'in', label: 'Chỉ còn hàng' },
];

function CompatibilityTagChips({ compatibilities = [], onManage }) {
  if (!Array.isArray(compatibilities) || compatibilities.length === 0) {
    return (
      <span style={{ fontSize: 12.5, color: 'var(--text-muted)', fontStyle: 'italic' }}>
        Chưa gán dòng máy
      </span>
    );
  }
  const visible = compatibilities.slice(0, 2);
  const extraCount = compatibilities.length - visible.length;

  return (
    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 4, alignItems: 'center' }}>
      {visible.map((comp) => {
        const model = comp.device_model;
        const label = model
          ? `${model.brand} ${model.model_name} (${model.storage_capacity})`
          : comp.model_id;
        return (
          <Tag
            key={comp.compatibility_id || comp.model_id}
            style={{
              margin: 0,
              maxWidth: 230,
              overflow: 'hidden',
              textOverflow: 'ellipsis',
              whiteSpace: 'nowrap',
            }}
            title={label}
          >
            {label}
          </Tag>
        );
      })}
      {extraCount > 0 ? (
        <Button
          size="small"
          type="link"
          onClick={onManage}
          style={{ paddingInline: 4, height: 'auto', fontSize: 12.5, fontWeight: 600 }}
        >
          +{extraCount} dòng khác
        </Button>
      ) : null}
    </div>
  );
}

export function PartsInventoryPage() {
  const [searchParams, setSearchParams] = useSearchParams();

  const rawDataParam = import.meta.env.DEV ? searchParams.get('data') || 'live' : 'live';
  const devDataMode = ['live', 'worst', 'empty', 'one'].includes(rawDataParam)
    ? rawDataParam
    : 'live';
  const showDevSwitcher = import.meta.env.DEV && searchParams.get('dev') === '1';

  const activeTab = searchParams.get('tab') === 'imei-lookup' ? 'imei-lookup' : 'inventory';
  const urlSearch = searchParams.get('q') || '';
  const activeCategory = searchParams.get('category') || '';
  const activeModelId = searchParams.get('modelId') || '';
  const activeStock = ['low', 'out', 'in'].includes(searchParams.get('stock'))
    ? searchParams.get('stock')
    : '';
  const urlImei = searchParams.get('imei') || '';
  const pageParam = Math.max(1, Number(searchParams.get('page') || 1) || 1);
  const pageSizeParam = [10, 20, 50].includes(Number(searchParams.get('pageSize')))
    ? Number(searchParams.get('pageSize'))
    : 20;

  const [searchInput, setSearchInput] = useState(urlSearch);
  const [modelsState, setModelsState] = useState({ loading: false, items: [] });
  const [listState, setListState] = useState({
    loading: true,
    items: [],
    total: 0,
    lowStockCount: 0,
    outOfStockCount: 0,
    error: null,
  });

  const [devPartsList, setDevPartsList] = useState(null);

  const [partModalState, setPartModalState] = useState({ open: false, part: null });
  const [compatModalPart, setCompatModalPart] = useState(null);

  useEffect(() => {
    setSearchInput(urlSearch);
  }, [urlSearch]);

  useEffect(() => {
    const resetTimer = window.setTimeout(() => {
      setDevPartsList(null);
    }, 0);
    return () => window.clearTimeout(resetTimer);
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

  const fetchDeviceModels = useCallback(async () => {
    if (devDataMode !== 'live') {
      return;
    }
    setModelsState((prev) => ({ ...prev, loading: true }));
    try {
      const res = await devicesApi.listDeviceModels({}, { skipGlobalErrorHandler: true });
      setModelsState({
        loading: false,
        items: Array.isArray(res.data?.items) ? res.data.items : [],
      });
    } catch {
      setModelsState((prev) => ({ ...prev, loading: false }));
    }
  }, [devDataMode]);

  const fetchParts = useCallback(async () => {
    if (devDataMode !== 'live') {
      return;
    }
    setListState((prev) => ({ ...prev, loading: true, error: null }));
    try {
      const res = await partsApi.listParts(
        {
          modelId: activeModelId || undefined,
          category: activeCategory || undefined,
          lowStockOnly: activeStock === 'low',
          outOfStockOnly: activeStock === 'out',
          inStockOnly: activeStock === 'in',
          search: urlSearch || undefined,
          page: pageParam,
          pageSize: pageSizeParam,
        },
        { skipGlobalErrorHandler: true },
      );
      setListState({
        loading: false,
        items: Array.isArray(res.data?.items) ? res.data.items : [],
        total: Number(res.data?.total ?? 0),
        lowStockCount: Number(res.data?.low_stock_count ?? 0),
        outOfStockCount: Number(res.data?.out_of_stock_count ?? 0),
        error: null,
      });
    } catch (err) {
      setListState((prev) => ({
        ...prev,
        loading: false,
        error: humanizeApiMessage(err.message) || 'Chưa tải được danh sách linh kiện kho.',
      }));
    }
  }, [activeCategory, activeModelId, activeStock, devDataMode, pageParam, pageSizeParam, urlSearch]);

  useEffect(() => {
    if (devDataMode !== 'live') {
      return undefined;
    }
    const timer = window.setTimeout(() => {
      fetchDeviceModels();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [devDataMode, fetchDeviceModels]);

  useEffect(() => {
    if (devDataMode !== 'live') {
      return undefined;
    }
    const timer = window.setTimeout(() => {
      fetchParts();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [devDataMode, fetchParts]);

  const availableModels =
    devDataMode !== 'live' ? WORST_CASE_PARTS_MODELS : modelsState.items;

  const displayedResult = useMemo(() => {
    if (devDataMode === 'empty') {
      return {
        items: [],
        total: 0,
        lowStockCount: 0,
        outOfStockCount: 0,
      };
    }
    const sourceItems =
      devDataMode === 'one'
        ? devPartsList || WORST_CASE_PARTS_LIST.slice(1, 2)
        : devDataMode === 'worst'
          ? devPartsList || WORST_CASE_PARTS_LIST
          : listState.items;

    if (devDataMode !== 'live') {
      const kw = urlSearch.trim().toLowerCase();
      const filtered = sourceItems.filter((item) => {
        if (activeCategory && item.category !== activeCategory) return false;
        if (
          activeModelId &&
          !item.compatibilities?.some((c) => c.model_id === activeModelId)
        ) {
          return false;
        }
        if (activeStock === 'low' && !(item.stock_quantity <= item.min_stock_threshold)) {
          return false;
        }
        if (activeStock === 'out' && item.stock_quantity !== 0) return false;
        if (activeStock === 'in' && item.stock_quantity <= 0) return false;
        if (!kw) return true;
        return (
          item.part_code.toLowerCase().includes(kw) ||
          item.part_name.toLowerCase().includes(kw)
        );
      });
      return {
        items: filtered,
        total: filtered.length,
        lowStockCount: sourceItems.filter((p) => p.stock_quantity <= p.min_stock_threshold).length,
        outOfStockCount: sourceItems.filter((p) => p.stock_quantity === 0).length,
      };
    }

    return {
      items: listState.items,
      total: listState.total,
      lowStockCount: listState.lowStockCount,
      outOfStockCount: listState.outOfStockCount,
    };
  }, [
    activeCategory,
    activeModelId,
    activeStock,
    devDataMode,
    devPartsList,
    listState.items,
    listState.lowStockCount,
    listState.outOfStockCount,
    listState.total,
    urlSearch,
  ]);

  const categoryFilterOptions = useMemo(
    () =>
      PART_CATEGORY_ORDER.map((cat) => ({
        value: cat,
        label: PART_CATEGORY_META[cat]?.label || cat,
      })),
    [],
  );

  const modelFilterOptions = useMemo(
    () =>
      availableModels.map((model) => ({
        value: model.model_id,
        label: `${model.brand} ${model.model_name} (${model.storage_capacity})`,
      })),
    [availableModels],
  );

  const hasActiveFilters = Boolean(urlSearch || activeCategory || activeModelId || activeStock);

  const handleClearFilters = () => {
    setSearchInput('');
    updateQueryParams({
      q: null,
      category: null,
      modelId: null,
      stock: null,
      page: null,
    });
  };

  const handlePartSaved = async (savedPart) => {
    if (devDataMode !== 'live') {
      const base =
        devPartsList ||
        (devDataMode === 'one' ? WORST_CASE_PARTS_LIST.slice(1, 2) : WORST_CASE_PARTS_LIST);
      const existsIdx = base.findIndex((p) => p.part_id === savedPart.part_id);
      const enriched = {
        ...savedPart,
        is_out_of_stock: savedPart.stock_quantity === 0,
        is_low_stock: savedPart.stock_quantity <= savedPart.min_stock_threshold,
        stock_warning_level:
          savedPart.stock_quantity === 0
            ? 'OUT_OF_STOCK'
            : savedPart.stock_quantity <= savedPart.min_stock_threshold
              ? 'LOW_STOCK'
              : 'OK',
      };
      if (existsIdx >= 0) {
        const copy = [...base];
        copy[existsIdx] = enriched;
        setDevPartsList(copy);
      } else {
        setDevPartsList([enriched, ...base]);
      }
      return;
    }
    await fetchParts();
  };

  const handleCompatChanged = async (partId, updatedCompatList) => {
    if (devDataMode !== 'live') {
      const base =
        devPartsList ||
        (devDataMode === 'one' ? WORST_CASE_PARTS_LIST.slice(1, 2) : WORST_CASE_PARTS_LIST);
      setDevPartsList(
        base.map((p) => (p.part_id === partId ? { ...p, compatibilities: updatedCompatList } : p)),
      );
      return;
    }
    await fetchParts();
  };

  const renderStockStatusTag = (record) => {
    const level =
      record.stock_quantity === 0
        ? 'OUT_OF_STOCK'
        : record.stock_quantity <= record.min_stock_threshold
          ? 'LOW_STOCK'
          : 'OK';
    const meta = STOCK_WARNING_META[level];
    return (
      <Tag color={meta.tagColor} style={{ margin: 0, whiteSpace: 'nowrap', fontWeight: 500 }}>
        {meta.label}
      </Tag>
    );
  };

  const columns = [
    {
      title: 'Linh kiện',
      key: 'part',
      render: (_, record) => {
        const catMeta = getPartCategoryMeta(record.category);
        return (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 4, minWidth: 220, maxWidth: 340 }}>
            <span className="mono-code" style={{ fontWeight: 700, fontSize: 13, color: '#0F766E' }}>
              {record.part_code}
            </span>
            <span
              style={{
                fontWeight: 600,
                fontSize: 13.5,
                color: 'var(--text-primary)',
                overflowWrap: 'anywhere',
                lineHeight: 1.4,
              }}
            >
              {record.part_name}
            </span>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, alignItems: 'center' }}>
              <Tag color={catMeta.tagColor} style={{ margin: 0 }}>
                {catMeta.label}
              </Tag>
              <span className="tabular-nums" style={{ fontSize: 12, color: 'var(--text-muted)' }}>
                Cập nhật {formatDateTimeVi(record.updated_at)}
              </span>
            </div>
          </div>
        );
      },
    },
    {
      title: 'Đơn giá',
      dataIndex: 'unit_price',
      key: 'unit_price',
      render: (val) => (
        <strong className="tabular-nums" style={{ color: '#0F766E', whiteSpace: 'nowrap' }}>
          {formatVnd(val)}
        </strong>
      ),
    },
    {
      title: 'Tồn kho & Cảnh báo',
      key: 'stock',
      render: (_, record) => (
        <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-start', gap: 4, minWidth: 145 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
            <strong className="tabular-nums" style={{ fontSize: 15 }}>
              {Number(record.stock_quantity).toLocaleString('vi-VN')}
            </strong>
            <span className="tabular-nums" style={{ fontSize: 12.5, color: 'var(--text-secondary)' }}>
              / ngưỡng {record.min_stock_threshold}
            </span>
          </div>
          {renderStockStatusTag(record)}
        </div>
      ),
    },
    {
      title: 'Dòng máy tương thích',
      key: 'compatibilities',
      width: 245,
      render: (_, record) => (
        <div style={{ minWidth: 195, maxWidth: 235 }}>
          <CompatibilityTagChips
            compatibilities={record.compatibilities}
            onManage={() => setCompatModalPart(record)}
          />
        </div>
      ),
    },
    {
      title: 'Thao tác',
      key: 'actions',
      width: 225,
      render: (_, record) => (
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
          <Button
            size="small"
            icon={<Pencil size={13} />}
            onClick={() => setPartModalState({ open: true, part: record })}
            className="app-touch-target"
          >
            Nhập / Sửa
          </Button>
          <Button
            size="small"
            icon={<Link2 size={13} />}
            onClick={() => setCompatModalPart(record)}
            className="app-touch-target"
          >
            Gán máy ({record.compatibilities?.length || 0})
          </Button>
        </div>
      ),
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
        <div style={{ minWidth: 0, flex: '1 1 260px' }}>
          <Typography.Title level={2} style={{ margin: '0 0 4px', fontSize: 22, lineHeight: 1.3 }}>
            Quản lý kho linh kiện
          </Typography.Title>
          <Typography.Text style={{ color: 'var(--text-secondary)', fontSize: 14 }}>
            Theo dõi tồn kho, thiết lập dòng máy tương thích và tra cứu lịch sử thay thế theo IMEI.
          </Typography.Text>
        </div>

        {activeTab === 'inventory' ? (
          <Button
            type="primary"
            icon={<Plus size={16} />}
            onClick={() => setPartModalState({ open: true, part: null })}
            className="app-touch-target wrap-text-btn"
            style={{ fontWeight: 600 }}
          >
            Thêm linh kiện mới
          </Button>
        ) : null}
      </div>

      <section aria-label="Tổng quan cảnh báo tồn kho" className="parts-kpi-grid">
        <button
          type="button"
          className="parts-kpi-tile interactive-surface"
          aria-pressed={!activeStock}
          onClick={() => updateQueryParams({ stock: null, page: 1, tab: null })}
        >
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8 }}>
            <span style={{ fontSize: 13, fontWeight: 500, color: 'var(--text-secondary)' }}>
              Danh mục đang lọc
            </span>
            <Boxes size={17} color="#0F766E" aria-hidden="true" />
          </div>
          <strong className="tabular-nums" style={{ fontSize: 22, color: 'var(--text-primary)' }}>
            {Number(displayedResult.total || 0).toLocaleString('vi-VN')} linh kiện
          </strong>
          <span style={{ fontSize: 12, color: 'var(--text-muted)' }}>
            Bấm để hiển thị toàn bộ mức tồn kho
          </span>
        </button>

        <button
          type="button"
          className="parts-kpi-tile is-warning interactive-surface"
          aria-pressed={activeStock === 'low'}
          onClick={() =>
            updateQueryParams({
              stock: activeStock === 'low' ? null : 'low',
              page: 1,
              tab: null,
            })
          }
        >
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8 }}>
            <span style={{ fontSize: 13, fontWeight: 500, color: '#9A3412' }}>
              Linh kiện sắp hết hàng
            </span>
            <AlertTriangle size={17} color="#B45309" aria-hidden="true" />
          </div>
          <strong className="tabular-nums" style={{ fontSize: 22, color: '#B45309' }}>
            {Number(displayedResult.lowStockCount || 0).toLocaleString('vi-VN')} mặt hàng
          </strong>
          <span style={{ fontSize: 12, color: '#9A3412' }}>
            Tồn kho bằng hoặc dưới ngưỡng cảnh báo
          </span>
        </button>

        <button
          type="button"
          className="parts-kpi-tile is-danger interactive-surface"
          aria-pressed={activeStock === 'out'}
          onClick={() =>
            updateQueryParams({
              stock: activeStock === 'out' ? null : 'out',
              page: 1,
              tab: null,
            })
          }
        >
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8 }}>
            <span style={{ fontSize: 13, fontWeight: 500, color: '#991B1B' }}>
              Linh kiện đã hết hàng
            </span>
            <PackageX size={17} color="#DC2626" aria-hidden="true" />
          </div>
          <strong className="tabular-nums" style={{ fontSize: 22, color: '#DC2626' }}>
            {Number(displayedResult.outOfStockCount || 0).toLocaleString('vi-VN')} mặt hàng
          </strong>
          <span style={{ fontSize: 12, color: '#991B1B' }}>
            Cần nhập thêm trước khi xuất kho sửa chữa
          </span>
        </button>
      </section>

      <Tabs
        activeKey={activeTab}
        onChange={(nextKey) =>
          updateQueryParams({
            tab: nextKey === 'imei-lookup' ? 'imei-lookup' : null,
          })
        }
        items={[
          {
            key: 'inventory',
            label: (
              <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontWeight: 600 }}>
                <Boxes size={15} aria-hidden="true" />
                Kho &amp; Tương thích
              </span>
            ),
            children: (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
                <section
                  aria-label="Bộ lọc kho linh kiện"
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
                      gap: 10,
                    }}
                  >
                    <Input
                      value={searchInput}
                      onChange={(e) => {
                        const val = e.target.value;
                        setSearchInput(val);
                        if (val === '' && urlSearch) {
                          updateQueryParams({ q: null, page: 1 });
                        }
                      }}
                      onPressEnter={() =>
                        updateQueryParams({ q: searchInput.trim() || null, page: 1 })
                      }
                      placeholder="Tìm theo mã kho hoặc tên linh kiện..."
                      allowClear
                      prefix={<Search size={15} color="#64748B" />}
                      style={{ flex: '1 1 240px', maxWidth: 360 }}
                    />

                    <Select
                      allowClear
                      value={activeCategory || undefined}
                      onChange={(val) =>
                        updateQueryParams({ category: val || null, page: 1 })
                      }
                      placeholder="Tất cả nhóm linh kiện"
                      options={categoryFilterOptions}
                      style={{ flex: '1 1 190px', maxWidth: 230 }}
                    />

                    <Select
                      allowClear
                      showSearch
                      optionFilterProp="label"
                      loading={modelsState.loading}
                      value={activeModelId || undefined}
                      onChange={(val) =>
                        updateQueryParams({ modelId: val || null, page: 1 })
                      }
                      placeholder="Lọc theo dòng máy tương thích"
                      options={modelFilterOptions}
                      style={{ flex: '1 1 220px', maxWidth: 300 }}
                    />

                    <Button
                      type="primary"
                      onClick={() =>
                        updateQueryParams({ q: searchInput.trim() || null, page: 1 })
                      }
                      className="app-touch-target"
                    >
                      Tìm kiếm
                    </Button>

                    {hasActiveFilters ? (
                      <Button onClick={handleClearFilters} className="app-touch-target">
                        Xóa bộ lọc
                      </Button>
                    ) : null}

                    <Button
                      icon={<RefreshCw size={14} />}
                      loading={devDataMode === 'live' && listState.loading}
                      onClick={fetchParts}
                      className="app-touch-target"
                      style={{ marginLeft: 'auto' }}
                    >
                      Làm mới
                    </Button>
                  </div>

                  <div
                    className="device-status-pills"
                    role="group"
                    aria-label="Lọc theo mức tồn kho"
                  >
                    {STOCK_FILTER_PILLS.map((pill) => {
                      const pressed = activeStock === pill.key;
                      return (
                        <button
                          key={pill.key || 'all'}
                          type="button"
                          className="device-filter-pill"
                          aria-pressed={pressed}
                          onClick={() =>
                            updateQueryParams({
                              stock: pill.key ? (pressed ? null : pill.key) : null,
                              page: 1,
                            })
                          }
                        >
                          {pill.label}
                        </button>
                      );
                    })}
                  </div>
                </section>

                {devDataMode === 'live' && listState.error ? (
                  <Alert
                    type="error"
                    showIcon
                    title="Chưa tải được danh sách linh kiện"
                    description={listState.error}
                    action={
                      <Button size="small" onClick={fetchParts}>
                        Thử lại
                      </Button>
                    }
                  />
                ) : null}

                <section
                  aria-label="Danh sách linh kiện trong kho"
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
                  {isLoading ? (
                    <Skeleton active paragraph={{ rows: 6 }} />
                  ) : displayedResult.items.length === 0 ? (
                    <Empty
                      image={Empty.PRESENTED_IMAGE_SIMPLE}
                      description={
                        hasActiveFilters
                          ? 'Không tìm thấy linh kiện nào khớp với bộ lọc hiện tại.'
                          : 'Chưa có linh kiện nào được tạo trong kho.'
                      }
                    >
                      {hasActiveFilters ? (
                        <Button onClick={handleClearFilters} className="app-touch-target">
                          Xóa bộ lọc
                        </Button>
                      ) : (
                        <Button
                          type="primary"
                          icon={<Plus size={15} />}
                          onClick={() => setPartModalState({ open: true, part: null })}
                          className="app-touch-target"
                        >
                          Thêm linh kiện đầu tiên
                        </Button>
                      )}
                    </Empty>
                  ) : (
                    <>
                      <div className="device-desktop-table">
                        <Table
                          rowKey="part_id"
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
                              `${range[0]}–${range[1]} / ${Number(total).toLocaleString('vi-VN')} linh kiện`,
                            onChange: (nextPage, nextPageSize) =>
                              updateQueryParams({ page: nextPage, pageSize: nextPageSize }),
                          }}
                        />
                      </div>

                      <div className="device-mobile-cards">
                        {displayedResult.items.map((record) => {
                          const catMeta = getPartCategoryMeta(record.category);
                          return (
                            <div
                              key={record.part_id}
                              style={{
                                border: '1px solid var(--border-hairline)',
                                borderRadius: 12,
                                padding: 14,
                                backgroundColor: '#FFFFFF',
                                display: 'flex',
                                flexDirection: 'column',
                                gap: 10,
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
                                <span
                                  className="mono-code"
                                  style={{ fontWeight: 700, fontSize: 13, color: '#0F766E' }}
                                >
                                  {record.part_code}
                                </span>
                                {renderStockStatusTag(record)}
                              </div>

                              <div style={{ fontWeight: 600, fontSize: 14.5, overflowWrap: 'anywhere' }}>
                                {record.part_name}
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
                                <Tag color={catMeta.tagColor} style={{ margin: 0 }}>
                                  {catMeta.label}
                                </Tag>
                                <strong className="tabular-nums" style={{ fontSize: 15, color: '#0F766E' }}>
                                  {formatVnd(record.unit_price)}
                                </strong>
                              </div>

                              <div
                                className="tabular-nums"
                                style={{ fontSize: 13, color: 'var(--text-secondary)' }}
                              >
                                Tồn kho:{' '}
                                <strong>{Number(record.stock_quantity).toLocaleString('vi-VN')}</strong>{' '}
                                · Ngưỡng cảnh báo:{' '}
                                {Number(record.min_stock_threshold).toLocaleString('vi-VN')}
                              </div>

                              <CompatibilityTagChips
                                compatibilities={record.compatibilities}
                                onManage={() => setCompatModalPart(record)}
                              />

                              <div className="decision-actions-row">
                                <Button
                                  size="small"
                                  icon={<Pencil size={13} />}
                                  onClick={() => setPartModalState({ open: true, part: record })}
                                  className="app-touch-target wrap-text-btn"
                                >
                                  Nhập / Sửa
                                </Button>
                                <Button
                                  size="small"
                                  icon={<Link2 size={13} />}
                                  onClick={() => setCompatModalPart(record)}
                                  className="app-touch-target wrap-text-btn"
                                >
                                  Gán máy ({record.compatibilities?.length || 0})
                                </Button>
                              </div>
                            </div>
                          );
                        })}

                        <div style={{ display: 'flex', justifyContent: 'center', paddingTop: 4 }}>
                          <Pagination
                            simple
                            current={pageParam}
                            pageSize={pageSizeParam}
                            total={displayedResult.total}
                            onChange={(nextPage) => updateQueryParams({ page: nextPage })}
                          />
                        </div>
                      </div>
                    </>
                  )}
                </section>
              </div>
            ),
          },
          {
            key: 'imei-lookup',
            label: (
              <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontWeight: 600 }}>
                <Wrench size={15} aria-hidden="true" />
                Tra cứu IMEI
              </span>
            ),
            children: (
              <ImeiReplacementLookupTab
                devMode={devDataMode}
                initialImei={urlImei}
                onImeiSearched={(searchedImei) =>
                  updateQueryParams({ tab: 'imei-lookup', imei: searchedImei })
                }
              />
            ),
          },
        ]}
      />

      <PartFormModal
        open={partModalState.open}
        editingPart={partModalState.part}
        deviceModels={availableModels}
        devMode={devDataMode}
        onClose={() => setPartModalState({ open: false, part: null })}
        onSaved={handlePartSaved}
      />

      <PartCompatibilityModal
        open={Boolean(compatModalPart)}
        part={compatModalPart}
        deviceModels={availableModels}
        devMode={devDataMode}
        onClose={() => setCompatModalPart(null)}
        onChanged={handleCompatChanged}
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
