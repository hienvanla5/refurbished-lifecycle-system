import { Button, Card, Result } from 'antd';
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';

import { LogoutConfirmModal } from '../components/auth/LogoutConfirmModal';
import { useAuth } from '../context/authContextStore';

export function UnauthorizedPage() {
  const navigate = useNavigate();
  const { isAuthenticated, user, logout } = useAuth();
  const [logoutModalOpen, setLogoutModalOpen] = useState(false);

  return (
    <main
      style={{
        minHeight: '100dvh',
        display: 'grid',
        placeItems: 'center',
        padding: 16,
        backgroundColor: 'var(--surface-canvas)',
      }}
    >
      <Card style={{ maxWidth: 520, width: '100%', borderRadius: 12 }}>
        <Result
          status="403"
          title="Không có quyền truy cập"
          subTitle={
            user?.role === 'TECHNICIAN'
              ? 'Tài khoản Kỹ thuật viên chỉ sử dụng trên ứng dụng Android chuyên dụng.'
              : 'Tài khoản hiện tại không được phân quyền mở tính năng này.'
          }
          extra={[
            isAuthenticated ? (
              <Button key="home" type="primary" onClick={() => navigate('/admin')}>
                Về trang chủ
              </Button>
            ) : (
              <Button key="login" type="primary" onClick={() => navigate('/login')}>
                Đến trang đăng nhập
              </Button>
            ),
            isAuthenticated && (
              <Button key="logout" onClick={() => setLogoutModalOpen(true)}>
                Đổi tài khoản
              </Button>
            ),
          ]}
        />
      </Card>
      <LogoutConfirmModal
        open={logoutModalOpen}
        user={user}
        onCancel={() => setLogoutModalOpen(false)}
        onConfirm={() => {
          setLogoutModalOpen(false);
          logout(null);
        }}
      />
    </main>
  );
}
