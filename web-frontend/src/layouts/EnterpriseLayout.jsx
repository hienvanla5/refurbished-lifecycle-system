import { Avatar, Button, Drawer, Grid, Layout, Menu, Tag, Typography } from 'antd';
import { LogOut, Menu as MenuIcon, PanelLeftClose, PanelLeftOpen, ShieldCheck } from 'lucide-react';
import { useMemo, useState } from 'react';
import { Outlet, useLocation, useNavigate } from 'react-router-dom';

import { NavIcon } from '../components/common/NavIcon';
import { ROLE_META, findNavItemByPath, getAccessibleNavItems } from '../constants/navigation';
import { useAuth } from '../context/authContextStore';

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

export function EnterpriseLayout() {
  const screens = Grid.useBreakpoint();
  const isDesktop = screens.lg !== false;
  const [collapsed, setCollapsed] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const location = useLocation();
  const navigate = useNavigate();
  const { user, logout } = useAuth();

  const navItems = useMemo(() => getAccessibleNavItems(user?.role), [user?.role]);
  const activeItem = findNavItemByPath(location.pathname);
  const roleInfo = ROLE_META[user?.role] || { shortLabel: 'Nhân sự', tagColor: 'default' };
  const avatarInitial = (user?.full_name || user?.username || '?').trim().charAt(0).toUpperCase();

  const menuItems = useMemo(
    () =>
      navItems.map((item) => ({
        key: item.key,
        icon: <NavIcon name={item.iconName} size={16} />,
        label: item.label,
      })),
    [navItems],
  );

  const handleMenuSelect = ({ key }) => {
    navigate(key);
    setMobileMenuOpen(false);
  };

  return (
    <Layout hasSider={isDesktop} style={{ minHeight: '100dvh', backgroundColor: 'var(--surface-canvas)' }}>
      {isDesktop && (
        <Sider
          className="enterprise-sider"
          width={256}
          collapsedWidth={76}
          collapsed={collapsed}
          trigger={null}
          style={{
            backgroundColor: 'var(--surface-sidebar)',
            borderRight: '1px solid rgba(15, 23, 42, 0.12)',
          }}
        >
          <BrandMark collapsed={collapsed} />
          <Menu
            theme="dark"
            mode="inline"
            selectedKeys={[activeItem?.key || location.pathname]}
            items={menuItems}
            onClick={handleMenuSelect}
            style={{ paddingBlock: 12 }}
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
            items={menuItems}
            onClick={handleMenuSelect}
            style={{ paddingBlock: 12 }}
          />
        </div>
      </Drawer>

      <Layout style={{ minWidth: 0, backgroundColor: 'var(--surface-canvas)' }}>
        <Header
          style={{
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
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, minWidth: 0, flex: 1 }}>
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
            <Typography.Title
              level={5}
              style={{ margin: 0, fontSize: 16, fontWeight: 600, color: 'var(--text-primary)' }}
              className="safe-truncate"
            >
              {activeItem?.label || 'Không gian quản trị'}
            </Typography.Title>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexShrink: 0, minWidth: 0 }}>
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: 8,
                minWidth: 0,
                maxWidth: isDesktop ? 280 : 150,
              }}
            >
              {screens.sm !== false && (
                <>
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
                    <div style={{ fontSize: 11, color: 'var(--text-muted)' }} className="safe-truncate">
                      {roleInfo.label || 'Tài khoản nội bộ'}
                    </div>
                  </div>
                </>
              )}
              <Tag
                color={roleInfo.tagColor}
                style={{ marginInlineEnd: 0, fontWeight: 600, flexShrink: 0 }}
              >
                {roleInfo.shortLabel}
              </Tag>
            </div>

            <Button
              className="app-touch-target interactive-surface"
              icon={<LogOut size={15} />}
              onClick={() => logout(null)}
              aria-label="Đăng xuất khỏi hệ thống"
            >
              {screens.sm !== false ? 'Đăng xuất' : null}
            </Button>
          </div>
        </Header>

        <Content
          style={{
            padding: isDesktop ? 24 : 16,
            maxWidth: 1360,
            width: '100%',
            marginInline: 'auto',
          }}
        >
          <Outlet />
        </Content>
      </Layout>
    </Layout>
  );
}
