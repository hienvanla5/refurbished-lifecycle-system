import { Alert, Button, Card, Tag, Typography } from 'antd';
import { ArrowRight, QrCode, ShieldCheck } from 'lucide-react';
import { Link, useParams } from 'react-router-dom';

const QR_FORMAT_REGEX = /^[a-f0-9]{64}$/i;

export function PublicTracePage() {
  const { qrCode = '' } = useParams();
  const isNotFoundDemo = qrCode === 'not-found' || !qrCode.trim();
  const matchesHex64 = QR_FORMAT_REGEX.test(qrCode);

  return (
    <div className="public-trace-shell">
      <main className="public-trace-container">
        <header
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: 12,
            paddingBottom: 8,
            borderBottom: '1px solid var(--border-hairline)',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, minWidth: 0 }}>
            <div
              style={{
                width: 36,
                height: 36,
                borderRadius: 9,
                backgroundColor: '#0F766E',
                display: 'grid',
                placeItems: 'center',
                flexShrink: 0,
              }}
            >
              <ShieldCheck size={19} color="#FFFFFF" aria-hidden="true" />
            </div>
            <div style={{ minWidth: 0 }}>
              <div style={{ fontWeight: 700, fontSize: 15, color: 'var(--text-primary)' }}>
                Hộ chiếu Thiết bị
              </div>
              <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
                Thông tin kiểm định công khai
              </div>
            </div>
          </div>

          <Tag color="green" style={{ margin: 0, flexShrink: 0 }}>
            Công khai
          </Tag>
        </header>

        {isNotFoundDemo ? (
          <Card style={{ borderRadius: 12, border: '1px solid var(--border-hairline)' }}>
            <Typography.Title level={3} style={{ marginTop: 0, fontSize: 20 }}>
              Không tìm thấy thông tin thiết bị
            </Typography.Title>
            <Typography.Paragraph style={{ color: 'var(--text-secondary)' }}>
              Mã QR không tồn tại hoặc thiết bị chưa được khóa hồ sơ để mở bán công khai.
            </Typography.Paragraph>
            <Link to="/trace/demo-passport-01">
              <Button type="primary" className="app-touch-target">
                Mở bản xem trước mẫu
              </Button>
            </Link>
          </Card>
        ) : (
          <>
            <Card style={{ borderRadius: 12, border: '1px solid var(--border-hairline)' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 12 }}>
                <QrCode size={20} color="#0F766E" aria-hidden="true" />
                <Typography.Title level={2} style={{ margin: 0, fontSize: 18 }}>
                  Tra cứu nguồn gốc thiết bị
                </Typography.Title>
              </div>

              <div
                style={{
                  backgroundColor: 'var(--surface-subtle)',
                  border: '1px solid var(--border-hairline)',
                  borderRadius: 8,
                  padding: '10px 12px',
                  marginBottom: 12,
                }}
              >
                <div style={{ fontSize: 12, color: 'var(--text-muted)', marginBottom: 4 }}>
                  Mã tra cứu QR
                </div>
                <div className="mono-code" style={{ fontSize: 13, color: 'var(--text-primary)' }}>
                  {qrCode}
                </div>
              </div>

              <Tag color={matchesHex64 ? 'cyan' : 'default'}>
                {matchesHex64
                  ? 'Mã tra cứu hợp lệ — Sẵn sàng hiển thị hồ sơ'
                  : 'Bản xem trước giao diện tra cứu'}
              </Tag>
            </Card>

            <Alert
              type="info"
              showIcon
              title="Cam kết bảo mật thông tin cá nhân"
              description="Trang này hoàn toàn công khai, không yêu cầu đăng nhập và không hiển thị họ tên, SĐT hay giấy tờ của chủ máy trước đây."
            />

            <Card style={{ borderRadius: 12, border: '1px solid var(--border-hairline)' }}>
              <Typography.Title level={4} style={{ marginTop: 0, fontSize: 15 }}>
                Thông tin hiển thị khi thiết bị mở bán
              </Typography.Title>
              <ol
                style={{
                  margin: 0,
                  paddingLeft: 18,
                  color: 'var(--text-secondary)',
                  fontSize: 14,
                  lineHeight: 1.7,
                }}
              >
                <li>Tình trạng pin thực tế sau kiểm tra</li>
                <li>Lịch sử linh kiện đã thay thế (nếu có)</li>
                <li>Điểm và xếp hạng chất lượng tổng thể</li>
                <li>Thời hạn bảo hành điện tử đi kèm</li>
                <li>Chi tiết 25 hạng mục kiểm tra và ảnh 4 góc</li>
              </ol>
            </Card>
          </>
        )}

        <footer
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            gap: 12,
            flexWrap: 'wrap',
            paddingTop: 8,
            fontSize: 13,
            color: 'var(--text-muted)',
          }}
        >
          <span>Hệ thống Kiểm định &amp; Truy xuất Thiết bị</span>
          <Link
            to="/login"
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: 6,
              color: '#0F766E',
              fontWeight: 600,
              textDecoration: 'none',
            }}
          >
            <span>Đăng nhập nhân sự</span>
            <ArrowRight size={14} aria-hidden="true" />
          </Link>
        </footer>
      </main>
    </div>
  );
}
