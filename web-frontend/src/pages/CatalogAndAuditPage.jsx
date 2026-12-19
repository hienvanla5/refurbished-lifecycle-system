import {
  Alert,
  App as AntApp,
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
  ClipboardCheck,
  Eye,
  FileClock,
  Pencil,
  Plus,
  RefreshCw,
  Search,
  Smartphone,
  X,
} from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';

import { catalogAuditApi } from '../api/catalogAuditApi';
import { AuditLogDetailModal } from '../components/catalog/AuditLogDetailModal';
import { CriterionEditModal } from '../components/catalog/CriterionEditModal';
import { DeviceModelFormModal } from '../components/catalog/DeviceModelFormModal';
import {
  getAuditActionMeta,
  getAuditEntityLabel,
  summarizeAuditLogItem,
} from '../components/catalog/auditHumanizer';
import {
  DEVICE_TYPE_META,
  formatDateTimeVi,
  formatVnd,
  humanizeApiMessage,
} from '../constants/deviceMeta';
import { ROLE_META } from '../constants/navigation';
import { useDevFixtureModule } from '../hooks/useDevFixtureModule';

const loadCatalogAuditDevFixtures = () =>
  import.meta.env.DEV
    ? import('../components/catalog/catalogAuditDevFixtures')
    : Promise.resolve(null);

const { Title, Text } = Typography;

const VALID_TABS = new Set(['models', 'criteria', 'audit']);
const VALID_DATA_MODES = new Set(['live', 'worst', 'empty', 'one']);

const DEV_BREAKUI_OPTIONS = [
  { label: 'Dữ liệu thật', value: 'live' },
  { label: 'Tên dài & biên lớn', value: 'worst' },
  { label: 'Danh sách rỗng', value: 'empty' },
  { label: 'Một bản ghi', value: 'one' },
];

const DEVICE_TYPE_FILTER_OPTIONS = [
  { value: 'ALL', label: 'Tất cả loại máy' },
  { value: 'SMARTPHONE', label: DEVICE_TYPE_META.SMARTPHONE.label },
  { value: 'TABLET_SIM', label: DEVICE_TYPE_META.TABLET_SIM.label },
];

const CRITERIA_PRIORITY_FILTER_OPTIONS = [
  { value: 'ALL', label: 'Tất cả phân loại' },
  { value: 'CRITICAL', label: 'Chỉ mục điểm liệt' },
  { value: 'STANDARD', label: 'Chỉ mục tiêu chuẩn' },
];

function formatOrderCode(displayOrder) {
  return `#${String(displayOrder ?? 0).padStart(2, '0')}`;
}

function formatModelDisplayName(brand, modelName) {
  const b = String(brand || '').trim();
  const m = String(modelName || '').trim();
  if (!b) {
    return m;
  }
  if (m.toLowerCase().startsWith(b.toLowerCase())) {
    return m;
  }
  return `${b} ${m}`.trim();
}

function ActionBadge({ actionCode }) {
  const meta = getAuditActionMeta(actionCode);
  return (
    <span
      className="status-pill status-pill--sm"
      style={{
        backgroundColor: meta.bg,
        borderColor: meta.border,
        color: meta.text,
      }}
    >
      {meta.label}
    </span>
  );
}

export function CatalogAndAuditPage() {
  const { message } = AntApp.useApp();
  const [searchParams, setSearchParams] = useSearchParams();

  const rawTab = searchParams.get('tab') || 'models';
  const activeTab = VALID_TABS.has(rawTab) ? rawTab : 'models';

  const rawDataMode = import.meta.env.DEV ? searchParams.get('data') || 'live' : 'live';
  const dataMode = VALID_DATA_MODES.has(rawDataMode) ? rawDataMode : 'live';
  const isFixtureMode = import.meta.env.DEV && dataMode !== 'live';
  const catalogAuditDevFixtures = useDevFixtureModule(isFixtureMode, loadCatalogAuditDevFixtures);

  // --- State Tab 1: Danh mục dòng máy ---
  const [modelsState, setModelsState] = useState({ total: 0, items: [] });
  const [modelsLoading, setModelsLoading] = useState(false);
  const [modelsError, setModelsError] = useState('');
  const [modelTypeFilter, setModelTypeFilter] = useState('ALL');
  const [modelSearchInput, setModelSearchInput] = useState('');
  const [modelSearchApplied, setModelSearchApplied] = useState('');
  const [modelModalOpen, setModelModalOpen] = useState(false);
  const [editingModel, setEditingModel] = useState(null);

  // --- State Tab 2: 25 tiêu chí kiểm định ---
  const [criteriaState, setCriteriaState] = useState({ form_code: 'BM-02', total: 0, items: [] });
  const [criteriaLoading, setCriteriaLoading] = useState(false);
  const [criteriaError, setCriteriaError] = useState('');
  const [criteriaGroupFilter, setCriteriaGroupFilter] = useState('ALL');
  const [criteriaPriorityFilter, setCriteriaPriorityFilter] = useState('ALL');
  const [criteriaSearch, setCriteriaSearch] = useState('');
  const [criterionModalOpen, setCriterionModalOpen] = useState(false);
  const [editingCriterion, setEditingCriterion] = useState(null);

  // --- State Tab 3: Nhật ký hệ thống ---
  const [auditState, setAuditState] = useState({
    total: 0,
    page: 1,
    page_size: 20,
    total_pages: 0,
    available_actions: [],
    available_entities: [],
    available_actors: [],
    items: [],
  });
  const [auditLoading, setAuditLoading] = useState(false);
  const [auditError, setAuditError] = useState('');
  const [auditFilters, setAuditFilters] = useState({
    action: undefined,
    entityName: undefined,
    actorId: undefined,
    dateFrom: '',
    dateTo: '',
    search: '',
    page: 1,
    pageSize: 20,
  });
  const [auditSearchInput, setAuditSearchInput] = useState('');
  const [selectedAuditItem, setSelectedAuditItem] = useState(null);

  const isAuditDateRangeInvalid = Boolean(
    auditFilters.dateFrom && auditFilters.dateTo && auditFilters.dateFrom > auditFilters.dateTo,
  );

  // --- Loaders ---
  const loadDeviceModels = useCallback(async () => {
    if (isFixtureMode) {
      return;
    }
    setModelsLoading(true);
    setModelsError('');
    try {
      const res = await catalogAuditApi.listDeviceModels({
        deviceType: modelTypeFilter !== 'ALL' ? modelTypeFilter : undefined,
        search: modelSearchApplied || undefined,
      });
      setModelsState(res?.data || { total: 0, items: [] });
    } catch (error) {
      setModelsError(
        humanizeApiMessage(error?.message || 'Không thể tải danh mục dòng máy.'),
      );
    } finally {
      setModelsLoading(false);
    }
  }, [isFixtureMode, modelTypeFilter, modelSearchApplied]);

  const loadCriteria = useCallback(async () => {
    if (isFixtureMode) {
      return;
    }
    setCriteriaLoading(true);
    setCriteriaError('');
    try {
      const res = await catalogAuditApi.listCriteria();
      setCriteriaState(res?.data || { form_code: 'BM-02', total: 0, items: [] });
    } catch (error) {
      setCriteriaError(
        humanizeApiMessage(error?.message || 'Không thể tải danh mục tiêu chí kiểm định.'),
      );
    } finally {
      setCriteriaLoading(false);
    }
  }, [isFixtureMode]);

  const loadAuditLogs = useCallback(async () => {
    if (isFixtureMode || isAuditDateRangeInvalid) {
      return;
    }
    setAuditLoading(true);
    setAuditError('');
    try {
      const res = await catalogAuditApi.listAuditLogs(auditFilters);
      setAuditState(
        res?.data || {
          total: 0,
          page: 1,
          page_size: 20,
          total_pages: 0,
          available_actions: [],
          available_entities: [],
          available_actors: [],
          items: [],
        },
      );
    } catch (error) {
      setAuditError(
        humanizeApiMessage(error?.message || 'Không thể tải nhật ký thao tác hệ thống.'),
      );
    } finally {
      setAuditLoading(false);
    }
  }, [isFixtureMode, isAuditDateRangeInvalid, auditFilters]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      if (activeTab === 'models') {
        loadDeviceModels();
      } else if (activeTab === 'criteria') {
        loadCriteria();
      } else if (activeTab === 'audit') {
        loadAuditLogs();
      }
    }, 0);
    return () => window.clearTimeout(timer);
  }, [activeTab, loadDeviceModels, loadCriteria, loadAuditLogs]);

  // --- Dữ liệu thực tế sau khi áp dụng chế độ DEV fixture (nếu có) ---
  const displayedModels = useMemo(() => {
    if (!isFixtureMode) {
      return modelsState;
    }
    if (!catalogAuditDevFixtures) {
      return { total: 0, items: [] };
    }
    if (dataMode === 'worst') {
      return catalogAuditDevFixtures.WORST_CASE_DEVICE_MODELS;
    }
    if (dataMode === 'one') {
      return catalogAuditDevFixtures.ONE_DEVICE_MODEL;
    }
    return catalogAuditDevFixtures.EMPTY_DEVICE_MODELS;
  }, [catalogAuditDevFixtures, isFixtureMode, dataMode, modelsState]);

  const displayedCriteriaSource = useMemo(() => {
    if (!isFixtureMode) {
      return criteriaState;
    }
    if (!catalogAuditDevFixtures) {
      return { form_code: 'BM-02', total: 0, items: [] };
    }
    if (dataMode === 'worst') {
      return catalogAuditDevFixtures.WORST_CASE_CRITERIA;
    }
    if (dataMode === 'one') {
      return catalogAuditDevFixtures.ONE_CRITERION;
    }
    return catalogAuditDevFixtures.EMPTY_CRITERIA;
  }, [catalogAuditDevFixtures, isFixtureMode, dataMode, criteriaState]);

  const criteriaGroupOptions = useMemo(() => {
    const groups = [];
    const seen = new Set();
    (displayedCriteriaSource.items || []).forEach((item) => {
      if (item.group_name && !seen.has(item.group_name)) {
        seen.add(item.group_name);
        groups.push(item.group_name);
      }
    });
    return [
      { value: 'ALL', label: 'Tất cả nhóm' },
      ...groups.map((name) => ({ value: name, label: name })),
    ];
  }, [displayedCriteriaSource.items]);

  const filteredCriteriaItems = useMemo(() => {
    const keyword = criteriaSearch.trim().toLowerCase();
    return (displayedCriteriaSource.items || []).filter((item) => {
      if (criteriaGroupFilter !== 'ALL' && item.group_name !== criteriaGroupFilter) {
        return false;
      }
      if (criteriaPriorityFilter === 'CRITICAL' && !item.is_critical) {
        return false;
      }
      if (criteriaPriorityFilter === 'STANDARD' && item.is_critical) {
        return false;
      }
      if (keyword) {
        const hay = `${item.criteria_name} ${item.pass_standard} ${item.group_name} ${formatOrderCode(item.display_order)}`.toLowerCase();
        return hay.includes(keyword);
      }
      return true;
    });
  }, [
    displayedCriteriaSource.items,
    criteriaGroupFilter,
    criteriaPriorityFilter,
    criteriaSearch,
  ]);

  const displayedAudit = useMemo(() => {
    if (!isFixtureMode) {
      return auditState;
    }
    if (!catalogAuditDevFixtures) {
      return { total: 0, items: [], available_actions: [], available_entities: [] };
    }
    if (dataMode === 'worst') {
      return catalogAuditDevFixtures.WORST_CASE_AUDIT_LOGS;
    }
    if (dataMode === 'one') {
      return catalogAuditDevFixtures.ONE_AUDIT_LOG;
    }
    return catalogAuditDevFixtures.EMPTY_AUDIT_LOGS;
  }, [auditState, catalogAuditDevFixtures, dataMode, isFixtureMode]);

  const auditActionOptions = useMemo(
    () =>
      (displayedAudit.available_actions || []).map((code) => ({
        value: code,
        label: getAuditActionMeta(code).label,
      })),
    [displayedAudit.available_actions],
  );

  const auditEntityOptions = useMemo(
    () =>
      (displayedAudit.available_entities || []).map((entity) => ({
        value: entity,
        label: getAuditEntityLabel(entity),
      })),
    [displayedAudit.available_entities],
  );

  const auditActorOptions = useMemo(
    () =>
      (displayedAudit.available_actors || []).map((actor) => ({
        value: actor.user_id,
        label: `${actor.full_name} (@${actor.username})`,
      })),
    [displayedAudit.available_actors],
  );

  const hasActiveAuditFilters = Boolean(
    auditFilters.action ||
      auditFilters.entityName ||
      auditFilters.actorId ||
      auditFilters.dateFrom ||
      auditFilters.dateTo ||
      auditFilters.search,
  );

  // --- Handlers ---
  const handleTabChange = (nextTab) => {
    const nextParams = new URLSearchParams(searchParams);
    nextParams.set('tab', nextTab);
    setSearchParams(nextParams, { replace: true });
  };

  const handleDataModeChange = (nextMode) => {
    const nextParams = new URLSearchParams(searchParams);
    if (nextMode === 'live') {
      nextParams.delete('data');
    } else {
      nextParams.set('data', nextMode);
    }
    setSearchParams(nextParams, { replace: true });
  };

  const handleRefreshCurrentTab = () => {
    if (isFixtureMode) {
      return;
    }
    if (activeTab === 'models') {
      loadDeviceModels();
    } else if (activeTab === 'criteria') {
      loadCriteria();
    } else {
      loadAuditLogs();
    }
  };

  const handleOpenCreateModel = () => {
    setEditingModel(null);
    setModelModalOpen(true);
  };

  const handleOpenEditModel = (record) => {
    setEditingModel(record);
    setModelModalOpen(true);
  };

  const handleModelSaved = (savedModel, isEditMode) => {
    setModelModalOpen(false);
    setEditingModel(null);
      const label = savedModel
        ? `${formatModelDisplayName(savedModel.brand, savedModel.model_name)} ${savedModel.storage_capacity}`
        : 'dòng máy';
    message.success(
      isEditMode ? `Đã cập nhật ${label}.` : `Đã thêm mới ${label} vào danh mục.`,
    );
    loadDeviceModels();
  };

  const handleOpenEditCriterion = (record) => {
    setEditingCriterion(record);
    setCriterionModalOpen(true);
  };

  const handleCriterionSaved = (savedCriterion) => {
    setCriterionModalOpen(false);
    setEditingCriterion(null);
    const orderText = savedCriterion ? formatOrderCode(savedCriterion.display_order) : '';
    message.success(
      orderText
        ? `Đã lưu cấu hình tiêu chí ${orderText}.`
        : 'Đã lưu cấu hình tiêu chí kiểm định.',
    );
    loadCriteria();
  };

  const handleResetAuditFilters = () => {
    setAuditSearchInput('');
    setAuditFilters({
      action: undefined,
      entityName: undefined,
      actorId: undefined,
      dateFrom: '',
      dateTo: '',
      search: '',
      page: 1,
      pageSize: 20,
    });
  };

  // --- Columns Desktop ---
  const modelColumns = [
    {
      title: 'Dòng máy',
      key: 'model',
      render: (_, record) => (
        <div style={{ minWidth: 0 }}>
          <div className="catalog-primary-cell">
            {formatModelDisplayName(record.brand, record.model_name)}
          </div>
          <Text type="secondary" style={{ fontSize: 12.5 }}>
            Hãng {record.brand}
          </Text>
        </div>
      ),
    },
    {
      title: 'Loại thiết bị',
      dataIndex: 'device_type',
      key: 'device_type',
      width: 170,
      render: (value) => {
        const meta = DEVICE_TYPE_META[value] || { label: 'Thiết bị', tagColor: 'default' };
        return (
          <Tag color={meta.tagColor} style={{ margin: 0, whiteSpace: 'nowrap' }}>
            {meta.label}
          </Tag>
        );
      },
    },
    {
      title: 'Dung lượng',
      dataIndex: 'storage_capacity',
      key: 'storage_capacity',
      width: 140,
      render: (value) => <span className="mono-code">{value}</span>,
    },
    {
      title: 'Giá tham chiếu',
      dataIndex: 'base_market_price',
      key: 'base_market_price',
      align: 'right',
      width: 180,
      render: (value) => (
        <span className="tabular-nums" style={{ fontWeight: 700, color: '#0F172A' }}>
          {formatVnd(value)}
        </span>
      ),
    },
    {
      title: 'Cập nhật gần nhất',
      dataIndex: 'updated_at',
      key: 'updated_at',
      width: 160,
      render: (value) => (
        <Text type="secondary" className="tabular-nums" style={{ fontSize: 13 }}>
          {formatDateTimeVi(value)}
        </Text>
      ),
    },
    {
      title: 'Thao tác',
      key: 'actions',
      align: 'right',
      width: 124,
      render: (_, record) => (
        <Button
          size="small"
          icon={<Pencil size={14} />}
          disabled={isFixtureMode}
          onClick={() => handleOpenEditModel(record)}
        >
          Chỉnh sửa
        </Button>
      ),
    },
  ];

  const criteriaColumns = [
    {
      title: 'Mục',
      dataIndex: 'display_order',
      key: 'display_order',
      width: 72,
      render: (value) => (
        <span className="mono-nowrap" style={{ fontWeight: 700, color: '#0F766E' }}>
          {formatOrderCode(value)}
        </span>
      ),
    },
    {
      title: 'Tiêu chí & tiêu chuẩn đạt',
      key: 'criteria_name',
      render: (_, record) => (
        <div style={{ minWidth: 0 }}>
          <div className="catalog-primary-cell">{record.criteria_name}</div>
          <div className="catalog-secondary-cell">{record.pass_standard}</div>
        </div>
      ),
    },
    {
      title: 'Nhóm',
      dataIndex: 'group_name',
      key: 'group_name',
      width: 150,
      render: (value) => (
        <Tag color="default" style={{ margin: 0, whiteSpace: 'nowrap' }}>
          {value}
        </Tag>
      ),
    },
    {
      title: 'Khung điểm trừ',
      key: 'deduction',
      width: 150,
      render: (_, record) => (
        <span className="tabular-nums" style={{ fontWeight: 600, color: '#0F172A', whiteSpace: 'nowrap' }}>
          {record.min_deduction} – {record.max_deduction} điểm
        </span>
      ),
    },
    {
      title: 'Phân loại',
      dataIndex: 'is_critical',
      key: 'is_critical',
      width: 126,
      render: (isCritical) =>
        isCritical ? (
          <span
            className="status-pill status-pill--sm"
            style={{
              backgroundColor: '#FEF2F2',
              borderColor: '#FECACA',
              color: '#B91C1C',
            }}
          >
            Điểm liệt
          </span>
        ) : (
          <span
            className="status-pill status-pill--sm"
            style={{
              backgroundColor: '#F8FAFC',
              borderColor: '#CBD5E1',
              color: '#475569',
            }}
          >
            Tiêu chuẩn
          </span>
        ),
    },
    {
      title: 'Thao tác',
      key: 'actions',
      align: 'right',
      width: 124,
      render: (_, record) => (
        <Button
          size="small"
          icon={<Pencil size={14} />}
          disabled={isFixtureMode}
          onClick={() => handleOpenEditCriterion(record)}
        >
          Chỉnh sửa
        </Button>
      ),
    },
  ];

  const auditColumns = [
    {
      title: 'Thời gian',
      dataIndex: 'created_at',
      key: 'created_at',
      width: 154,
      render: (value) => (
        <Text className="tabular-nums" style={{ fontSize: 13, color: '#334155', whiteSpace: 'nowrap' }}>
          {formatDateTimeVi(value)}
        </Text>
      ),
    },
    {
      title: 'Nhân sự',
      key: 'actor',
      width: 220,
      render: (_, record) => {
        const roleMeta = ROLE_META[record.actor_role] || { label: 'Nhân sự' };
        return (
          <div style={{ minWidth: 0 }}>
            <div className="catalog-primary-cell">{record.actor_full_name}</div>
            <Text
              type="secondary"
              style={{ fontSize: 12.5, overflowWrap: 'anywhere', wordBreak: 'break-word' }}
            >
              @{record.actor_username} · {roleMeta.label}
            </Text>
          </div>
        );
      },
    },
    {
      title: 'Thao tác',
      dataIndex: 'action',
      key: 'action',
      width: 196,
      render: (actionCode) => <ActionBadge actionCode={actionCode} />,
    },
    {
      title: 'Đối tượng',
      dataIndex: 'entity_name',
      key: 'entity_name',
      width: 156,
      render: (entity) => <Text style={{ fontSize: 13.5 }}>{getAuditEntityLabel(entity)}</Text>,
    },
    {
      title: 'Nội dung thay đổi',
      key: 'summary',
      render: (_, record) => (
        <div className="catalog-audit-summary">{summarizeAuditLogItem(record)}</div>
      ),
    },
    {
      title: 'Chi tiết',
      key: 'actions',
      align: 'right',
      width: 112,
      render: (_, record) => (
        <Button
          size="small"
          icon={<Eye size={14} />}
          onClick={() => setSelectedAuditItem(record)}
        >
          Chi tiết
        </Button>
      ),
    },
  ];

  const isCurrentTabLoading =
    (activeTab === 'models' && modelsLoading) ||
    (activeTab === 'criteria' && criteriaLoading) ||
    (activeTab === 'audit' && auditLoading);

  const renderModelsTab = () => (
    <div className="catalog-tab-panel">
      <div className="catalog-filter-bar">
        <Input
          allowClear
          prefix={<Search size={15} color="#64748B" />}
          placeholder="Tìm theo hãng, tên dòng máy hoặc dung lượng..."
          value={modelSearchInput}
          onChange={(e) => {
            const val = e.target.value;
            setModelSearchInput(val);
            if (!val) {
              setModelSearchApplied('');
            }
          }}
          onPressEnter={() => setModelSearchApplied(modelSearchInput.trim())}
          className="catalog-search-input"
        />

        <Select
          value={modelTypeFilter}
          onChange={setModelTypeFilter}
          options={DEVICE_TYPE_FILTER_OPTIONS}
          className="catalog-select-filter"
          aria-label="Lọc theo loại thiết bị"
        />

        <Button onClick={() => setModelSearchApplied(modelSearchInput.trim())}>Tìm kiếm</Button>

        {(modelTypeFilter !== 'ALL' || modelSearchApplied) && (
          <Button
            icon={<X size={14} />}
            onClick={() => {
              setModelTypeFilter('ALL');
              setModelSearchInput('');
              setModelSearchApplied('');
            }}
          >
            Xóa lọc
          </Button>
        )}

        <div className="catalog-filter-spacer" />

        <Button
          type="primary"
          icon={<Plus size={15} />}
          disabled={isFixtureMode}
          onClick={handleOpenCreateModel}
          style={{ minHeight: 38 }}
        >
          Thêm dòng máy
        </Button>
      </div>

      {modelsError ? (
        <Alert
          type="error"
          showIcon
          title={modelsError}
          action={
            <Button size="small" onClick={loadDeviceModels}>
              Thử lại
            </Button>
          }
        />
      ) : null}

      {modelsLoading && displayedModels.items.length === 0 ? (
        <div className="catalog-skeleton-box">
          <Skeleton active paragraph={{ rows: 5 }} />
        </div>
      ) : displayedModels.items.length === 0 ? (
        <div className="catalog-empty-box">
          <Empty
            image={Empty.PRESENTED_IMAGE_SIMPLE}
            description="Chưa tìm thấy dòng máy phù hợp với bộ lọc hiện tại."
          />
        </div>
      ) : (
        <>
          <div className="catalog-desktop-table">
            <Table
              rowKey="model_id"
              columns={modelColumns}
              dataSource={displayedModels.items}
              loading={modelsLoading}
              pagination={{ pageSize: 15, showSizeChanger: false, hideOnSinglePage: true }}
              size="middle"
            />
          </div>

          <div className="catalog-mobile-list">
            {displayedModels.items.map((record) => {
              const typeMeta = DEVICE_TYPE_META[record.device_type] || {
                label: 'Thiết bị',
                tagColor: 'default',
              };
              return (
                <article key={record.model_id} className="catalog-mobile-card">
                  <div className="catalog-mobile-card-top">
                    <div style={{ minWidth: 0 }}>
                      <div className="catalog-primary-cell">
                        {formatModelDisplayName(record.brand, record.model_name)}
                      </div>
                      <div className="catalog-mobile-sub-tags">
                        <Tag color={typeMeta.tagColor} style={{ margin: 0 }}>
                          {typeMeta.label}
                        </Tag>
                        <span className="mono-code" style={{ fontSize: 12.5, color: '#475569' }}>
                          {record.storage_capacity}
                        </span>
                      </div>
                    </div>
                  </div>

                  <div className="catalog-mobile-card-meta">
                    <div>
                      <span className="catalog-mobile-meta-label">Giá tham chiếu</span>
                      <strong className="tabular-nums" style={{ fontSize: 15, color: '#0F172A' }}>
                        {formatVnd(record.base_market_price)}
                      </strong>
                    </div>
                    <div style={{ textAlign: 'right' }}>
                      <span className="catalog-mobile-meta-label">Cập nhật</span>
                      <span className="tabular-nums" style={{ fontSize: 12.5, color: '#475569' }}>
                        {formatDateTimeVi(record.updated_at)}
                      </span>
                    </div>
                  </div>

                  <Button
                    block
                    icon={<Pencil size={15} />}
                    disabled={isFixtureMode}
                    onClick={() => handleOpenEditModel(record)}
                    style={{ minHeight: 44 }}
                  >
                    Chỉnh sửa dòng máy
                  </Button>
                </article>
              );
            })}
          </div>
        </>
      )}
    </div>
  );

  const renderCriteriaTab = () => (
    <div className="catalog-tab-panel">
      <div className="catalog-filter-bar">
        <Input
          allowClear
          prefix={<Search size={15} color="#64748B" />}
          placeholder="Tìm theo tên tiêu chí, tiêu chuẩn đạt hoặc nhóm..."
          value={criteriaSearch}
          onChange={(e) => setCriteriaSearch(e.target.value)}
          className="catalog-search-input"
        />

        <Select
          value={criteriaGroupFilter}
          onChange={setCriteriaGroupFilter}
          options={criteriaGroupOptions}
          className="catalog-select-filter"
          aria-label="Lọc theo nhóm kiểm định"
        />

        <Select
          value={criteriaPriorityFilter}
          onChange={setCriteriaPriorityFilter}
          options={CRITERIA_PRIORITY_FILTER_OPTIONS}
          className="catalog-select-filter"
          aria-label="Lọc theo phân loại tiêu chí"
        />

        {(criteriaGroupFilter !== 'ALL' ||
          criteriaPriorityFilter !== 'ALL' ||
          criteriaSearch.trim()) && (
          <Button
            icon={<X size={14} />}
            onClick={() => {
              setCriteriaGroupFilter('ALL');
              setCriteriaPriorityFilter('ALL');
              setCriteriaSearch('');
            }}
          >
            Xóa lọc
          </Button>
        )}
      </div>

      {criteriaError ? (
        <Alert
          type="error"
          showIcon
          title={criteriaError}
          action={
            <Button size="small" onClick={loadCriteria}>
              Thử lại
            </Button>
          }
        />
      ) : null}

      {criteriaLoading && filteredCriteriaItems.length === 0 ? (
        <div className="catalog-skeleton-box">
          <Skeleton active paragraph={{ rows: 6 }} />
        </div>
      ) : filteredCriteriaItems.length === 0 ? (
        <div className="catalog-empty-box">
          <Empty
            image={Empty.PRESENTED_IMAGE_SIMPLE}
            description="Không có tiêu chí nào khớp với bộ lọc hiện tại."
          />
        </div>
      ) : (
        <>
          <div className="catalog-desktop-table">
            <Table
              rowKey="criteria_id"
              columns={criteriaColumns}
              dataSource={filteredCriteriaItems}
              loading={criteriaLoading}
              pagination={false}
              size="middle"
            />
          </div>

          <div className="catalog-mobile-list">
            {filteredCriteriaItems.map((record) => (
              <article key={record.criteria_id} className="catalog-mobile-card">
                <div className="catalog-mobile-card-top">
                  <div style={{ minWidth: 0 }}>
                    <div className="catalog-mobile-sub-tags" style={{ marginBottom: 4 }}>
                      <span className="mono-nowrap" style={{ fontWeight: 700, color: '#0F766E' }}>
                        {formatOrderCode(record.display_order)}
                      </span>
                      <Tag color="default" style={{ margin: 0 }}>
                        {record.group_name}
                      </Tag>
                      {record.is_critical ? (
                        <span
                          className="status-pill status-pill--sm"
                          style={{
                            backgroundColor: '#FEF2F2',
                            borderColor: '#FECACA',
                            color: '#B91C1C',
                          }}
                        >
                          Điểm liệt
                        </span>
                      ) : null}
                    </div>
                    <div className="catalog-primary-cell">{record.criteria_name}</div>
                    <div className="catalog-secondary-cell">{record.pass_standard}</div>
                  </div>
                </div>

                <div className="catalog-mobile-card-meta">
                  <div>
                    <span className="catalog-mobile-meta-label">Khung điểm trừ</span>
                    <strong className="tabular-nums" style={{ color: '#0F172A' }}>
                      {record.min_deduction} – {record.max_deduction} điểm
                    </strong>
                  </div>
                  <Button
                    icon={<Pencil size={15} />}
                    disabled={isFixtureMode}
                    onClick={() => handleOpenEditCriterion(record)}
                    style={{ minHeight: 44 }}
                  >
                    Chỉnh sửa
                  </Button>
                </div>
              </article>
            ))}
          </div>
        </>
      )}
    </div>
  );

  const renderAuditTab = () => (
    <div className="catalog-tab-panel">
      <div className="catalog-audit-filters">
        <div className="catalog-audit-filter-row">
          <Input
            allowClear
            prefix={<Search size={15} color="#64748B" />}
            placeholder="Tìm theo nhân sự, mã phiếu, dòng máy hoặc nội dung..."
            value={auditSearchInput}
            onChange={(e) => {
              const val = e.target.value;
              setAuditSearchInput(val);
              if (!val) {
                setAuditFilters((prev) => ({ ...prev, search: '', page: 1 }));
              }
            }}
            onPressEnter={() =>
              setAuditFilters((prev) => ({ ...prev, search: auditSearchInput.trim(), page: 1 }))
            }
            className="catalog-search-input"
          />

          <Select
            allowClear
            placeholder="Tất cả thao tác"
            value={auditFilters.action}
            onChange={(value) => setAuditFilters((prev) => ({ ...prev, action: value, page: 1 }))}
            options={auditActionOptions}
            className="catalog-select-filter"
            aria-label="Lọc theo loại thao tác"
          />

          <Select
            allowClear
            placeholder="Tất cả đối tượng"
            value={auditFilters.entityName}
            onChange={(value) =>
              setAuditFilters((prev) => ({ ...prev, entityName: value, page: 1 }))
            }
            options={auditEntityOptions}
            className="catalog-select-filter"
            aria-label="Lọc theo đối tượng dữ liệu"
          />

          <Select
            allowClear
            showSearch
            optionFilterProp="label"
            placeholder="Tất cả nhân sự"
            value={auditFilters.actorId}
            onChange={(value) => setAuditFilters((prev) => ({ ...prev, actorId: value, page: 1 }))}
            options={auditActorOptions}
            className="catalog-select-filter"
            aria-label="Lọc theo nhân sự thực hiện"
          />
        </div>

        <div className="catalog-audit-date-row">
          <label className="dashboard-date-field">
            <span>Từ ngày</span>
            <input
              type="date"
              className="dashboard-date-input"
              value={auditFilters.dateFrom}
              onChange={(e) =>
                setAuditFilters((prev) => ({ ...prev, dateFrom: e.target.value, page: 1 }))
              }
            />
          </label>

          <label className="dashboard-date-field">
            <span>Đến ngày</span>
            <input
              type="date"
              className="dashboard-date-input"
              value={auditFilters.dateTo}
              onChange={(e) =>
                setAuditFilters((prev) => ({ ...prev, dateTo: e.target.value, page: 1 }))
              }
            />
          </label>

          <Button
            onClick={() =>
              setAuditFilters((prev) => ({ ...prev, search: auditSearchInput.trim(), page: 1 }))
            }
          >
            Tìm kiếm
          </Button>

          {hasActiveAuditFilters ? (
            <Button icon={<X size={14} />} onClick={handleResetAuditFilters}>
              Xóa lọc
            </Button>
          ) : null}
        </div>

        {isAuditDateRangeInvalid ? (
          <Alert
            type="warning"
            showIcon
            title="Ngày bắt đầu không được lớn hơn ngày kết thúc. Hãy chọn lại khoảng ngày hợp lệ."
          />
        ) : null}
      </div>

      {auditError ? (
        <Alert
          type="error"
          showIcon
          title={auditError}
          action={
            <Button size="small" onClick={loadAuditLogs}>
              Thử lại
            </Button>
          }
        />
      ) : null}

      {auditLoading && displayedAudit.items.length === 0 ? (
        <div className="catalog-skeleton-box">
          <Skeleton active paragraph={{ rows: 6 }} />
        </div>
      ) : displayedAudit.items.length === 0 ? (
        <div className="catalog-empty-box">
          <Empty
            image={Empty.PRESENTED_IMAGE_SIMPLE}
            description="Chưa có bản ghi nhật ký nào khớp với bộ lọc hiện tại."
          />
        </div>
      ) : (
        <>
          <div className="catalog-desktop-table">
            <Table
              rowKey="log_id"
              columns={auditColumns}
              dataSource={displayedAudit.items}
              loading={auditLoading}
              pagination={false}
              size="middle"
            />
          </div>

          <div className="catalog-mobile-list">
            {displayedAudit.items.map((record) => {
              const roleMeta = ROLE_META[record.actor_role] || { label: 'Nhân sự' };
              return (
                <article key={record.log_id} className="catalog-mobile-card">
                  <div className="catalog-mobile-card-top">
                    <ActionBadge actionCode={record.action} />
                    <Text type="secondary" className="tabular-nums" style={{ fontSize: 12.5 }}>
                      {formatDateTimeVi(record.created_at)}
                    </Text>
                  </div>

                  <div className="catalog-audit-summary">{summarizeAuditLogItem(record)}</div>

                  <div className="catalog-mobile-card-meta">
                    <div style={{ minWidth: 0 }}>
                      <div className="catalog-primary-cell" style={{ fontSize: 13.5 }}>
                        {record.actor_full_name}
                      </div>
                      <Text type="secondary" style={{ fontSize: 12 }}>
                        @{record.actor_username} · {roleMeta.label} ·{' '}
                        {getAuditEntityLabel(record.entity_name)}
                      </Text>
                    </div>
                  </div>

                  <Button
                    block
                    icon={<Eye size={15} />}
                    onClick={() => setSelectedAuditItem(record)}
                    style={{ minHeight: 44 }}
                  >
                    Xem chi tiết thay đổi
                  </Button>
                </article>
              );
            })}
          </div>

          {displayedAudit.total > displayedAudit.page_size ? (
            <div className="catalog-pagination-row">
              <Pagination
                current={displayedAudit.page}
                pageSize={displayedAudit.page_size}
                total={displayedAudit.total}
                showSizeChanger={false}
                onChange={(nextPage) =>
                  setAuditFilters((prev) => ({ ...prev, page: nextPage }))
                }
              />
            </div>
          ) : null}
        </>
      )}
    </div>
  );

  const tabItems = [
    {
      key: 'models',
      label: (
        <span className="catalog-tab-label">
          <Smartphone size={15} aria-hidden="true" />
          <span>Dòng máy</span>
        </span>
      ),
      children: renderModelsTab(),
    },
    {
      key: 'criteria',
      label: (
        <span className="catalog-tab-label">
          <ClipboardCheck size={15} aria-hidden="true" />
          <span>25 tiêu chí</span>
        </span>
      ),
      children: renderCriteriaTab(),
    },
    {
      key: 'audit',
      label: (
        <span className="catalog-tab-label">
          <FileClock size={15} aria-hidden="true" />
          <span>Nhật ký</span>
        </span>
      ),
      children: renderAuditTab(),
    },
  ];

  return (
    <div className="catalog-page-root">
      <div className="catalog-page-header">
        <div style={{ minWidth: 0 }}>
          <Title level={3} style={{ margin: 0, color: '#0F172A' }}>
            Nhật ký &amp; Danh mục
          </Title>
          <Text type="secondary" style={{ display: 'block', marginTop: 4 }}>
            Quản trị giá tham chiếu dòng máy, khung điểm 25 tiêu chí kiểm định và đối soát nhật ký thao tác.
          </Text>
        </div>

        <Button
          icon={<RefreshCw size={15} />}
          loading={isCurrentTabLoading}
          disabled={isFixtureMode}
          onClick={handleRefreshCurrentTab}
          style={{ minHeight: 40 }}
        >
          Làm mới
        </Button>
      </div>

      {import.meta.env.DEV ? (
        <div className="dashboard-dev-bar">
          <Text type="secondary" style={{ fontSize: 12.5, whiteSpace: 'nowrap' }}>
            Chế độ kiểm thử dữ liệu:
          </Text>
          <div className="intake-segmented-wrap">
            <Segmented
              size="small"
              options={DEV_BREAKUI_OPTIONS}
              value={dataMode}
              onChange={handleDataModeChange}
            />
          </div>
        </div>
      ) : null}

      <div className="catalog-card-shell">
        <Tabs
          activeKey={activeTab}
          onChange={handleTabChange}
          items={tabItems}
          destroyOnHidden={false}
        />
      </div>

      <DeviceModelFormModal
        open={modelModalOpen}
        editingModel={editingModel}
        onCancel={() => {
          setModelModalOpen(false);
          setEditingModel(null);
        }}
        onSuccess={handleModelSaved}
      />

      <CriterionEditModal
        open={criterionModalOpen}
        criterion={editingCriterion}
        onCancel={() => {
          setCriterionModalOpen(false);
          setEditingCriterion(null);
        }}
        onSuccess={handleCriterionSaved}
      />

      <AuditLogDetailModal
        open={Boolean(selectedAuditItem)}
        item={selectedAuditItem}
        onCancel={() => setSelectedAuditItem(null)}
      />
    </div>
  );
}
