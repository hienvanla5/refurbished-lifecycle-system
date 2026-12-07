import { Alert, Button, Empty, Skeleton, Tooltip, Typography } from 'antd';
import { ArrowRight, ChevronRight, RefreshCw } from 'lucide-react';
import { Link } from 'react-router-dom';

import { formatDateTimeVi } from '../../constants/deviceMeta';
import { StatusBadge } from '../common/StatusBadge';

export function RecentReceiptsPanel({
  items,
  totalCount,
  loading,
  error,
  onReload,
}) {
  const safeTotal = Number(totalCount ?? items.length);

  return (
    <section
      aria-label="Phiếu tiếp nhận gần đây"
      style={{
        backgroundColor: '#FFFFFF',
        border: '1px solid var(--border-hairline)',
        borderRadius: 12,
        boxShadow: '0 1px 2px rgba(15, 23, 42, 0.04)',
        padding: 20,
        display: 'flex',
        flexDirection: 'column',
        gap: 14,
      }}
    >
      <div
        style={{
          display: 'flex',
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
            Bấm vào phiếu để mở hồ sơ chi tiết (<span className="tabular-nums">{safeTotal}</span> thiết bị)
          </Typography.Text>
        </div>

        <Tooltip title="Tải lại danh sách mới nhất">
          <Button
            type="text"
            size="small"
            aria-label="Tải lại danh sách phiếu gần đây"
            icon={<RefreshCw size={15} />}
            loading={loading}
            onClick={onReload}
            className="app-touch-target"
            style={{ flexShrink: 0 }}
          />
        </Tooltip>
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
        <Skeleton active paragraph={{ rows: 5 }} />
      ) : items.length === 0 ? (
        <Empty
          image={Empty.PRESENTED_IMAGE_SIMPLE}
          description="Chưa có phiếu nào. Quét IMEI ở biểu mẫu bên cạnh để bắt đầu."
        />
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
          {items.map((device) => {
            const modelTitle = device.device_model
              ? `${device.device_model.brand} ${device.device_model.model_name} (${device.device_model.storage_capacity})`
              : 'Thiết bị';
            const uploadedAngles = device.uploaded_required_image_types?.length || 0;

            return (
              <Link
                key={device.device_id}
                to={`/admin/devices/${device.device_id}`}
                className="recent-receipt-card"
              >
                <div style={{ minWidth: 0, flex: 1, display: 'flex', flexDirection: 'column', gap: 5 }}>
                  <div
                    style={{
                      display: 'flex',
                      flexWrap: 'wrap',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      gap: 6,
                    }}
                  >
                    <span
                      style={{
                        fontSize: 13.5,
                        fontWeight: 600,
                        color: 'var(--text-primary)',
                        lineHeight: 1.35,
                        overflowWrap: 'anywhere',
                      }}
                    >
                      {modelTitle}
                    </span>
                    <StatusBadge status={device.status} size="sm" />
                  </div>

                  <div
                    style={{
                      display: 'flex',
                      flexWrap: 'wrap',
                      alignItems: 'center',
                      gap: '4px 10px',
                      fontSize: 12,
                      color: 'var(--text-secondary)',
                    }}
                  >
                    <span className="mono-nowrap" style={{ color: '#0F766E', fontWeight: 600 }}>
                      {device.receipt_code}
                    </span>
                    <span className="mono-nowrap">{device.imei_1}</span>
                  </div>

                  <div
                    style={{
                      display: 'flex',
                      flexWrap: 'wrap',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      gap: 6,
                      fontSize: 12,
                      color: 'var(--text-muted)',
                    }}
                  >
                    <span style={{ overflowWrap: 'anywhere' }}>
                      {device.seller?.full_name || 'Khách bán'} ·{' '}
                      <span className="tabular-nums">{formatDateTimeVi(device.created_at)}</span>
                    </span>
                    {!device.has_required_images ? (
                      <StatusBadge
                        variant="waiting"
                        size="sm"
                        dot={false}
                        label={`Thiếu ảnh (${uploadedAngles}/4)`}
                      />
                    ) : null}
                  </div>
                </div>

                <ChevronRight
                  size={16}
                  className="recent-receipt-chevron"
                  aria-hidden="true"
                />
              </Link>
            );
          })}
        </div>
      )}

      {safeTotal > 0 ? (
        <div
          style={{
            borderTop: '1px solid var(--border-hairline)',
            paddingTop: 12,
            display: 'flex',
            justifyContent: 'center',
          }}
        >
          <Link
            to="/admin/devices"
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: 6,
              fontSize: 13.5,
              fontWeight: 600,
              color: '#0F766E',
              textDecoration: 'none',
            }}
          >
            <span>
              Xem tất cả <span className="tabular-nums">{safeTotal}</span> phiếu
            </span>
            <ArrowRight size={15} aria-hidden="true" />
          </Link>
        </div>
      ) : null}
    </section>
  );
}
