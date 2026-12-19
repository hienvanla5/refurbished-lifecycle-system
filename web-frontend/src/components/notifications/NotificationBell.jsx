import { Badge, Button, Drawer, Grid, Popover, Skeleton, Tooltip, message } from 'antd';
import {
  AlertTriangle,
  ArrowRight,
  Bell,
  CheckCheck,
  PackageX,
  RefreshCw,
  ShieldAlert,
  Wrench,
  X,
} from 'lucide-react';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useLocation, useNavigate, useSearchParams } from 'react-router-dom';

import { notificationsApi } from '../../api/notificationsApi';
import { formatRelativeTimeVi, humanizeApiMessage } from '../../constants/deviceMeta';
import { useAuth } from '../../context/authContextStore';
import { useDevFixtureModule } from '../../hooks/useDevFixtureModule';

const loadNotificationsDevFixtures = () =>
  import.meta.env.DEV ? import('./notificationsDevFixtures') : Promise.resolve(null);

const POLL_INTERVAL_MS = 45_000;

function getNotificationVisualMeta(item) {
  if (item.notification_type === 'INSPECTION_REJECTED') {
    return {
      Icon: ShieldAlert,
      categoryLabel: 'Không đạt chuẩn',
      iconColor: '#B91C1C',
      iconBg: '#FEF2F2',
      iconBorder: '#FECACA',
    };
  }
  if (item.notification_type === 'WARRANTY_NEW') {
    return {
      Icon: Wrench,
      categoryLabel: 'Bảo hành mới',
      iconColor: '#3730A3',
      iconBg: '#EEF2FF',
      iconBorder: '#C7D2FE',
    };
  }
  if (item.severity === 'CRITICAL') {
    return {
      Icon: PackageX,
      categoryLabel: 'Hết hàng kho',
      iconColor: '#B91C1C',
      iconBg: '#FEF2F2',
      iconBorder: '#FECACA',
    };
  }
  return {
    Icon: AlertTriangle,
    categoryLabel: 'Tồn kho thấp',
    iconColor: '#B45309',
    iconBg: '#FFFBEB',
    iconBorder: '#FDE68A',
  };
}

function getFixtureByMode(mode, isAdmin, fixtures) {
  if (!import.meta.env.DEV || !fixtures) {
    return null;
  }
  let source = null;
  if (mode === 'worst') {
    source = fixtures.WORST_CASE_NOTIFICATIONS_DATA;
  } else if (mode === 'empty') {
    source = fixtures.EMPTY_NOTIFICATIONS_DATA;
  } else if (mode === 'one') {
    source = fixtures.SINGLE_NOTIFICATION_DATA;
  }
  if (!source) {
    return null;
  }
  if (isAdmin) {
    return {
      ...source,
      items: source.items.map((item) => ({ ...item })),
    };
  }
  const visibleItems = source.items
    .filter((item) => item.notification_type !== 'PART_LOW_STOCK')
    .map((item) => ({ ...item }));
  return {
    unread_count: visibleItems.filter((item) => !item.is_read).length,
    total: visibleItems.length,
    by_type_counts: {
      INSPECTION_REJECTED: visibleItems.filter(
        (item) => item.notification_type === 'INSPECTION_REJECTED',
      ).length,
      WARRANTY_NEW: visibleItems.filter((item) => item.notification_type === 'WARRANTY_NEW').length,
      PART_LOW_STOCK: 0,
    },
    items: visibleItems,
  };
}

export function NotificationBell() {
  const screens = Grid.useBreakpoint();
  const isMobileDrawer = screens.sm === false;
  const { user } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [searchParams] = useSearchParams();
  const [messageApi, contextHolder] = message.useMessage();

  const isAdmin = user?.role === 'ADMIN';
  const rawNotifDevParam = import.meta.env.DEV ? searchParams.get('notif') || 'live' : 'live';
  const devFixtureMode = ['worst', 'empty', 'one'].includes(rawNotifDevParam)
    ? rawNotifDevParam
    : 'live';
  const notifDevFixtures = useDevFixtureModule(
    devFixtureMode !== 'live',
    loadNotificationsDevFixtures,
  );

  const [open, setOpen] = useState(false);
  const [activeFilter, setActiveFilter] = useState('ALL');
  const [markingAll, setMarkingAll] = useState(false);
  const [liveState, setLiveState] = useState({
    loading: true,
    refreshing: false,
    error: null,
    unreadCount: 0,
    items: [],
  });
  const [devStateOverride, setDevStateOverride] = useState({
    mode: null,
    unreadCount: 0,
    items: [],
  });

  const fetchingRef = useRef(false);

  const fetchNotifications = useCallback(
    async ({ silent = false } = {}) => {
      if (!user || devFixtureMode !== 'live' || fetchingRef.current) {
        return;
      }
      fetchingRef.current = true;
      setLiveState((prev) => ({
        ...prev,
        loading: !silent && prev.items.length === 0,
        refreshing: silent || prev.items.length > 0,
        error: silent ? prev.error : null,
      }));
      try {
        const res = await notificationsApi.listNotifications({ limit: 40 });
        const data = res?.data || {};
        setLiveState({
          loading: false,
          refreshing: false,
          error: null,
          unreadCount: Number(data.unread_count || 0),
          items: Array.isArray(data.items) ? data.items : [],
        });
      } catch (err) {
        setLiveState((prev) => ({
          ...prev,
          loading: false,
          refreshing: false,
          error: silent
            ? prev.error
            : humanizeApiMessage(err?.message) || 'Chưa tải được danh sách thông báo.',
        }));
      } finally {
        fetchingRef.current = false;
      }
    },
    [devFixtureMode, user],
  );

  // Nạp lần đầu & làm mới định kỳ khi tab đang hiển thị
  useEffect(() => {
    if (!user || devFixtureMode !== 'live') {
      return undefined;
    }
    const initTimer = window.setTimeout(() => {
      fetchNotifications({ silent: false });
    }, 0);

    const pollTimer = window.setInterval(() => {
      if (document.visibilityState === 'visible') {
        fetchNotifications({ silent: true });
      }
    }, POLL_INTERVAL_MS);

    const handleVisibility = () => {
      if (document.visibilityState === 'visible') {
        fetchNotifications({ silent: true });
      }
    };
    document.addEventListener('visibilitychange', handleVisibility);

    return () => {
      window.clearTimeout(initTimer);
      window.clearInterval(pollTimer);
      document.removeEventListener('visibilitychange', handleVisibility);
    };
  }, [devFixtureMode, fetchNotifications, user]);

  // Đồng bộ nhẹ số đếm khi nhân sự chuyển trang sau thao tác nghiệp vụ
  useEffect(() => {
    if (!user || devFixtureMode !== 'live') {
      return undefined;
    }
    const routeTimer = window.setTimeout(() => {
      fetchNotifications({ silent: true });
    }, 350);
    return () => window.clearTimeout(routeTimer);
  }, [devFixtureMode, fetchNotifications, location.pathname, user]);

  const effectiveState = useMemo(() => {
    if (devFixtureMode !== 'live') {
      if (devStateOverride.mode === devFixtureMode) {
        return {
          loading: false,
          refreshing: false,
          error: null,
          unreadCount: devStateOverride.unreadCount,
          items: devStateOverride.items,
        };
      }
      const fixture = getFixtureByMode(devFixtureMode, isAdmin, notifDevFixtures);
      return {
        loading: false,
        refreshing: false,
        error: null,
        unreadCount: fixture?.unread_count || 0,
        items: fixture?.items || [],
      };
    }
    return liveState;
  }, [devFixtureMode, devStateOverride, isAdmin, liveState, notifDevFixtures]);

  const filterOptions = useMemo(() => {
    const base = [
      { key: 'ALL', label: 'Tất cả' },
      { key: 'UNREAD', label: 'Chưa đọc' },
      { key: 'INSPECTION_REJECTED', label: 'Không đạt' },
      { key: 'WARRANTY_NEW', label: 'Bảo hành' },
    ];
    if (isAdmin) {
      base.push({ key: 'PART_LOW_STOCK', label: 'Tồn kho' });
    }
    return base;
  }, [isAdmin]);

  const filteredItems = useMemo(() => {
    const items = effectiveState.items;
    if (activeFilter === 'UNREAD') {
      return items.filter((item) => !item.is_read);
    }
    if (
      activeFilter === 'INSPECTION_REJECTED' ||
      activeFilter === 'WARRANTY_NEW' ||
      activeFilter === 'PART_LOW_STOCK'
    ) {
      return items.filter((item) => item.notification_type === activeFilter);
    }
    return items;
  }, [activeFilter, effectiveState.items]);

  const handleOpenChange = (nextOpen) => {
    setOpen(nextOpen);
    if (nextOpen && devFixtureMode === 'live') {
      fetchNotifications({ silent: true });
    }
  };

  const handleNotificationClick = async (item) => {
    setOpen(false);
    const shouldMarkRead = !item.is_read;

    if (shouldMarkRead) {
      if (devFixtureMode !== 'live') {
        const nextItems = effectiveState.items.map((entry) =>
          entry.notification_id === item.notification_id
            ? { ...entry, is_read: true, read_at: new Date().toISOString() }
            : entry,
        );
        setDevStateOverride({
          mode: devFixtureMode,
          unreadCount: Math.max(0, effectiveState.unreadCount - 1),
          items: nextItems,
        });
      } else {
        setLiveState((prev) => ({
          ...prev,
          unreadCount: Math.max(0, prev.unreadCount - 1),
          items: prev.items.map((entry) =>
            entry.notification_id === item.notification_id
              ? { ...entry, is_read: true, read_at: new Date().toISOString() }
              : entry,
          ),
        }));
        try {
          const res = await notificationsApi.markNotificationRead(item.notification_id);
          const nextUnread = res?.data?.unread_count;
          if (typeof nextUnread === 'number') {
            setLiveState((prev) => ({ ...prev, unreadCount: nextUnread }));
          }
        } catch {
          // Tải lại nền nếu trạng thái máy chủ khác cục bộ
          fetchNotifications({ silent: true });
        }
      }
    }

    if (item.target_url) {
      navigate(item.target_url);
    }
  };

  const handleMarkAllRead = async () => {
    if (markingAll || effectiveState.unreadCount === 0) {
      return;
    }
    if (devFixtureMode !== 'live') {
      const nowIso = new Date().toISOString();
      setDevStateOverride({
        mode: devFixtureMode,
        unreadCount: 0,
        items: effectiveState.items.map((entry) => ({
          ...entry,
          is_read: true,
          read_at: entry.read_at || nowIso,
        })),
      });
      return;
    }

    setMarkingAll(true);
    try {
      await notificationsApi.markAllNotificationsRead();
      const nowIso = new Date().toISOString();
      setLiveState((prev) => ({
        ...prev,
        unreadCount: 0,
        items: prev.items.map((entry) => ({
          ...entry,
          is_read: true,
          read_at: entry.read_at || nowIso,
        })),
      }));
      messageApi.success('Đã đánh dấu đọc toàn bộ thông báo.');
    } catch (err) {
      messageApi.error(
        humanizeApiMessage(err?.message) || 'Chưa thể cập nhật trạng thái thông báo lúc này.',
      );
    } finally {
      setMarkingAll(false);
    }
  };

  const unreadCount = effectiveState.unreadCount;
  const bellAriaLabel =
    unreadCount > 0
      ? `Thông báo, ${unreadCount} mục chưa đọc`
      : 'Thông báo, chưa có mục chưa đọc';

  const panelBody = (
    <div
      className="notif-panel"
      role="region"
      aria-label="Danh sách thông báo nội bộ"
    >
      <div className="notif-panel-header">
        <div className="notif-panel-title-group">
          <span className="notif-panel-title">Thông báo</span>
          {unreadCount > 0 ? (
            <span className="notif-unread-pill tabular-nums">
              {isMobileDrawer
                ? `${unreadCount > 99 ? '99+' : unreadCount} mới`
                : `${unreadCount > 99 ? '99+' : unreadCount} chưa đọc`}
            </span>
          ) : null}
        </div>
        <div className="notif-panel-actions">
          {unreadCount > 0 ? (
            <Button
              type="link"
              size="small"
              loading={markingAll}
              onClick={handleMarkAllRead}
              icon={<CheckCheck size={14} aria-hidden="true" />}
              className="notif-mark-all-btn"
            >
              Đọc tất cả
            </Button>
          ) : null}
          <Tooltip title="Làm mới">
            <Button
              type="text"
              size="small"
              aria-label="Làm mới thông báo"
              loading={effectiveState.refreshing}
              icon={<RefreshCw size={14} aria-hidden="true" />}
              onClick={() => fetchNotifications({ silent: false })}
              className="notif-icon-action"
            />
          </Tooltip>
          {isMobileDrawer ? (
            <Button
              type="text"
              size="small"
              aria-label="Đóng thông báo"
              icon={<X size={16} aria-hidden="true" />}
              onClick={() => setOpen(false)}
              className="notif-icon-action"
            />
          ) : null}
        </div>
      </div>

      <div className="notif-filter-bar" role="tablist" aria-label="Lọc thông báo">
        {filterOptions.map((option) => {
          const isSelected = activeFilter === option.key;
          return (
            <button
              key={option.key}
              type="button"
              role="tab"
              aria-selected={isSelected}
              className={`notif-filter-chip${isSelected ? ' is-active' : ''}`}
              onClick={() => setActiveFilter(option.key)}
            >
              {option.label}
            </button>
          );
        })}
      </div>

      <div className="notif-list-scroll">
        {effectiveState.loading ? (
          <div className="notif-skeleton-stack">
            {[0, 1, 2].map((index) => (
              <div key={index} className="notif-skeleton-row">
                <Skeleton active avatar={{ size: 34, shape: 'square' }} paragraph={{ rows: 2 }} title={false} />
              </div>
            ))}
          </div>
        ) : effectiveState.error ? (
          <div className="notif-state-box">
            <p className="notif-state-text">{effectiveState.error}</p>
            <Button size="small" onClick={() => fetchNotifications({ silent: false })}>
              Thử lại
            </Button>
          </div>
        ) : filteredItems.length === 0 ? (
          <div className="notif-state-box">
            <div className="notif-empty-icon" aria-hidden="true">
              <Bell size={20} strokeWidth={1.75} />
            </div>
            <p className="notif-state-title">
              {activeFilter === 'UNREAD'
                ? 'Bạn đã xem hết tất cả thông báo'
                : 'Hiện chưa có thông báo mới'}
            </p>
            <p className="notif-state-text">
              {activeFilter === 'UNREAD'
                ? 'Chuyển sang mục Tất cả để xem lại lịch sử gần đây.'
                : 'Cảnh báo máy không đạt chuẩn và phiếu bảo hành mới sẽ hiện tại đây.'}
            </p>
          </div>
        ) : (
          <div className="notif-items-list">
            {filteredItems.map((item) => {
              const visual = getNotificationVisualMeta(item);
              const IconComp = visual.Icon;
              return (
                <button
                  key={item.notification_id}
                  type="button"
                  className={`notif-item-row${item.is_read ? ' is-read' : ' is-unread'}`}
                  onClick={() => handleNotificationClick(item)}
                >
                  <span
                    className="notif-item-icon"
                    style={{
                      color: visual.iconColor,
                      backgroundColor: visual.iconBg,
                      borderColor: visual.iconBorder,
                    }}
                    aria-hidden="true"
                  >
                    <IconComp size={16} strokeWidth={2} />
                  </span>

                  <span className="notif-item-body">
                    <span className="notif-item-top">
                      <span className="notif-item-title">{item.title}</span>
                      <span className="notif-item-time-wrap">
                        <span className="notif-item-time tabular-nums">
                          {formatRelativeTimeVi(item.created_at)}
                        </span>
                        {!item.is_read ? (
                          <span className="notif-unread-dot" aria-hidden="true" />
                        ) : null}
                      </span>
                    </span>

                    <span className="notif-item-message">{item.message}</span>

                    <span className="notif-item-meta">
                      <span className="notif-item-category">{visual.categoryLabel}</span>
                      {item.reference_code && !String(item.title || '').includes(item.reference_code) ? (
                        <>
                          <span aria-hidden="true">·</span>
                          <span className="mono-code notif-item-code">{item.reference_code}</span>
                        </>
                      ) : null}
                      <span className="notif-item-cta" aria-hidden="true">
                        Xem
                        <ArrowRight size={12} />
                      </span>
                    </span>
                  </span>
                </button>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );

  const bellTrigger = (
    <Badge
      count={unreadCount}
      overflowCount={99}
      size="small"
      offset={[-9, 6]}
      color="#DC2626"
      className="notif-bell-badge"
    >
      <Button
        type="text"
        className="app-touch-target interactive-surface notif-bell-trigger"
        aria-label={bellAriaLabel}
        aria-expanded={open}
        aria-haspopup={isMobileDrawer ? 'dialog' : 'true'}
        icon={<Bell size={18} strokeWidth={1.9} aria-hidden="true" />}
        onClick={isMobileDrawer ? () => handleOpenChange(!open) : undefined}
      />
    </Badge>
  );

  return (
    <>
      {contextHolder}
      <span className="sr-only" role="status" aria-atomic="true">
        {unreadCount > 0 ? `${unreadCount} thông báo chưa đọc` : 'Không có thông báo chưa đọc'}
      </span>

      {isMobileDrawer ? (
        <>
          {bellTrigger}
          <Drawer
            placement="bottom"
            size="82dvh"
            open={open}
            onClose={() => setOpen(false)}
            title="Thông báo"
            styles={{
              header: { display: 'none' },
              body: { padding: 0 },
              wrapper: { borderRadius: '16px 16px 0 0', overflow: 'hidden' },
            }}
          >
            {panelBody}
          </Drawer>
        </>
      ) : (
        <Popover
          trigger="click"
          placement="bottomRight"
          arrow={false}
          open={open}
          onOpenChange={handleOpenChange}
          content={panelBody}
          classNames={{ root: 'notif-popover-overlay' }}
          styles={{
            container: {
              padding: 0,
              borderRadius: 12,
              overflow: 'hidden',
              border: '1px solid var(--border-hairline)',
              boxShadow: '0 14px 34px rgba(15, 23, 42, 0.14)',
            },
            content: { padding: 0 },
          }}
        >
          <span style={{ display: 'inline-flex', alignItems: 'center' }}>{bellTrigger}</span>
        </Popover>
      )}
    </>
  );
}
