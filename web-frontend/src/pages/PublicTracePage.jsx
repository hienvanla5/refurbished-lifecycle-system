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
                RefurbCheck DPP
              </div>
              <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
                Hộ chiếu Sản phẩm Số Công khai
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
              Không tìm thấy Hộ chiếu Sản phẩm Số
            </Typography.Title>
            <Typography.Paragraph style={{ color: 'var(--text-secondary)' }}>
              Mã QR không tồn tại trong hệ thống hoặc thiết bị chưa được khóa bất biến để phát hành công khai.
            </Typography.Paragraph>
            <Link to="/trace/demo-passport-01">
              <Button type="primary" className="app-touch-target">
                Mở bản xem trước hợp lệ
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
                  Mã định danh QR
                </div>
                <div className="mono-code" style={{ fontSize: 13, color: 'var(--text-primary)' }}>
                  {qrCode}
                </div>
              </div>

              <Tag color={matchesHex64 ? 'cyan' : 'default'}>
                {matchesHex64 ? 'Định dạng token 64 hex hợp lệ' : 'Chế độ xem trước khung Public Route'}
              </Tag>
            </Card>

            <Alert
              type="info"
              showIcon
              title="Cam kết bảo vệ quyền riêng tư (BR-06)"
              description="Trang công khai tách biệt hoàn toàn khỏi khu quản trị nội bộ, không yêu cầu đăng nhập và tuyệt đối không lưu hoặc hiển thị họ tên, SĐT hay số CCCD của người bán/người mua."
            />

            <Card style={{ borderRadius: 12, border: '1px solid var(--border-hairline)' }}>
              <Typography.Title level={4} style={{ marginTop: 0, fontSize: 15 }}>
                Thứ tự thông tin DPP (Triển khai đầy đủ ở BE-026 / WEB-015)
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
                <li>Tình trạng pin thực tế sau kiểm định / thay thế</li>
                <li>Lịch sử linh kiện đã thay thế (nếu có)</li>
                <li>Điểm &amp; Hạng chất lượng đã khóa bất biến</li>
                <li>Chính sách &amp; thời hạn bảo hành điện tử</li>
                <li>Chi tiết 25 hạng mục BM-02 &amp; thư viện ảnh 4 góc</li>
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
          <span>Refurbished Device Lifecycle System</span>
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
            <span>Cổng nhân sự</span>
            <ArrowRight size={14} aria-hidden="true" />
          </Link>
        </footer>
      </main>
    </div>
  );
}
