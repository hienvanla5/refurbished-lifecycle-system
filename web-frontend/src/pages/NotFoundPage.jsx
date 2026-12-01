import { Button, Card, Result } from 'antd';
import { useNavigate } from 'react-router-dom';

export function NotFoundPage() {
  const navigate = useNavigate();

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
          status="404"
          title="Không tìm thấy trang (404)"
          subTitle="Đường dẫn bạn truy cập không tồn tại hoặc đã được di chuyển."
          extra={
            <Button type="primary" onClick={() => navigate('/admin')}>
              Quay về trang chủ quản trị
            </Button>
          }
        />
      </Card>
    </main>
  );
}
