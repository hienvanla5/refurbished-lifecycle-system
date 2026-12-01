import { Card, Skeleton } from 'antd';
import { Navigate, useLocation } from 'react-router-dom';

import { WEB_ALLOWED_ROLES } from '../../constants/navigation';
import { useAuth } from '../../context/authContextStore';

function AuthLoadingFallback() {
  return (
    <div
      style={{
        minHeight: '100dvh',
        display: 'grid',
        placeItems: 'center',
        padding: 24,
        backgroundColor: 'var(--surface-canvas)',
      }}
      aria-busy="true"
      aria-label="Đang kiểm tra phiên đăng nhập"
    >
      <Card style={{ width: '100%', maxWidth: 420 }}>
        <Skeleton active paragraph={{ rows: 3 }} />
      </Card>
    </div>
  );
}

export function RequireWebRole({ allowedRoles = WEB_ALLOWED_ROLES, children }) {
  const { isAuthenticated, isBootstrapping, user } = useAuth();
  const location = useLocation();

  if (isBootstrapping) {
    return <AuthLoadingFallback />;
  }

  if (!isAuthenticated || !user) {
    return <Navigate to="/login" replace state={{ from: location }} />;
  }

  if (!WEB_ALLOWED_ROLES.includes(user.role) || !allowedRoles.includes(user.role)) {
    return (
      <Navigate
        to="/unauthorized"
        replace
        state={{
          attemptedPath: location.pathname,
          requiredRoles: allowedRoles,
          currentRole: user.role,
        }}
      />
    );
  }

  return children;
}

export function GuestOnlyRoute({ children }) {
  const { isAuthenticated, isBootstrapping } = useAuth();
  const location = useLocation();

  if (isBootstrapping) {
    return <AuthLoadingFallback />;
  }

  if (isAuthenticated) {
    const targetPath = location.state?.from?.pathname || '/admin';
    return <Navigate to={targetPath} replace />;
  }

  return children;
}
