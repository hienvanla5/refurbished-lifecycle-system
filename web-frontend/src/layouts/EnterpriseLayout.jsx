import { Avatar, Breadcrumb, Button, Drawer, Grid, Input, Layout, Menu, Tooltip, message } from 'antd';
import {
  LogOut,
  Menu as MenuIcon,
  PanelLeftClose,
  PanelLeftOpen,
  ScanBarcode,
  Search,
  ShieldCheck,
} from 'lucide-react';
import { useEffect, useMemo, useRef, useState } from 'react';
import { Link, Outlet, useLocation, useNavigate } from 'react-router-dom';

import { devicesApi } from '../api/devicesApi';
import { LogoutConfirmModal } from '../components/auth/LogoutConfirmModal';
import { NavIcon } from '../components/common/NavIcon';
import { NotificationBell } from '../components/notifications/NotificationBell';
import { normalizeScannerValue } from '../constants/deviceMeta';
import {
  ROLE_META,
  findNavItemByPath,
  getAccessibleNavItems,
  getBreadcrumbsByPath,
  getGroupedNavItems,
} from '../constants/navigation';
import { useAuth } from '../context/authContextStore';
import { BreadcrumbProvider } from '../context/BreadcrumbContext';
import { useBreadcrumbState } from '../context/breadcrumbContextStore';

const { Header, Sider, Content } = Layout;

function BrandMark({ collapsed }) {
  return (
    <div
      style={{
        height: 60,
        display: 'flex',
        alignItems: 'center',
        gap: 10,
        paddingInline: collapsed ? 0 : 18,
        justifyContent: collapsed ? 'center' : 'flex-start',
        borderBottom: '1px solid rgba(148, 163, 184, 0.16)',
        color: '#FFFFFF',
      }}
    >
      <div
        style={{
          width: 34,
          height: 34,
          borderRadius: 8,
          backgroundColor: '#0F766E',
          display: 'grid',
          placeItems: 'center',
          flexShrink: 0,
        }}
      >
        <ShieldCheck size={18} strokeWidth={2} color="#FFFFFF" aria-hidden="true" />
      </div>
      {!collapsed && (
        <div style={{ minWidth: 0 }}>
          <div
            style={{
              fontWeight: 700,
              fontSize: 15,
              lineHeight: 1.2,
              letterSpacing: '-0.01em',
              color: '#F8FAFC',
            }}
            className="safe-truncate"
          >
            RefurbCheck
          </div>
          <div style={{ fontSize: 11, color: '#94A3B8', lineHeight: 1.2 }}>
            Kiểm định &amp; Vòng đời Thiết bị
          </div>
        </div>
      )}
    </div>
  );
}

function EnterpriseShellInner() {
  const screens = Grid.useBreakpoint();
  const isDesktop = screens.lg !== false;
  const showQuickSearch = screens.md !== false;
  const [collapsed, setCollapsed] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [logoutModalOpen, setLogoutModalOpen] = useState(false);
  const [quickQuery, setQuickQuery] = useState('');
  const [quickSearching, setQuickSearching] = useState(false);

  const quickSearchRef = useRef(null);
  const [messageApi, contextHolder] = message.useMessage();
  const location = useLocation();
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const { dynamicLabel } = useBreadcrumbState();

  const groupedNav = useMemo(() => getGroupedNavItems(user?.role), [user?.role]);
  const flatNav = useMemo(() => getAccessibleNavItems(user?.role), [user?.role]);
  const activeItem = findNavItemByPath(location.pathname);
  const roleInfo = ROLE_META[user?.role] || { label: 'Nhân sự nội bộ', shortLabel: 'Nhân sự' };
  const avatarInitial = (user?.full_name || user?.username || '?').trim().charAt(0).toUpperCase();

  const groupedMenuItems = useMemo(
    () =>
      groupedNav.map((group) => ({
        type: 'group',
        key: `group-${group.key}`,
        label: group.label,
        children: group.items.map((item) => ({
          key: item.key,
          icon: <NavIcon name={item.iconName} size={16} />,
          label: item.label,
        })),
      })),
    [groupedNav],
  );

  const collapsedMenuItems = useMemo(
    () =>
      flatNav.map((item) => ({
        key: item.key,
        icon: <NavIcon name={item.iconName} size={16} />,
        label: item.label,
      })),
    [flatNav],
  );

  const breadcrumbItems = useMemo(() => {
    const trail = getBreadcrumbsByPath(location.pathname, dynamicLabel);
    return trail.map((crumb, index) => {
      const isLast = index === trail.length - 1;
      if (crumb.to && !isLast) {
        return {
          title: (
            <Link
              to={crumb.to}
              style={{ color: 'var(--text-secondary)', fontWeight: 500, fontSize: 13.5 }}
            >
              {crumb.title}
            </Link>
          ),
        };
      }
      return {
        title: (
          <span
            className={crumb.isCode ? 'mono-nowrap' : undefined}
            style={{
              color: isLast ? 'var(--text-primary)' : 'var(--text-muted)',
              fontWeight: isLast ? 600 : 500,
              fontSize: 13.5,
            }}
          >
            {crumb.title}
          </span>
        ),
      };
    });
  }, [location.pathname, dynamicLabel]);

  // Phím tắt '/' hoặc Ctrl+K / Cmd+K để nhảy nhanh vào ô quét/tìm IMEI ở Header
  useEffect(() => {
    const handleKeyDown = (event) => {
      const target = event.target;
      const isEditing =
        target instanceof HTMLElement &&
        (target.tagName === 'INPUT' ||
          target.tagName === 'TEXTAREA' ||
          target.tagName === 'SELECT' ||
          target.isContentEditable);

      const isCommandK = (event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k';
      const isSlash = event.key === '/' && !event.ctrlKey && !event.metaKey && !event.altKey && !isEditing;

      if (isCommandK || isSlash) {
        if (quickSearchRef.current) {
          event.preventDefault();
          quickSearchRef.current.focus({ cursor: 'all' });
        }
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, []);

  const handleMenuSelect = ({ key }) => {
    navigate(key);
    setMobileMenuOpen(false);
  };

  const handleQuickSearchSubmit = async () => {
    const normalized = normalizeScannerValue(quickQuery);
    if (!normalized || quickSearching) {
      return;
    }

    setQuickSearching(true);
    try {
      const res = await devicesApi.listDevices({
        search: normalized,
        page: 1,
        pageSize: 5,
      });
      const items = Array.isArray(res?.data?.items) ? res.data.items : [];
      if (items.length === 1) {
        setQuickQuery('');
        navigate(`/admin/devices/${items[0].device_id}`);
      } else if (items.length > 1) {
        setQuickQuery('');
        navigate(`/admin/devices?q=${encodeURIComponent(normalized)}`);
      } else {
        messageApi.warning(`Không tìm thấy thiết bị khớp "${normalized}".`);
      }
    } catch {
      messageApi.error('Không thể tìm nhanh thiết bị lúc này.');
    } finally {
      setQuickSearching(false);
    }
  };

  return (
    <Layout hasSider={isDesktop} style={{ minHeight: '100dvh', backgroundColor: 'var(--surface-canvas)' }}>
      {contextHolder}
      {isDesktop && (
        <Sider
          className="enterprise-sider"
          width={240}
          collapsedWidth={76}
          collapsed={collapsed}
          trigger={null}
          style={{
            backgroundColor: 'var(--surface-sidebar)',
            borderRight: '1px solid rgba(15, 23, 42, 0.12)',
            position: 'sticky',
            top: 0,
            height: '100dvh',
            overflowY: 'auto',
          }}
        >
          <BrandMark collapsed={collapsed} />
          <Menu
            theme="dark"
            mode="inline"
            selectedKeys={[activeItem?.key || location.pathname]}
            items={collapsed ? collapsedMenuItems : groupedMenuItems}
            onClick={handleMenuSelect}
            style={{ paddingBlock: 10 }}
          />
        </Sider>
      )}

      <Drawer
        placement="left"
        size={268}
        open={!isDesktop && mobileMenuOpen}
        onClose={() => setMobileMenuOpen(false)}
        styles={{
          body: { padding: 0, backgroundColor: 'var(--surface-sidebar)' },
          header: { display: 'none' },
        }}
        title="Điều hướng quản trị"
      >
        <div className="enterprise-sider" style={{ minHeight: '100%' }}>
          <BrandMark collapsed={false} />
          <Menu
            theme="dark"
            mode="inline"
            selectedKeys={[activeItem?.key || location.pathname]}
            items={groupedMenuItems}
            onClick={handleMenuSelect}
            style={{ paddingBlock: 10 }}
          />
        </div>
      </Drawer>

      <Layout style={{ minWidth: 0, backgroundColor: 'var(--surface-canvas)' }}>
        <Header
          style={{
            position: 'sticky',
            top: 0,
            zIndex: 12,
            height: 60,
            paddingInline: isDesktop ? 24 : 12,
            backgroundColor: '#FFFFFF',
            borderBottom: '1px solid var(--border-hairline)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: 12,
            lineHeight: 'normal',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, minWidth: 0, flex: '1 1 auto' }}>
            <Button
              type="text"
              className="app-touch-target"
              aria-label={isDesktop ? 'Thu gọn hoặc mở rộng thanh điều hướng' : 'Mở menu điều hướng'}
              icon={
                isDesktop ? (
                  collapsed ? (
                    <PanelLeftOpen size={18} />
                  ) : (
                    <PanelLeftClose size={18} />
                  )
                ) : (
                  <MenuIcon size={18} />
                )
              }
              onClick={() => (isDesktop ? setCollapsed((prev) => !prev) : setMobileMenuOpen(true))}
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                justifyContent: 'center',
                flexShrink: 0,
              }}
            />
            <div style={{ minWidth: 0, overflow: 'hidden' }}>
              <Breadcrumb items={breadcrumbItems} />
            </div>
          </div>

          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: isDesktop ? 12 : 8,
              flexShrink: 0,
              minWidth: 0,
            }}
          >
            {showQuickSearch ? (
              <Input
                ref={quickSearchRef}
                className="header-quick-search"
                size="middle"
                allowClear
                value={quickQuery}
                disabled={quickSearching}
                placeholder="Quét IMEI, mã phiếu..."
                aria-label="Tìm nhanh thiết bị theo IMEI hoặc mã phiếu"
                prefix={<ScanBarcode size={15} color="#64748B" aria-hidden="true" />}
                suffix={
                  quickQuery ? null : (
                    <span className="header-search-kbd" aria-hidden="true">
                      /
                    </span>
                  )
                }
                onChange={(e) => setQuickQuery(e.target.value)}
                onPressEnter={handleQuickSearchSubmit}
                style={{ width: isDesktop ? 280 : 210, height: 36 }}
              />
            ) : (
              <Tooltip title="Tìm nhanh thiết bị">
                <Button
                  type="text"
                  className="app-touch-target"
                  aria-label="Chuyển tới tìm kiếm thiết bị"
                  icon={<Search size={17} />}
                  onClick={() => navigate('/admin/devices')}
                />
              </Tooltip>
            )}

            <NotificationBell />

            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: 8,
                minWidth: 0,
                maxWidth: isDesktop ? 230 : 120,
              }}
            >
              <Avatar
                size={32}
                style={{
                  backgroundColor: '#0F766E',
                  color: '#FFFFFF',
                  fontWeight: 600,
                  flexShrink: 0,
                }}
              >
                {avatarInitial}
              </Avatar>
              {screens.sm !== false && (
                <div style={{ minWidth: 0, lineHeight: 1.25 }}>
                  <div
                    style={{
                      fontSize: 13,
                      fontWeight: 600,
                      color: 'var(--text-primary)',
                    }}
                    className="safe-truncate"
                    title={user?.full_name || user?.username}
                  >
                    {user?.full_name || 'Nhân sự'}
                  </div>
                  <div style={{ fontSize: 11.5, color: 'var(--text-muted)' }} className="safe-truncate">
                    {user?.is_root_admin ? 'Quản trị gốc' : roleInfo.label || 'Tài khoản nội bộ'}
                  </div>
                </div>
              )}
            </div>

            <Tooltip title={screens.sm === false ? 'Đăng xuất' : undefined}>
              <Button
                className="app-touch-target interactive-surface"
                icon={<LogOut size={15} aria-hidden="true" />}
                onClick={() => setLogoutModalOpen(true)}
                aria-label={screens.sm === false ? 'Đăng xuất' : undefined}
              >
                {screens.sm !== false ? 'Đăng xuất' : null}
              </Button>
            </Tooltip>
          </div>
        </Header>

        <Content
          style={{
            padding: isDesktop ? '20px 20px 32px' : 16,
            maxWidth: 1600,
            width: '100%',
            marginInline: 'auto',
          }}
        >
          <Outlet />
        </Content>
      </Layout>

      <LogoutConfirmModal
        open={logoutModalOpen}
        user={user}
        onCancel={() => setLogoutModalOpen(false)}
        onConfirm={() => {
          setLogoutModalOpen(false);
          logout(null);
        }}
      />
    </Layout>
  );
}

export function EnterpriseLayout() {
  return (
    <BreadcrumbProvider>
      <EnterpriseShellInner />
    </BreadcrumbProvider>
  );
}
