import { Avatar, Button, Modal, Typography } from 'antd';
import { LogOut } from 'lucide-react';

import { ROLE_META } from '../../constants/navigation';

const { Text } = Typography;

/**
 * Hộp thoại xác nhận đăng xuất dùng chung cho khu quản trị Web.
 * Ngăn bấm nhầm làm mất dữ liệu biểu mẫu đang nhập dở trên màn hình.
 */
export function LogoutConfirmModal({ open, user, onCancel, onConfirm }) {
  const roleInfo = ROLE_META[user?.role] || { label: 'Nhân sự nội bộ' };
  const roleLabel = user?.is_root_admin ? 'Quản trị gốc' : roleInfo.label || 'Nhân sự nội bộ';
  const displayName = user?.full_name || user?.username || 'Tài khoản hiện tại';
  const avatarInitial = displayName.trim().charAt(0).toUpperCase() || '?';

  return (
    <Modal
      open={open}
      onCancel={onCancel}
      centered
      width={420}
      destroyOnHidden
      title={
        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          <span
            style={{
              width: 34,
              height: 34,
              borderRadius: 9,
              backgroundColor: '#FEF2F2',
              border: '1px solid #FECACA',
              color: '#DC2626',
              display: 'inline-flex',
              alignItems: 'center',
              justifyContent: 'center',
              flexShrink: 0,
            }}
          >
            <LogOut size={17} aria-hidden="true" />
          </span>
          <span style={{ fontSize: 16, fontWeight: 700, color: 'var(--text-primary)' }}>
            Xác nhận đăng xuất
          </span>
        </div>
      }
      footer={
        <div
          style={{
            display: 'flex',
            justifyContent: 'flex-end',
            gap: 10,
            flexWrap: 'wrap',
            marginTop: 8,
          }}
        >
          <Button className="app-touch-target" onClick={onCancel}>
            Ở lại
          </Button>
          <Button
            type="primary"
            danger
            className="app-touch-target"
            icon={<LogOut size={15} aria-hidden="true" />}
            onClick={onConfirm}
          >
            Đăng xuất
          </Button>
        </div>
      }
    >
      <div style={{ display: 'flex', flexDirection: 'column', gap: 14, paddingTop: 6 }}>
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: 12,
            padding: '10px 12px',
            borderRadius: 10,
            border: '1px solid var(--border-hairline)',
            backgroundColor: 'var(--surface-subtle)',
            minWidth: 0,
          }}
        >
          <Avatar
            size={38}
            style={{
              backgroundColor: '#0F766E',
              color: '#FFFFFF',
              fontWeight: 600,
              flexShrink: 0,
            }}
          >
            {avatarInitial}
          </Avatar>
          <div style={{ minWidth: 0, flex: '1 1 auto' }}>
            <div
              style={{
                fontWeight: 600,
                fontSize: 14,
                color: 'var(--text-primary)',
                overflowWrap: 'anywhere',
                lineHeight: 1.35,
              }}
            >
              {displayName}
            </div>
            <div
              style={{
                fontSize: 12.5,
                color: 'var(--text-secondary)',
                overflowWrap: 'anywhere',
                lineHeight: 1.35,
              }}
            >
              {user?.username ? `@${user.username} · ` : ''}
              {roleLabel}
            </div>
          </div>
        </div>

        <Text style={{ fontSize: 14, color: 'var(--text-secondary)', lineHeight: 1.55 }}>
          Phiên làm việc hiện tại sẽ kết thúc và dữ liệu biểu mẫu chưa lưu trên màn hình sẽ bị mất.
        </Text>
      </div>
    </Modal>
  );
}
