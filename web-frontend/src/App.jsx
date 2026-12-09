import { Card, Skeleton } from 'antd';
import { Suspense, lazy } from 'react';
import { Navigate, Route, Routes } from 'react-router-dom';

import { GuestOnlyRoute, RequireWebRole } from './components/auth/RouteGuards';
import { LoginPage } from './pages/LoginPage';

const EnterpriseLayout = lazy(() =>
  import('./layouts/EnterpriseLayout').then((m) => ({ default: m.EnterpriseLayout })),
);
const WorkspaceHomePage = lazy(() =>
  import('./pages/WorkspaceHomePage').then((m) => ({ default: m.WorkspaceHomePage })),
);
const IntakePage = lazy(() =>
  import('./pages/IntakePage').then((m) => ({ default: m.IntakePage })),
);
const DevicesPage = lazy(() =>
  import('./pages/DevicesPage').then((m) => ({ default: m.DevicesPage })),
);
const DeviceDetailPage = lazy(() =>
  import('./pages/DeviceDetailPage').then((m) => ({ default: m.DeviceDetailPage })),
);
const ApprovalsPage = lazy(() =>
  import('./pages/ApprovalsPage').then((m) => ({ default: m.ApprovalsPage })),
);
const PartsInventoryPage = lazy(() =>
  import('./pages/PartsInventoryPage').then((m) => ({ default: m.PartsInventoryPage })),
);
const SalesPage = lazy(() =>
  import('./pages/SalesPage').then((m) => ({ default: m.SalesPage })),
);
const WarrantiesPage = lazy(() =>
  import('./pages/WarrantiesPage').then((m) => ({ default: m.WarrantiesPage })),
);
const UsersPage = lazy(() =>
  import('./pages/UsersPage').then((m) => ({ default: m.UsersPage })),
);
const DashboardPage = lazy(() =>
  import('./pages/DashboardPage').then((m) => ({ default: m.DashboardPage })),
);
const CatalogAndAuditPage = lazy(() =>
  import('./pages/CatalogAndAuditPage').then((m) => ({ default: m.CatalogAndAuditPage })),
);
const PublicTracePage = lazy(() =>
  import('./pages/PublicTracePage').then((m) => ({ default: m.PublicTracePage })),
);
const UnauthorizedPage = lazy(() =>
  import('./pages/UnauthorizedPage').then((m) => ({ default: m.UnauthorizedPage })),
);
const NotFoundPage = lazy(() =>
  import('./pages/NotFoundPage').then((m) => ({ default: m.NotFoundPage })),
);

function RouteSkeleton() {
  return (
    <div style={{ padding: 24, display: 'grid', placeItems: 'center', minHeight: '60dvh' }}>
      <Card style={{ width: '100%', maxWidth: 520, borderRadius: 12 }}>
        <Skeleton active paragraph={{ rows: 4 }} />
      </Card>
    </div>
  );
}

function App() {
  return (
    <Suspense fallback={<RouteSkeleton />}>
      <Routes>
        {/* Đường dẫn công khai tách biệt hoàn toàn khỏi Layout Admin & JWT */}
        <Route path="/trace" element={<PublicTracePage />} />
        <Route path="/trace/:qrCode" element={<PublicTracePage />} />
        <Route path="/unauthorized" element={<UnauthorizedPage />} />

        <Route
          path="/login"
          element={
            <GuestOnlyRoute>
              <LoginPage />
            </GuestOnlyRoute>
          }
        />

        {/* Khu vực quản trị nội bộ yêu cầu JWT + vai trò ADMIN hoặc SALESPERSON */}
        <Route
          path="/admin"
          element={
            <RequireWebRole allowedRoles={['ADMIN', 'SALESPERSON']}>
              <EnterpriseLayout />
            </RequireWebRole>
          }
        >
          <Route index element={<WorkspaceHomePage />} />
          <Route path="intake" element={<IntakePage />} />
          <Route path="devices" element={<DevicesPage />} />
          <Route path="devices/:deviceId" element={<DeviceDetailPage />} />
          <Route path="sales" element={<SalesPage />} />
          <Route path="warranties" element={<WarrantiesPage />} />

          {/* Các route chỉ dành riêng cho ADMIN */}
          <Route
            path="dashboard"
            element={
              <RequireWebRole allowedRoles={['ADMIN']}>
                <DashboardPage />
              </RequireWebRole>
            }
          />
          <Route
            path="approvals"
            element={
              <RequireWebRole allowedRoles={['ADMIN']}>
                <ApprovalsPage />
              </RequireWebRole>
            }
          />
          <Route
            path="parts"
            element={
              <RequireWebRole allowedRoles={['ADMIN']}>
                <PartsInventoryPage />
              </RequireWebRole>
            }
          />
          <Route
            path="users"
            element={
              <RequireWebRole allowedRoles={['ADMIN']}>
                <UsersPage />
              </RequireWebRole>
            }
          />
          <Route
            path="audit-logs"
            element={
              <RequireWebRole allowedRoles={['ADMIN']}>
                <CatalogAndAuditPage />
              </RequireWebRole>
            }
          />
        </Route>

        <Route path="/" element={<Navigate to="/admin" replace />} />
        <Route path="*" element={<NotFoundPage />} />
      </Routes>
    </Suspense>
  );
}

export default App;
