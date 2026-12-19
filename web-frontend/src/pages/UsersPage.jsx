import {
  Alert,
  App as AntApp,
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
  Lock,
  Pencil,
  Plus,
  RefreshCw,
  Search,
  Shield,
  ShieldCheck,
  Unlock,
  UserCheck,
  UserX,
  Users,
} from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';

import { usersApi } from '../api/usersApi';
import { UserFormModal } from '../components/users/UserFormModal';
import { formatDateTimeVi, humanizeApiMessage } from '../constants/deviceMeta';
import { ROLE_META } from '../constants/navigation';
import { useAuth } from '../context/authContextStore';
import { useDevFixtureModule } from '../hooks/useDevFixtureModule';

const loadUsersDevFixtures = () =>
  import.meta.env.DEV ? import('../components/users/usersDevFixtures') : Promise.resolve(null);

const DEV_BREAKUI_OPTIONS = [
  { label: 'Dữ liệu thật', value: 'live' },
  { label: 'Tên dài & nhiều trạng thái', value: 'worst' },
  { label: 'Danh sách rỗng', value: 'empty' },
  { label: 'Một tài khoản', value: 'one' },
];

const ROLE_FILTER_ORDER = ['ADMIN', 'SALESPERSON', 'TECHNICIAN'];

const ROLE_AVATAR_STYLES = {
  ADMIN: { bg: '#CCFBF1', text: '#0F766E', border: '#99F6E4', platform: 'Web quản trị' },
  SALESPERSON: { bg: '#E0F2FE', text: '#0369A1', border: '#BAE6FD', platform: 'Web quản trị' },
  TECHNICIAN: { bg: '#FEF3C7', text: '#B45309', border: '#FDE68A', platform: 'Ứng dụng Android' },
};

function extractFirstGrapheme(word) {
  if (!word) {
    return '';
  }
  if (typeof Intl !== 'undefined' && typeof Intl.Segmenter === 'function') {
    const segmenter = new Intl.Segmenter('vi', { granularity: 'grapheme' });
    const first = segmenter.segment(word)[Symbol.iterator]().next();
    return first?.value?.segment || '';
  }
  return Array.from(word)[0] || '';
}

function getUserInitials(fullName, username) {
  const withoutQualifiers = String(fullName || '')
    .replace(/\s*\([^)]*\)/g, ' ')
    .replace(/\s*[—–-]\s+.*$/, ' ')
    .replace(/[—–\-()[\]]+/g, ' ')
    .trim();
  const words = withoutQualifiers.split(/\s+/).filter(Boolean);
  if (words.length >= 2) {
    return `${extractFirstGrapheme(words[0])}${extractFirstGrapheme(words[words.length - 1])}`.toUpperCase();
  }
  if (words.length === 1) {
    return extractFirstGrapheme(words[0]).toUpperCase();
  }
  const fallback = extractFirstGrapheme(String(username || '').trim()).toUpperCase();
  return fallback || '?';
}

function RoleBadge({ roleKey, isRootAdmin }) {
  if (isRootAdmin) {
    return (
      <span
        className="status-pill status-pill--sm"
        style={{
          backgroundColor: '#CCFBF1',
          borderColor: '#5EEAD4',
          color: '#115E59',
        }}
      >
        <ShieldCheck size={12} aria-hidden="true" />
        Quản trị gốc
      </span>
    );
  }
  const meta = ROLE_META[roleKey] || { label: 'Nhân sự', tagColor: 'default' };
  return (
    <Tag color={meta.tagColor} style={{ margin: 0, whiteSpace: 'nowrap' }}>
      {meta.label}
    </Tag>
  );
}

function AccountStatusPill({ isActive }) {
  if (isActive) {
    return (
      <span
        className="status-pill"
        style={{
          backgroundColor: '#ECFDF5',
          borderColor: '#A7F3D0',
          color: '#15803D',
        }}
      >
        <span className="status-pill-dot" style={{ backgroundColor: '#16A34A' }} />
        Đang hoạt động
      </span>
    );
  }
  return (
    <span
      className="status-pill"
      style={{
        backgroundColor: '#FEF2F2',
        borderColor: '#FECACA',
        color: '#B91C1C',
      }}
    >
      <span className="status-pill-dot" style={{ backgroundColor: '#DC2626' }} />
      Đã khóa
    </span>
  );
}

function UserIdentityCell({ record, isCurrentUser }) {
  const palette = ROLE_AVATAR_STYLES[record.role] || {
    bg: '#F1F5F9',
    text: '#334155',
    border: '#CBD5E1',
  };
  const initials = getUserInitials(record.full_name, record.username);

  return (
    <div style={{ display: 'flex', alignItems: 'flex-start', gap: 10, minWidth: 0 }}>
      <div
        aria-hidden="true"
        style={{
          width: 36,
          height: 36,
          borderRadius: '50%',
          backgroundColor: palette.bg,
          border: `1px solid ${palette.border}`,
          color: palette.text,
          fontSize: 13,
          fontWeight: 700,
          display: 'inline-flex',
          alignItems: 'center',
          justifyContent: 'center',
          flexShrink: 0,
          marginTop: 1,
        }}
      >
        {initials}
      </div>

      <div style={{ minWidth: 0, flex: 1 }}>
        <div
          style={{
            display: 'flex',
            flexWrap: 'wrap',
            alignItems: 'center',
            gap: 6,
          }}
        >
          <span
            style={{
              fontWeight: 600,
              color: 'var(--text-primary)',
              fontSize: 14,
              lineHeight: 1.4,
              overflowWrap: 'anywhere',
            }}
          >
            {record.full_name}
          </span>
          {isCurrentUser ? (
            <Tag
              color="cyan"
              style={{ margin: 0, fontSize: 11.5, lineHeight: '18px', flexShrink: 0 }}
            >
              Bạn
            </Tag>
          ) : null}
        </div>
        <div
          className="mono-code"
          style={{
            fontSize: 12.5,
            color: 'var(--text-secondary)',
            marginTop: 2,
          }}
        >
          @{record.username}
        </div>
      </div>
    </div>
  );
}

export function UsersPage() {
  const { message } = AntApp.useApp();
  const { user: currentUser } = useAuth();
  const isCurrentUserRootAdmin = Boolean(currentUser?.is_root_admin);
  const [searchParams, setSearchParams] = useSearchParams();

  const rawDataParam = import.meta.env.DEV ? searchParams.get('data') || 'live' : 'live';
  const devDataMode = ['live', 'worst', 'empty', 'one'].includes(rawDataParam)
    ? rawDataParam
    : 'live';
  const showDevSwitcher = import.meta.env.DEV && searchParams.get('dev') === '1';
  const usersDevFixtures = useDevFixtureModule(devDataMode !== 'live', loadUsersDevFixtures);
  const worstCaseUsersList = useMemo(
    () => (import.meta.env.DEV ? usersDevFixtures?.WORST_CASE_USERS_LIST || [] : []),
    [usersDevFixtures],
  );

  const urlSearch = searchParams.get('q') || '';
  const activeRole = ROLE_FILTER_ORDER.includes(searchParams.get('role'))
    ? searchParams.get('role')
    : '';
  const activeStatus = ['active', 'inactive'].includes(searchParams.get('status'))
    ? searchParams.get('status')
    : '';
  const pageParam = Math.max(1, Number(searchParams.get('page') || 1) || 1);
  const pageSizeParam = [10, 20, 50].includes(Number(searchParams.get('pageSize')))
    ? Number(searchParams.get('pageSize'))
    : 20;

  const [searchInput, setSearchInput] = useState(urlSearch);
  const [listState, setListState] = useState({
    loading: true,
    items: [],
    total: 0,
    allTotal: 0,
    activeCount: 0,
    inactiveCount: 0,
    roleCounts: { ADMIN: 0, SALESPERSON: 0, TECHNICIAN: 0 },
    error: null,
  });

  const [devUsersList, setDevUsersList] = useState(null);
  const [modalState, setModalState] = useState({ open: false, user: null });
  const [confirmToggleUserId, setConfirmToggleUserId] = useState(null);
  const [togglingUserId, setTogglingUserId] = useState(null);

  useEffect(() => {
    setSearchInput(urlSearch);
  }, [urlSearch]);

  useEffect(() => {
    const resetTimer = window.setTimeout(() => {
      setDevUsersList(null);
      setConfirmToggleUserId(null);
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

  const fetchUsers = useCallback(async () => {
    if (devDataMode !== 'live') {
      return;
    }
    setListState((prev) => ({ ...prev, loading: true, error: null }));
    try {
      const isActiveParam =
        activeStatus === 'active' ? true : activeStatus === 'inactive' ? false : undefined;
      const res = await usersApi.listUsers(
        {
          role: activeRole || undefined,
          isActive: isActiveParam,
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
        allTotal: Number(res.data?.all_total ?? res.data?.total ?? 0),
        activeCount: Number(res.data?.active_count ?? 0),
        inactiveCount: Number(res.data?.inactive_count ?? 0),
        roleCounts: {
          ADMIN: Number(res.data?.role_counts?.ADMIN ?? 0),
          SALESPERSON: Number(res.data?.role_counts?.SALESPERSON ?? 0),
          TECHNICIAN: Number(res.data?.role_counts?.TECHNICIAN ?? 0),
        },
        error: null,
      });
    } catch (err) {
      setListState((prev) => ({
        ...prev,
        loading: false,
        error: humanizeApiMessage(err.message) || 'Chưa tải được danh sách tài khoản nhân sự.',
      }));
    }
  }, [activeRole, activeStatus, devDataMode, pageParam, pageSizeParam, urlSearch]);

  useEffect(() => {
    if (devDataMode !== 'live') {
      return undefined;
    }
    const timer = window.setTimeout(() => {
      fetchUsers();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [devDataMode, fetchUsers]);

  const displayedResult = useMemo(() => {
    if (devDataMode === 'empty') {
      return {
        items: [],
        total: 0,
        allTotal: 0,
        activeCount: 0,
        inactiveCount: 0,
        roleCounts: { ADMIN: 0, SALESPERSON: 0, TECHNICIAN: 0 },
      };
    }

    if (devDataMode === 'live') {
      return {
        items: listState.items,
        total: listState.total,
        allTotal: listState.allTotal,
        activeCount: listState.activeCount,
        inactiveCount: listState.inactiveCount,
        roleCounts: listState.roleCounts,
      };
    }

    const baseList =
      devUsersList ||
      (devDataMode === 'one' ? worstCaseUsersList.slice(0, 1) : worstCaseUsersList);
    const activeCount = baseList.filter((u) => u.is_active).length;
    const inactiveCount = baseList.length - activeCount;
    const roleCounts = { ADMIN: 0, SALESPERSON: 0, TECHNICIAN: 0 };
    for (const item of baseList) {
      if (item.role in roleCounts) {
        roleCounts[item.role] += 1;
      }
    }

    const keyword = urlSearch.trim().toLowerCase();
    const filtered = baseList.filter((item) => {
      if (activeRole && item.role !== activeRole) {
        return false;
      }
      if (activeStatus === 'active' && !item.is_active) {
        return false;
      }
      if (activeStatus === 'inactive' && item.is_active) {
        return false;
      }
      if (keyword) {
        const hay = `${item.username} ${item.full_name}`.toLowerCase();
        if (!hay.includes(keyword)) {
          return false;
        }
      }
      return true;
    });

    return {
      items: filtered,
      total: filtered.length,
      allTotal: baseList.length,
      activeCount,
      inactiveCount,
      roleCounts,
    };
  }, [activeRole, activeStatus, devDataMode, devUsersList, listState, urlSearch, worstCaseUsersList]);

  const hasActiveFilters = Boolean(urlSearch || activeRole || activeStatus);

  const handleClearFilters = useCallback(() => {
    setSearchInput('');
    updateQueryParams({
      q: null,
      role: null,
      status: null,
      page: 1,
    });
  }, [updateQueryParams]);

  const handleUserSaved = useCallback(
    async (savedUser) => {
      if (devDataMode !== 'live') {
        const seed =
          devUsersList ||
          (devDataMode === 'one' ? worstCaseUsersList.slice(0, 1) : worstCaseUsersList);
        const exists = seed.some((item) => item.user_id === savedUser.user_id);
        setDevUsersList(
          exists
            ? seed.map((item) => (item.user_id === savedUser.user_id ? savedUser : item))
            : [savedUser, ...seed],
        );
        return;
      }
      await fetchUsers();
    },
    [devDataMode, devUsersList, fetchUsers, worstCaseUsersList],
  );

  const handleConfirmToggleStatus = useCallback(
    async (record) => {
      const nextActive = !record.is_active;
      setTogglingUserId(record.user_id);

      try {
        if (devDataMode !== 'live') {
          const seed =
            devUsersList ||
            (devDataMode === 'one' ? worstCaseUsersList.slice(0, 1) : worstCaseUsersList);
          setDevUsersList(
            seed.map((item) =>
              item.user_id === record.user_id ? { ...item, is_active: nextActive } : item,
            ),
          );
          message.success(
            nextActive
              ? `Đã mở khóa tài khoản ${record.full_name} (chế độ xem thử).`
              : `Đã khóa tài khoản ${record.full_name} (chế độ xem thử).`,
          );
          setConfirmToggleUserId(null);
          return;
        }

        await usersApi.updateUser(record.user_id, { is_active: nextActive });
        message.success(
          nextActive
            ? `Đã mở khóa tài khoản ${record.full_name}.`
            : `Đã khóa tài khoản ${record.full_name} — nhân sự này sẽ không thể đăng nhập.`,
        );
        setConfirmToggleUserId(null);
        await fetchUsers();
      } catch (err) {
        message.error(
          humanizeApiMessage(err.message) || 'Không thể cập nhật trạng thái tài khoản lúc này.',
        );
      } finally {
        setTogglingUserId(null);
      }
    },
    [devDataMode, devUsersList, fetchUsers, message, worstCaseUsersList],
  );

  const renderRowActions = useCallback(
    (record, isMobile = false) => {
      const isSelf = Boolean(currentUser?.user_id && record.user_id === currentUser.user_id);
      const isTargetRoot = Boolean(record.is_root_admin);
      const isTargetAdmin = record.role === 'ADMIN';
      const canEdit = isCurrentUserRootAdmin || isSelf || !isTargetAdmin;
      const canToggle = !isSelf && !isTargetRoot && (isCurrentUserRootAdmin || !isTargetAdmin);

      if (!canEdit && !canToggle) {
        return (
          <span
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: 5,
              fontSize: 12.5,
              color: 'var(--text-muted)',
              whiteSpace: 'nowrap',
            }}
          >
            <Shield size={13} aria-hidden="true" />
            {isTargetRoot ? 'Được bảo vệ' : 'Chỉ Quản trị gốc'}
          </span>
        );
      }

      const isConfirming = confirmToggleUserId === record.user_id;
      const isBusy = togglingUserId === record.user_id;

      if (isConfirming && canToggle) {
        return (
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, alignItems: 'center' }}>
            <Button
              size={isMobile ? 'middle' : 'small'}
              type="primary"
              danger={record.is_active}
              loading={isBusy}
              onClick={() => handleConfirmToggleStatus(record)}
              className={isMobile ? 'app-touch-target' : undefined}
              style={{ fontWeight: 600 }}
            >
              {record.is_active ? 'Xác nhận khóa' : 'Xác nhận mở khóa'}
            </Button>
            <Button
              size={isMobile ? 'middle' : 'small'}
              disabled={isBusy}
              onClick={() => setConfirmToggleUserId(null)}
              className={isMobile ? 'app-touch-target' : undefined}
            >
              Hủy
            </Button>
          </div>
        );
      }

      return (
        <div
          style={{
            display: 'flex',
            flexWrap: 'wrap',
            gap: 8,
            alignItems: 'center',
          }}
        >
          {canEdit ? (
            <Button
              size={isMobile ? 'middle' : 'small'}
              icon={<Pencil size={13} />}
              onClick={() => {
                setConfirmToggleUserId(null);
                setModalState({ open: true, user: record });
              }}
              className={isMobile ? 'app-touch-target wrap-text-btn' : undefined}
            >
              Sửa
            </Button>
          ) : null}

          {canToggle ? (
            <Button
              size={isMobile ? 'middle' : 'small'}
              danger={record.is_active}
              icon={record.is_active ? <Lock size={13} /> : <Unlock size={13} />}
              onClick={() => setConfirmToggleUserId(record.user_id)}
              className={isMobile ? 'app-touch-target wrap-text-btn' : undefined}
            >
              {record.is_active ? 'Khóa' : 'Mở khóa'}
            </Button>
          ) : null}
        </div>
      );
    },
    [
      confirmToggleUserId,
      currentUser?.user_id,
      handleConfirmToggleStatus,
      isCurrentUserRootAdmin,
      togglingUserId,
    ],
  );

  const columns = useMemo(
    () => [
      {
        title: 'Nhân sự',
        dataIndex: 'full_name',
        key: 'identity',
        width: '31%',
        render: (_, record) => (
          <UserIdentityCell
            record={record}
            isCurrentUser={Boolean(currentUser?.user_id && record.user_id === currentUser.user_id)}
          />
        ),
      },
      {
        title: 'Vai trò & Nền tảng',
        dataIndex: 'role',
        key: 'role',
        width: '20%',
        render: (roleKey, record) => {
          const platform = ROLE_AVATAR_STYLES[roleKey]?.platform || '';
          return (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 4, alignItems: 'flex-start' }}>
              <RoleBadge roleKey={roleKey} isRootAdmin={Boolean(record.is_root_admin)} />
              {platform ? (
                <span style={{ fontSize: 12, color: 'var(--text-muted)' }}>{platform}</span>
              ) : null}
            </div>
          );
        },
      },
      {
        title: 'Trạng thái',
        dataIndex: 'is_active',
        key: 'is_active',
        width: '15%',
        render: (isActive) => <AccountStatusPill isActive={Boolean(isActive)} />,
      },
      {
        title: 'Ngày tạo',
        dataIndex: 'created_at',
        key: 'created_at',
        width: '14%',
        render: (value) => (
          <span
            className="tabular-nums"
            style={{ fontSize: 13, color: 'var(--text-secondary)', whiteSpace: 'nowrap' }}
          >
            {formatDateTimeVi(value)}
          </span>
        ),
      },
      {
        title: 'Thao tác',
        key: 'actions',
        width: '20%',
        render: (_, record) => renderRowActions(record, false),
      },
    ],
    [currentUser?.user_id, renderRowActions],
  );

  const isLoading = devDataMode === 'live' && listState.loading && listState.items.length === 0;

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
            Quản lý tài khoản nhân sự
          </Typography.Title>
          <Typography.Text style={{ color: 'var(--text-secondary)', fontSize: 14 }}>
            Tạo tài khoản mới, phân vai trò làm việc và khóa truy cập ngay khi nhân sự ngừng công tác.
          </Typography.Text>
        </div>

        <Button
          type="primary"
          icon={<Plus size={16} />}
          onClick={() => {
            setConfirmToggleUserId(null);
            setModalState({ open: true, user: null });
          }}
          className="app-touch-target wrap-text-btn"
          style={{ fontWeight: 600 }}
        >
          Thêm nhân sự
        </Button>
      </div>

      <section aria-label="Tổng quan tài khoản nhân sự" className="parts-kpi-grid">
        <button
          type="button"
          className="parts-kpi-tile interactive-surface"
          aria-pressed={!activeStatus}
          onClick={() => updateQueryParams({ status: null, page: 1 })}
        >
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8 }}>
            <span style={{ fontSize: 13, fontWeight: 500, color: 'var(--text-secondary)' }}>
              Tổng tài khoản
            </span>
            <Users size={17} color="#0F766E" aria-hidden="true" />
          </div>
          <strong className="tabular-nums" style={{ fontSize: 22, color: 'var(--text-primary)' }}>
            {Number(displayedResult.allTotal || 0).toLocaleString('vi-VN')} nhân sự
          </strong>
          <span style={{ fontSize: 12, color: 'var(--text-muted)' }}>
            Bấm để xem tất cả trạng thái hoạt động
          </span>
        </button>

        <button
          type="button"
          className="parts-kpi-tile is-success interactive-surface"
          aria-pressed={activeStatus === 'active'}
          onClick={() =>
            updateQueryParams({
              status: activeStatus === 'active' ? null : 'active',
              page: 1,
            })
          }
        >
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8 }}>
            <span style={{ fontSize: 13, fontWeight: 500, color: '#166534' }}>
              Đang hoạt động
            </span>
            <UserCheck size={17} color="#16A34A" aria-hidden="true" />
          </div>
          <strong className="tabular-nums" style={{ fontSize: 22, color: '#15803D' }}>
            {Number(displayedResult.activeCount || 0).toLocaleString('vi-VN')} tài khoản
          </strong>
          <span style={{ fontSize: 12, color: '#166534' }}>
            Được phép đăng nhập theo đúng vai trò
          </span>
        </button>

        <button
          type="button"
          className="parts-kpi-tile is-danger interactive-surface"
          aria-pressed={activeStatus === 'inactive'}
          onClick={() =>
            updateQueryParams({
              status: activeStatus === 'inactive' ? null : 'inactive',
              page: 1,
            })
          }
        >
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8 }}>
            <span style={{ fontSize: 13, fontWeight: 500, color: '#991B1B' }}>
              Đã khóa truy cập
            </span>
            <UserX size={17} color="#DC2626" aria-hidden="true" />
          </div>
          <strong className="tabular-nums" style={{ fontSize: 22, color: '#DC2626' }}>
            {Number(displayedResult.inactiveCount || 0).toLocaleString('vi-VN')} tài khoản
          </strong>
          <span style={{ fontSize: 12, color: '#991B1B' }}>
            Bị chặn đăng nhập trên cả Web và Android
          </span>
        </button>
      </section>

      <section
        aria-label="Bộ lọc tài khoản nhân sự"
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
            onPressEnter={() => updateQueryParams({ q: searchInput.trim() || null, page: 1 })}
            placeholder="Tìm theo tên đăng nhập hoặc họ tên..."
            allowClear
            prefix={<Search size={15} color="#64748B" />}
            style={{ flex: '1 1 240px', maxWidth: 380 }}
          />

          <Button
            type="primary"
            onClick={() => updateQueryParams({ q: searchInput.trim() || null, page: 1 })}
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
            onClick={fetchUsers}
            className="app-touch-target"
            style={{ marginLeft: 'auto' }}
          >
            Làm mới
          </Button>
        </div>

        <div className="device-status-pills" role="group" aria-label="Lọc theo vai trò">
          <button
            type="button"
            className="device-filter-pill"
            aria-pressed={!activeRole}
            onClick={() => updateQueryParams({ role: null, page: 1 })}
          >
            Tất cả vai trò ({Number(displayedResult.allTotal || 0).toLocaleString('vi-VN')})
          </button>
          {ROLE_FILTER_ORDER.map((roleKey) => {
            const label = ROLE_META[roleKey]?.label || roleKey;
            const count = Number(displayedResult.roleCounts?.[roleKey] ?? 0);
            return (
              <button
                key={roleKey}
                type="button"
                className="device-filter-pill"
                aria-pressed={activeRole === roleKey}
                onClick={() =>
                  updateQueryParams({
                    role: activeRole === roleKey ? null : roleKey,
                    page: 1,
                  })
                }
              >
                {label} ({count.toLocaleString('vi-VN')})
              </button>
            );
          })}
        </div>
      </section>

      {devDataMode === 'live' && listState.error ? (
        <Alert
          type="error"
          showIcon
          title="Chưa tải được danh sách tài khoản"
          description={listState.error}
          action={
            <Button size="small" onClick={fetchUsers}>
              Thử lại
            </Button>
          }
        />
      ) : null}

      <section
        aria-label="Danh sách tài khoản nhân sự"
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
          <Skeleton active paragraph={{ rows: 5 }} />
        ) : displayedResult.items.length === 0 ? (
          <Empty
            image={Empty.PRESENTED_IMAGE_SIMPLE}
            description={
              hasActiveFilters
                ? 'Không tìm thấy tài khoản nào khớp bộ lọc hiện tại.'
                : 'Chưa có tài khoản nhân sự nào trong hệ thống.'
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
                onClick={() => setModalState({ open: true, user: null })}
                className="app-touch-target"
              >
                Thêm nhân sự đầu tiên
              </Button>
            )}
          </Empty>
        ) : (
          <>
            <div className="device-desktop-table">
              <Table
                rowKey="user_id"
                columns={columns}
                dataSource={displayedResult.items}
                loading={devDataMode === 'live' && listState.loading}
                pagination={{
                  current: pageParam,
                  pageSize: pageSizeParam,
                  total: displayedResult.total,
                  showSizeChanger: true,
                  pageSizeOptions: ['10', '20', '50'],
                  showTotal: (total, range) =>
                    `${range[0]}–${range[1]} / ${Number(total).toLocaleString('vi-VN')} tài khoản`,
                  onChange: (nextPage, nextPageSize) =>
                    updateQueryParams({ page: nextPage, pageSize: nextPageSize }),
                }}
              />
            </div>

            <div className="device-mobile-cards">
              {displayedResult.items.map((record) => {
                const platform = ROLE_AVATAR_STYLES[record.role]?.platform || '';
                const isSelf = Boolean(
                  currentUser?.user_id && record.user_id === currentUser.user_id,
                );
                return (
                  <div
                    key={record.user_id}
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
                        alignItems: 'flex-start',
                        justifyContent: 'space-between',
                        gap: 8,
                      }}
                    >
                      <div style={{ minWidth: 0, flex: '1 1 190px' }}>
                        <UserIdentityCell record={record} isCurrentUser={isSelf} />
                      </div>
                      <AccountStatusPill isActive={Boolean(record.is_active)} />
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
                      <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 6 }}>
                        <RoleBadge roleKey={record.role} isRootAdmin={Boolean(record.is_root_admin)} />
                        {platform ? (
                          <span style={{ fontSize: 12, color: 'var(--text-muted)' }}>
                            {platform}
                          </span>
                        ) : null}
                      </div>
                      <span
                        className="tabular-nums"
                        style={{ fontSize: 12.5, color: 'var(--text-secondary)' }}
                      >
                        Tạo lúc {formatDateTimeVi(record.created_at)}
                      </span>
                    </div>

                    {renderRowActions(record, true)}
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

      <UserFormModal
        open={modalState.open}
        editingUser={modalState.user}
        currentUserId={currentUser?.user_id || null}
        canAssignAdminRole={isCurrentUserRootAdmin}
        devMode={devDataMode}
        onClose={() => setModalState({ open: false, user: null })}
        onSaved={handleUserSaved}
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
