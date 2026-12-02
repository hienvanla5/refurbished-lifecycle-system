import { Alert, Button, Descriptions, Tag, Typography } from 'antd';
import { ArrowRight, CheckCircle2, RotateCcw, ShieldCheck, UserPlus } from 'lucide-react';
import { Link } from 'react-router-dom';

import {
  DEVICE_STATUS_META,
  DEVICE_TYPE_META,
  REQUIRED_IMAGE_ANGLE_META,
  formatDateTimeVi,
  formatVnd,
} from '../../constants/deviceMeta';

export function IntakeConfirmationPanel({
  receipt,
  onResetForNewDevice,
  onReuseSeller,
}) {
  if (!receipt) {
    return null;
  }

  const statusMeta = DEVICE_STATUS_META[receipt.status] || {
    label: receipt.status,
    tagColor: 'default',
  };
  const deviceTypeMeta = DEVICE_TYPE_META[receipt.device_model?.device_type] || {
    label: receipt.device_model?.device_type || 'Thiết bị',
    tagColor: 'default',
  };
  const missingAngles = Array.isArray(receipt.missing_image_types)
    ? receipt.missing_image_types
    : ['FRONT', 'BACK', 'LEFT_EDGE', 'RIGHT_EDGE'];

  return (
    <section
      aria-label="Thông tin phiếu tiếp nhận vừa tạo"
      style={{
        backgroundColor: '#FFFFFF',
        border: '1px solid #0F766E',
        borderRadius: 12,
        padding: 20,
        display: 'flex',
        flexDirection: 'column',
        gap: 16,
      }}
    >
      <div
        style={{
          display: 'flex',
          flexWrap: 'wrap',
          alignItems: 'flex-start',
          justifyContent: 'space-between',
          gap: 12,
          paddingBottom: 12,
          borderBottom: '1px solid var(--border-hairline)',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'flex-start', gap: 10, minWidth: 0, flex: '1 1 240px' }}>
          <div
            style={{
              width: 36,
              height: 36,
              borderRadius: 8,
              backgroundColor: '#CCFBF1',
              color: '#0F766E',
              display: 'grid',
              placeItems: 'center',
              flexShrink: 0,
            }}
          >
            <CheckCircle2 size={20} strokeWidth={2} aria-hidden="true" />
          </div>
          <div style={{ minWidth: 0 }}>
            <Typography.Title level={4} style={{ margin: 0, fontSize: 17, lineHeight: 1.35 }}>
              Tiếp nhận thiết bị thành công
            </Typography.Title>
            <div style={{ fontSize: 13, color: 'var(--text-secondary)', marginTop: 2 }}>
              Mã phiếu:{' '}
              <strong className="mono-nowrap" style={{ color: '#0F766E', fontSize: 14 }}>
                {receipt.receipt_code}
              </strong>
              {' · '}
              <span className="tabular-nums">{formatDateTimeVi(receipt.created_at)}</span>
            </div>
          </div>
        </div>

        <Tag color={statusMeta.tagColor} style={{ margin: 0, fontWeight: 600, flexShrink: 0 }}>
          {statusMeta.label}
        </Tag>
      </div>

      <Descriptions
        bordered
        size="small"
        column={{ xs: 1, md: 2 }}
        styles={{ label: { color: 'var(--text-secondary)' } }}
      >
        <Descriptions.Item label="Dòng máy" span={{ xs: 1, md: 2 }}>
          <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 8 }}>
            <span style={{ fontWeight: 600, overflowWrap: 'anywhere' }}>
              {receipt.device_model?.brand} {receipt.device_model?.model_name} (
              {receipt.device_model?.storage_capacity})
            </span>
            <Tag color={deviceTypeMeta.tagColor} style={{ margin: 0 }}>
              {deviceTypeMeta.label}
            </Tag>
          </div>
        </Descriptions.Item>
        <Descriptions.Item label="IMEI 1">
          <span className="mono-nowrap">{receipt.imei_1}</span>
        </Descriptions.Item>
        <Descriptions.Item label="IMEI 2">
          {receipt.imei_2 ? (
            <span className="mono-nowrap">{receipt.imei_2}</span>
          ) : (
            <span style={{ color: 'var(--text-secondary)' }}>Không có</span>
          )}
        </Descriptions.Item>
        <Descriptions.Item label="Số Serial">
          <span className="mono-code">{receipt.serial_number || 'Không có'}</span>
        </Descriptions.Item>
        <Descriptions.Item label="Màu & Giá tham khảo">
          <span style={{ overflowWrap: 'anywhere' }}>{receipt.color || 'Chưa ghi'}</span>
          {' · '}
          <span className="tabular-nums" style={{ fontWeight: 600, whiteSpace: 'nowrap' }}>
            {formatVnd(receipt.device_model?.base_market_price)}
          </span>
        </Descriptions.Item>
        <Descriptions.Item label="Người bán" span={{ xs: 1, md: 2 }}>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 4, minWidth: 0 }}>
            <div style={{ fontWeight: 600, overflowWrap: 'anywhere' }}>
              {receipt.seller?.full_name}
            </div>
            <div style={{ fontSize: 12.5, color: 'var(--text-secondary)', overflowWrap: 'anywhere' }}>
              SĐT: <span className="mono-code">{receipt.seller?.masked_phone_number}</span>
              {receipt.seller?.masked_cccd_number ? (
                <>
                  {' · '}CCCD:{' '}
                  <span className="mono-code">{receipt.seller.masked_cccd_number}</span>
                </>
              ) : null}
            </div>
          </div>
        </Descriptions.Item>
      </Descriptions>

      <Alert
        type={receipt.has_required_images ? 'success' : 'warning'}
        showIcon
        icon={<ShieldCheck size={16} />}
        title={
          receipt.has_required_images
            ? 'Đã đủ 4 ảnh góc — Sẵn sàng kiểm định'
            : `Cần chụp bổ sung ${missingAngles.length}/4 ảnh góc trước khi kiểm định`
        }
        description={
          receipt.has_required_images ? (
            'Thiết bị đã đủ điều kiện để Kỹ thuật viên nhận kiểm tra.'
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8, marginTop: 4 }}>
              <span style={{ fontSize: 13 }}>
                Tải đủ 4 góc dưới đây để chuyển máy sang hàng đợi của Kỹ thuật viên:
              </span>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                {missingAngles.map((angle) => (
                  <Tag key={angle} color="orange" style={{ margin: 0 }}>
                    {REQUIRED_IMAGE_ANGLE_META[angle] || angle}
                  </Tag>
                ))}
              </div>
            </div>
          )
        }
      />

      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
        <Button
          type="primary"
          icon={<RotateCcw size={15} />}
          onClick={onResetForNewDevice}
          className="app-touch-target"
        >
          Tiếp nhận máy mới
        </Button>

        <Button
          icon={<UserPlus size={15} />}
          onClick={() => onReuseSeller(receipt.seller)}
          className="app-touch-target"
        >
          Nhận thêm máy cho khách này
        </Button>

        <Link to="/admin/devices">
          <Button
            icon={<ArrowRight size={15} />}
            iconPlacement="end"
            className="app-touch-target"
          >
            Xem danh sách thiết bị
          </Button>
        </Link>
      </div>
    </section>
  );
}
