import { Alert, Button, Card, Form, Grid, Input, Typography } from 'antd';
import { ArrowRight, Lock, QrCode, ShieldCheck, User } from 'lucide-react';
import { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';

import { useAuth } from '../context/authContextStore';

export function LoginPage() {
  const [form] = Form.useForm();
  const [submitting, setSubmitting] = useState(false);
  const [loginError, setLoginError] = useState(null);

  const screens = Grid.useBreakpoint();
  const isWide = screens.md !== false;

  const navigate = useNavigate();
  const location = useLocation();
  const { login, authNotice, clearAuthNotice } = useAuth();

  const handleSubmit = async (values) => {
    setSubmitting(true);
    setLoginError(null);
    clearAuthNotice();

    try {
      await login({
        username: values.username.trim(),
        password: values.password,
      });
      const redirectTo = location.state?.from?.pathname || '/admin';
      navigate(redirectTo, { replace: true });
    } catch (err) {
      setLoginError(err.message || 'Đăng nhập không thành công. Vui lòng thử lại.');
    } finally {
      setSubmitting(false);
    }
  };

  const activeAlertMessage = loginError || authNotice;

  return (
    <main
      style={{
        minHeight: '100dvh',
        backgroundColor: 'var(--surface-canvas)',
        display: 'grid',
        placeItems: 'center',
        padding: isWide ? 32 : 16,
      }}
    >
      <div
        style={{
          width: '100%',
          maxWidth: 980,
          display: 'grid',
          gridTemplateColumns: isWide ? '1.05fr 0.95fr' : '1fr',
          gap: isWide ? 32 : 20,
          alignItems: 'center',
        }}
      >
        <section
          aria-label="Thông tin cổng quản trị"
          style={{
            padding: isWide ? '8px 12px' : '4px 0',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 16 }}>
            <div
              style={{
                width: 42,
                height: 42,
                borderRadius: 10,
                backgroundColor: '#0F766E',
                display: 'grid',
                placeItems: 'center',
                flexShrink: 0,
              }}
            >
              <ShieldCheck size={22} color="#FFFFFF" strokeWidth={2} aria-hidden="true" />
            </div>
            <div>
              <div style={{ fontWeight: 700, fontSize: 18, color: 'var(--text-primary)' }}>
                RefurbCheck Portal
              </div>
              <div style={{ fontSize: 13, color: 'var(--text-secondary)' }}>
                Quản lý kiểm định &amp; vòng đời thiết bị điện tử cũ
              </div>
            </div>
          </div>

          <Typography.Title
            level={1}
            style={{
              fontSize: isWide ? 30 : 24,
              lineHeight: 1.25,
              letterSpacing: '-0.02em',
              margin: '0 0 12px',
              color: 'var(--text-primary)',
            }}
          >
            Đăng nhập Cổng Vận hành &amp; Quản trị
          </Typography.Title>

          <Typography.Paragraph
            style={{
              color: 'var(--text-secondary)',
              fontSize: 15,
              marginBottom: 20,
              maxWidth: '58ch',
            }}
          >
            Dành riêng cho nhân sự vận hành trên trình duyệt theo ma trận phân quyền RBAC.
          </Typography.Paragraph>

          <div
            style={{
              border: '1px solid var(--border-hairline)',
              borderRadius: 12,
              backgroundColor: '#FFFFFF',
              padding: 16,
              display: 'flex',
              flexDirection: 'column',
              gap: 12,
            }}
          >
            <div style={{ fontSize: 13, fontWeight: 600, color: 'var(--text-primary)' }}>
              Phân tách nền tảng theo vai trò
            </div>
            <div style={{ fontSize: 13, color: 'var(--text-secondary)', lineHeight: 1.55 }}>
              <strong>ADMIN &amp; SALESPERSON:</strong> Đăng nhập tại đây để tiếp nhận BM-01, theo dõi vòng đời, phê duyệt xuất kho, khóa phiếu bất biến và bán lẻ.
            </div>
            <div style={{ fontSize: 13, color: 'var(--text-secondary)', lineHeight: 1.55 }}>
              <strong>TECHNICIAN:</strong> Vui lòng sử dụng <strong>ứng dụng Android chuyên dụng</strong> để quét IMEI, chấm 25 hạng mục BM-02 và tra cứu trợ lý AI.
            </div>
          </div>

          <div style={{ marginTop: 16 }}>
            <Link
              to="/trace/demo-passport-01"
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: 8,
                fontSize: 14,
                fontWeight: 600,
                color: '#0F766E',
                textDecoration: 'none',
                paddingBlock: 6,
              }}
            >
              <QrCode size={16} aria-hidden="true" />
              <span>Xem thử trang tra cứu QR công khai (/trace/:qrCode)</span>
              <ArrowRight size={15} aria-hidden="true" />
            </Link>
          </div>
        </section>

        <Card
          style={{
            width: '100%',
            borderRadius: 12,
            border: '1px solid var(--border-hairline)',
            boxShadow: '0 4px 16px -4px rgba(15, 23, 42, 0.06)',
          }}
        >
          <Typography.Title level={3} style={{ marginTop: 0, marginBottom: 4, fontSize: 20 }}>
            Đăng nhập tài khoản
          </Typography.Title>
          <Typography.Paragraph style={{ color: 'var(--text-secondary)', marginBottom: 20 }}>
            Nhập tên đăng nhập và mật khẩu nội bộ được cấp.
          </Typography.Paragraph>

          {activeAlertMessage && (
            <Alert
              type={loginError ? 'error' : 'warning'}
              showIcon
              title={loginError ? 'Không thể đăng nhập' : 'Yêu cầu xác thực'}
              description={activeAlertMessage}
              style={{ marginBottom: 16 }}
            />
          )}

          <Form
            form={form}
            layout="vertical"
            requiredMark={false}
            onFinish={handleSubmit}
          >
            <Form.Item
              name="username"
              label="Tên đăng nhập"
              rules={[{ required: true, message: 'Vui lòng nhập tên đăng nhập' }]}
            >
              <Input
                size="large"
                prefix={<User size={16} color="#64748B" aria-hidden="true" />}
                placeholder="Ví dụ: admin hoặc salesperson"
                autoComplete="username"
                disabled={submitting}
              />
            </Form.Item>

            <Form.Item
              name="password"
              label="Mật khẩu"
              rules={[{ required: true, message: 'Vui lòng nhập mật khẩu' }]}
            >
              <Input.Password
                size="large"
                prefix={<Lock size={16} color="#64748B" aria-hidden="true" />}
                placeholder="Nhập mật khẩu"
                autoComplete="current-password"
                disabled={submitting}
              />
            </Form.Item>

            <Form.Item style={{ marginBottom: 0, marginTop: 8 }}>
              <Button
                type="primary"
                htmlType="submit"
                size="large"
                block
                loading={submitting}
                className="app-touch-target interactive-surface"
                style={{ fontWeight: 600 }}
              >
                Đăng nhập hệ thống
              </Button>
            </Form.Item>
          </Form>
        </Card>
      </div>
    </main>
  );
}
