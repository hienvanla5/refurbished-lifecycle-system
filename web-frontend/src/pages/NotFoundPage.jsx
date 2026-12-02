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
          title="Không tìm thấy trang"
          subTitle="Đường dẫn bạn vừa mở không tồn tại hoặc đã được chuyển sang mục khác."
          extra={
            <Button type="primary" onClick={() => navigate('/admin')}>
              Quay về trang chủ
            </Button>
          }
        />
      </Card>
    </main>
  );
}
