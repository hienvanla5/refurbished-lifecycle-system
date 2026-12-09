import { Alert, Button, Card, Descriptions, Grid, Table, Tag, Typography } from 'antd';
import { ArrowRight, RefreshCw } from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';

import { authApi } from '../api/authApi';
import { humanizeApiMessage } from '../constants/deviceMeta';
import { ROLE_META, getAccessibleNavItems } from '../constants/navigation';
import { useAuth } from '../context/authContextStore';

export function WorkspaceHomePage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const screens = Grid.useBreakpoint();
  const isTabletOrDesktop = screens.md !== false;

  const [healthState, setHealthState] = useState({
    loading: true,
    ready: false,
    statusText: 'Đang kiểm tra kết nối máy chủ...',
    error: null,
  });

  const checkHealth = useCallback(async () => {
    setHealthState((prev) => ({ ...prev, loading: true, error: null }));
    try {
      await authApi.getHealth(true);
      setHealthState({
        loading: false,
        ready: true,
        statusText: 'Hệ thống đang hoạt động bình thường',
        error: null,
      });
    } catch (err) {
      setHealthState({
        loading: false,
        ready: false,
        statusText: 'Chưa kết nối được tới máy chủ',
        error: humanizeApiMessage(err.message) || 'Không kết nối được tới máy chủ.',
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
    label: 'Nhân sự nội bộ',
    tagColor: 'default',
    scopeSummary: '',
  };
  const displayRoleLabel = user?.is_root_admin ? 'Quản trị gốc' : roleMeta.label;
  const accessibleModules = useMemo(
    () => getAccessibleNavItems(user?.role).filter((item) => item.path !== '/admin'),
    [user?.role],
  );

  const columns = [
    {
      title: 'Chức năng',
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
      title: 'Tình trạng',
      dataIndex: 'phaseStatus',
      key: 'phaseStatus',
      width: 160,
      render: (value) => (
        <Tag color={value === 'Sẵn sàng' ? 'green' : 'default'} style={{ margin: 0 }}>
          {value}
        </Tag>
      ),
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
              Xin chào, {user?.full_name || 'Đồng nghiệp'}
            </Typography.Title>
            <Typography.Text style={{ color: 'var(--text-secondary)' }}>
              {roleMeta.scopeSummary}
            </Typography.Text>
          </div>
          <Tag color={roleMeta.tagColor} style={{ fontSize: 13, padding: '4px 10px', margin: 0 }}>
            {displayRoleLabel}
          </Tag>
        </div>

        <Descriptions bordered size="small" column={{ xs: 1, sm: 2, md: 3 }}>
          <Descriptions.Item label="Nhân sự">
            <span>{user?.full_name || 'Chưa cập nhật'}</span>
          </Descriptions.Item>
          <Descriptions.Item label="Vai trò">
            <span>{displayRoleLabel}</span>
          </Descriptions.Item>
          <Descriptions.Item label="Phiên làm việc">
            <Tag color="green" style={{ margin: 0 }}>
              Đang hoạt động
            </Tag>
          </Descriptions.Item>
        </Descriptions>
      </Card>

      <Card
        title="Tình trạng kết nối hệ thống"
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
            title="Chưa kết nối được tới máy chủ"
            description={healthState.error}
          />
        ) : (
          <Alert
            type="success"
            showIcon
            title={healthState.statusText}
            description={
              healthState.ready
                ? 'Cơ sở dữ liệu đã sẵn sàng tiếp nhận thao tác.'
                : 'Đang kiểm tra phản hồi từ máy chủ...'
            }
          />
        )}
      </Card>

      <Card
        title={`Chức năng dành cho bạn (${accessibleModules.length} mục)`}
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
            scroll={{ x: 540 }}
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
                  <Tag
                    color={item.phaseStatus === 'Sẵn sàng' ? 'green' : 'default'}
                    style={{ margin: 0 }}
                  >
                    {item.phaseStatus}
                  </Tag>
                </div>
                <div style={{ fontSize: 13, color: 'var(--text-secondary)' }}>
                  {item.description}
                </div>
                <div style={{ display: 'flex', justifyContent: 'flex-end', paddingTop: 4 }}>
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
