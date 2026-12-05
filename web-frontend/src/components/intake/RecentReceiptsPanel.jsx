import { Alert, Button, Empty, Skeleton, Tag, Typography } from 'antd';
import { RefreshCw } from 'lucide-react';
import { Link } from 'react-router-dom';

import {
  DEVICE_STATUS_META,
  formatDateTimeVi,
} from '../../constants/deviceMeta';

export function RecentReceiptsPanel({
  items,
  totalCount,
  loading,
  error,
  onReload,
}) {
  return (
    <section
      aria-label="Phiếu tiếp nhận gần đây"
      style={{
        backgroundColor: '#FFFFFF',
        border: '1px solid var(--border-hairline)',
        borderRadius: 12,
        padding: 20,
        display: 'flex',
        flexDirection: 'column',
        gap: 14,
      }}
    >
      <div
        style={{
          display: 'flex',
          flexWrap: 'wrap',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 10,
        }}
      >
        <div style={{ minWidth: 0 }}>
          <Typography.Title level={4} style={{ margin: 0, fontSize: 16, lineHeight: 1.35 }}>
            Phiếu tiếp nhận gần đây
          </Typography.Title>
          <Typography.Text style={{ fontSize: 12.5, color: 'var(--text-secondary)' }}>
            <span className="tabular-nums">{totalCount ?? items.length}</span> thiết bị đã ghi nhận
          </Typography.Text>
        </div>

        <Button
          size="small"
          icon={<RefreshCw size={14} />}
          loading={loading}
          onClick={onReload}
          className="app-touch-target"
        >
          Làm mới
        </Button>
      </div>

      {error ? (
        <Alert
          type="error"
          showIcon
          title="Chưa tải được danh sách"
          description={error}
          action={
            <Button size="small" onClick={onReload}>
              Thử lại
            </Button>
          }
        />
      ) : loading && items.length === 0 ? (
        <Skeleton active paragraph={{ rows: 4 }} />
      ) : items.length === 0 ? (
        <Empty
          image={Empty.PRESENTED_IMAGE_SIMPLE}
          description="Chưa có phiếu nào. Quét IMEI ở biểu mẫu bên cạnh để bắt đầu."
        />
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
          {items.map((device) => {
            const statusMeta = DEVICE_STATUS_META[device.status] || {
              label: device.status,
              tagColor: 'default',
            };
            const modelTitle = device.device_model
              ? `${device.device_model.brand} ${device.device_model.model_name} (${device.device_model.storage_capacity})`
              : 'Thiết bị';

            return (
              <div
                key={device.device_id}
                style={{
                  border: '1px solid var(--border-hairline)',
                  borderRadius: 10,
                  padding: '10px 12px',
                  backgroundColor: '#FFFFFF',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: 6,
                  minWidth: 0,
                }}
              >
                <div
                  style={{
                    display: 'flex',
                    alignItems: 'flex-start',
                    justifyContent: 'space-between',
                    gap: 8,
                    minWidth: 0,
                  }}
                >
                  <Link
                    to={`/admin/devices/${device.device_id}`}
                    className="mono-code"
                    style={{
                      fontWeight: 600,
                      fontSize: 13,
                      color: '#0F766E',
                      minWidth: 0,
                      textDecoration: 'none',
                    }}
                  >
                    {device.receipt_code}
                  </Link>
                  <Tag
                    color={statusMeta.tagColor}
                    style={{ margin: 0, whiteSpace: 'nowrap', flexShrink: 0 }}
                  >
                    {statusMeta.label}
                  </Tag>
                </div>

                <div
                  style={{
                    fontSize: 13.5,
                    fontWeight: 600,
                    color: 'var(--text-primary)',
                    lineHeight: 1.4,
                    overflowWrap: 'anywhere',
                  }}
                >
                  {modelTitle}
                </div>

                <div
                  style={{
                    display: 'flex',
                    flexWrap: 'wrap',
                    justifyContent: 'space-between',
                    gap: 6,
                    fontSize: 12,
                    color: 'var(--text-secondary)',
                    lineHeight: 1.4,
                  }}
                >
                  <span>
                    IMEI: <span className="mono-nowrap">{device.imei_1}</span>
                  </span>
                  <span className="tabular-nums">{formatDateTimeVi(device.created_at)}</span>
                </div>

                <div
                  style={{
                    display: 'flex',
                    flexWrap: 'wrap',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    gap: 6,
                    fontSize: 12,
                  }}
                >
                  <span style={{ color: 'var(--text-secondary)', overflowWrap: 'anywhere' }}>
                    {device.seller?.full_name
                      ? `Khách bán: ${device.seller.full_name}${
                          device.seller.masked_phone_number
                            ? ` (${device.seller.masked_phone_number})`
                            : ''
                        }`
                      : 'Khách bán: Chưa rõ thông tin'}
                  </span>
                  <Tag
                    color={device.has_required_images ? 'success' : 'orange'}
                    style={{ margin: 0, whiteSpace: 'nowrap', flexShrink: 0 }}
                  >
                    {device.has_required_images
                      ? 'Đủ 4 ảnh'
                      : `Ảnh ${device.uploaded_required_image_types?.length || 0}/4`}
                  </Tag>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}
