import { Alert, Button, Descriptions, Divider, Tag, Typography } from 'antd';
import { ArrowRight, CheckCircle2, RotateCcw, UserPlus } from 'lucide-react';

import {
  DEVICE_STATUS_META,
  DEVICE_TYPE_META,
  formatDateTimeVi,
  formatVnd,
} from '../../constants/deviceMeta';
import { LinkButton } from '../common/LinkButton';
import { FourAngleImageUploader } from '../devices/FourAngleImageUploader';

export function IntakeConfirmationPanel({
  receipt,
  onResetForNewDevice,
  onReuseSeller,
  onImagesUpdated,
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
  const detailPath = receipt.device_id ? `/admin/devices/${receipt.device_id}` : '/admin/devices';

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

      <Divider style={{ marginBlock: 4 }} />

      {receipt.device_id === '9f8e7d6c-5b4a-4c3d-8e2f-1a0b9c8d7e6f' ? (
        <Alert
          type="info"
          showIcon
          title="Chế độ xem thử dữ liệu biên"
          description="Đang hiển thị phiếu mẫu kiểm thử giao diện; chọn chế độ Dữ liệu thật để tải ảnh lên máy chủ."
        />
      ) : (
        <FourAngleImageUploader
          deviceId={receipt.device_id}
          deviceStatus={receipt.status}
          initialUploadedAngles={receipt.uploaded_required_image_types || []}
          onStatusChange={onImagesUpdated}
        />
      )}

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

        <LinkButton
          to={detailPath}
          icon={<ArrowRight size={15} />}
          iconPlacement="end"
          className="app-touch-target"
        >
          Xem chi tiết thiết bị
        </LinkButton>
      </div>
    </section>
  );
}
