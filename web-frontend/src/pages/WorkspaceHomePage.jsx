import { Alert, Button, Card, Descriptions, Grid, Table, Tag, Typography } from 'antd';
import { ArrowRight, RefreshCw } from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';

import { authApi } from '../api/authApi';
import { ROLE_META, getAccessibleNavItems } from '../constants/navigation';
import { useAuth } from '../context/authContextStore';

export function WorkspaceHomePage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const screens = Grid.useBreakpoint();
  const isTabletOrDesktop = screens.md !== false;

  const [healthState, setHealthState] = useState({
    loading: true,
    statusText: 'Đang kiểm tra kết nối API...',
    database: 'not_checked',
    error: null,
  });

  const checkHealth = useCallback(async () => {
    setHealthState((prev) => ({ ...prev, loading: true, error: null }));
    try {
      const res = await authApi.getHealth(true);
      setHealthState({
        loading: false,
        statusText: res.message || 'Backend API đang hoạt động',
        database: res.data?.database || 'connected',
        error: null,
      });
    } catch (err) {
      setHealthState({
        loading: false,
        statusText: 'Không kết nối được tới máy chủ Backend',
        database: 'unreachable',
        error: err.message,
      });
    }
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => {
      checkHealth();
    }, 0);
    return () => clearTimeout(timer);
  }, [checkHealth]);

  const roleMeta = ROLE_META[user?.role] || {
    label: user?.role,
    tagColor: 'default',
    scopeSummary: '',
  };
  const accessibleModules = useMemo(
    () => getAccessibleNavItems(user?.role).filter((item) => item.path !== '/admin'),
    [user?.role],
  );

  const columns = [
    {
      title: 'Phân hệ chức năng',
      dataIndex: 'label',
      key: 'label',
      render: (value, record) => (
        <div>
          <div style={{ fontWeight: 600, color: 'var(--text-primary)' }}>{value}</div>
          <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>{record.description}</div>
        </div>
      ),
    },
    {
      title: 'Mã WBS',
      dataIndex: 'taskRef',
      key: 'taskRef',
      width: 210,
      render: (value) => (
        <span className="mono-code" style={{ whiteSpace: 'nowrap' }}>
          {value}
        </span>
      ),
    },
    {
      title: 'Trạng thái',
      dataIndex: 'phaseStatus',
      key: 'phaseStatus',
      width: 150,
      render: (value) => <Tag style={{ margin: 0 }}>{value}</Tag>,
    },
    {
      title: 'Thao tác',
      key: 'action',
      width: 120,
      render: (_, record) => (
        <Button
          size="small"
          type="link"
          icon={<ArrowRight size={14} />}
          iconPlacement="end"
          onClick={() => navigate(record.path)}
          style={{ paddingInline: 0 }}
        >
          Mở trang
        </Button>
      ),
    },
  ];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
      <Card
        style={{
          borderRadius: 12,
          border: '1px solid var(--border-hairline)',
        }}
      >
        <div
          style={{
            display: 'flex',
            flexWrap: 'wrap',
            alignItems: 'flex-start',
            justifyContent: 'space-between',
            gap: 12,
            marginBottom: 16,
          }}
        >
          <div style={{ minWidth: 0, flex: '1 1 260px' }}>
            <Typography.Title level={3} style={{ margin: '0 0 6px', fontSize: 22 }}>
              Xin chào, {user?.full_name || user?.username}
            </Typography.Title>
            <Typography.Text style={{ color: 'var(--text-secondary)' }}>
              {roleMeta.scopeSummary}
            </Typography.Text>
          </div>
          <Tag color={roleMeta.tagColor} style={{ fontSize: 13, padding: '4px 10px', margin: 0 }}>
            {roleMeta.label}
          </Tag>
        </div>

        <Descriptions bordered size="small" column={{ xs: 1, sm: 2, md: 3 }}>
          <Descriptions.Item label="Mã nhân sự">
            <span className="mono-code">{user?.user_id}</span>
          </Descriptions.Item>
          <Descriptions.Item label="Tên đăng nhập">
            <span className="mono-code">@{user?.username}</span>
          </Descriptions.Item>
          <Descriptions.Item label="Xác thực JWT">
            <Tag color="green" style={{ margin: 0 }}>
              Hợp lệ (/auth/me)
            </Tag>
          </Descriptions.Item>
        </Descriptions>
      </Card>

      <Card
        title="Trạng thái kết nối Backend &amp; PostgreSQL"
        extra={
          <Button
            size="small"
            icon={<RefreshCw size={14} />}
            loading={healthState.loading}
            onClick={checkHealth}
          >
            Kiểm tra lại
          </Button>
        }
        style={{
          borderRadius: 12,
          border: '1px solid var(--border-hairline)',
        }}
      >
        {healthState.error ? (
          <Alert
            type="warning"
            showIcon
            title="Chưa kết nối được API Backend"
            description={healthState.error}
          />
        ) : (
          <Alert
            type="success"
            showIcon
            title={healthState.statusText}
            description={
              <span>
                Trạng thái CSDL PostgreSQL:{' '}
                <strong className="mono-code">{healthState.database}</strong>
              </span>
            }
          />
        )}
      </Card>

      <Card
        title={`Danh mục nghiệp vụ được cấp quyền (${accessibleModules.length} phân hệ)`}
        style={{
          borderRadius: 12,
          border: '1px solid var(--border-hairline)',
        }}
      >
        {isTabletOrDesktop ? (
          <Table
            rowKey="key"
            dataSource={accessibleModules}
            columns={columns}
            pagination={false}
            scroll={{ x: 680 }}
          />
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            {accessibleModules.map((item) => (
              <div
                key={item.key}
                style={{
                  border: '1px solid var(--border-hairline)',
                  borderRadius: 10,
                  padding: 12,
                  display: 'flex',
                  flexDirection: 'column',
                  gap: 8,
                }}
              >
                <div
                  style={{
                    display: 'flex',
                    justifyContent: 'space-between',
                    alignItems: 'flex-start',
                    gap: 8,
                    flexWrap: 'wrap',
                  }}
                >
                  <div style={{ fontWeight: 600, color: 'var(--text-primary)' }}>{item.label}</div>
                  <Tag style={{ margin: 0 }}>{item.phaseStatus}</Tag>
                </div>
                <div style={{ fontSize: 13, color: 'var(--text-secondary)' }}>
                  {item.description}
                </div>
                <div
                  style={{
                    display: 'flex',
                    justifyContent: 'space-between',
                    alignItems: 'center',
                    gap: 8,
                    paddingTop: 4,
                  }}
                >
                  <span className="mono-code" style={{ fontSize: 12, color: 'var(--text-muted)' }}>
                    {item.taskRef}
                  </span>
                  <Button
                    size="small"
                    type="link"
                    icon={<ArrowRight size={14} />}
                    iconPlacement="end"
                    onClick={() => navigate(item.path)}
                    style={{ paddingInline: 0 }}
                  >
                    Mở trang
                  </Button>
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}
