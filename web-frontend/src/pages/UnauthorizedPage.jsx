import { Button, Card, Result } from 'antd';
import { useLocation, useNavigate } from 'react-router-dom';

import { useAuth } from '../context/authContextStore';

export function UnauthorizedPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const { isAuthenticated, user, logout } = useAuth();
  const attemptedPath = location.state?.attemptedPath;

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
          title="Không có quyền truy cập (HTTP 403)"
          subTitle={
            user?.role === 'TECHNICIAN'
              ? 'Vai trò TECHNICIAN chỉ được phép sử dụng ứng dụng Android chuyên dụng.'
              : `Tài khoản vai trò ${user?.role || 'hiện tại'} không được cấp quyền truy cập${
                  attemptedPath ? ` đường dẫn ${attemptedPath}` : ' khu vực này'
                }.`
          }
          extra={[
            isAuthenticated ? (
              <Button key="home" type="primary" onClick={() => navigate('/admin')}>
                Về trang chính của bạn
              </Button>
            ) : (
              <Button key="login" type="primary" onClick={() => navigate('/login')}>
                Đến trang đăng nhập
              </Button>
            ),
            isAuthenticated && (
              <Button key="logout" onClick={() => logout(null)}>
                Đăng xuất đổi tài khoản
              </Button>
            ),
          ]}
        />
      </Card>
    </main>
  );
}
