import { Button, Card, Tag, Typography } from 'antd';
import { ArrowLeft } from 'lucide-react';
import { useLocation, useNavigate } from 'react-router-dom';

import { findNavItemByPath } from '../constants/navigation';

export function ModuleScaffoldPage() {
  const location = useLocation();
  const navigate = useNavigate();
  const moduleMeta = findNavItemByPath(location.pathname);

  return (
    <Card
      style={{
        borderRadius: 12,
        border: '1px solid var(--border-hairline)',
        maxWidth: 760,
      }}
    >
      <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10, marginBottom: 12 }}>
        <Tag color="cyan" style={{ margin: 0 }}>
          {moduleMeta?.phaseStatus || 'Đang phát triển'}
        </Tag>
      </div>

      <Typography.Title level={3} style={{ margin: '0 0 8px' }}>
        {moduleMeta?.label || 'Chức năng đang hoàn thiện'}
      </Typography.Title>

      <Typography.Paragraph style={{ color: 'var(--text-secondary)', marginBottom: 20 }}>
        {moduleMeta?.description ||
          'Chức năng này đang được hoàn thiện và sẽ mở sử dụng trong bản cập nhật tiếp theo.'}
      </Typography.Paragraph>

      <Button
        icon={<ArrowLeft size={15} />}
        onClick={() => navigate('/admin')}
        className="app-touch-target"
      >
        Quay lại Tổng quan
      </Button>
    </Card>
  );
}
