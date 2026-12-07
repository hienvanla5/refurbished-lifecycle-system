import { Alert, Button, Tag, Typography } from 'antd';
import { CheckCircle2, ExternalLink, Printer, QrCode } from 'lucide-react';
import { useState } from 'react';

import {
  DEVICE_STATUS_META,
  OVERALL_GRADE_META,
  formatDateTimeVi,
  formatVnd,
} from '../../constants/deviceMeta';
import { LinkButton } from '../common/LinkButton';
import { QrLabelModal } from './QrLabelModal';

const POST_LOCK_STATUSES = ['LOCKED', 'READY_FOR_SALE', 'SOLD', 'IN_WARRANTY'];

export function QrLabelActionPanel({
  device,
  devMode = 'live',
  onMarkedReady,
}) {
  const [modalOpen, setModalOpen] = useState(false);

  if (!device || !POST_LOCK_STATUSES.includes(device.status)) {
    return null;
  }

  const isLockedAwaitingLabel = device.status === 'LOCKED';
  const statusMeta = DEVICE_STATUS_META[device.status] || {
    label: device.status,
    tagColor: 'default',
  };
  const grade = device.latest_inspection?.overall_grade;
  const gradeMeta = grade ? OVERALL_GRADE_META[grade] : null;
  const retailPrice = device.latest_inspection?.final_retail_price;
  const lockedAt = device.latest_inspection?.locked_at;
  const qrCode = device.qr_code;

  return (
    <section
      aria-label="Tem QR truy xuất và xác nhận sẵn sàng bán"
      data-testid="qr-label-action-panel"
      style={{
        backgroundColor: '#FFFFFF',
        border: isLockedAwaitingLabel ? '1px solid #99F6E4' : '1px solid var(--border-hairline)',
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
          alignItems: 'flex-start',
          justifyContent: 'space-between',
          gap: 10,
        }}
      >
        <div style={{ minWidth: 0, flex: '1 1 240px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <QrCode size={18} color="#0F766E" aria-hidden="true" />
            <Typography.Title level={4} style={{ margin: 0, fontSize: 16.5, lineHeight: 1.35 }}>
              {isLockedAwaitingLabel
                ? 'In tem QR & Xác nhận sẵn sàng bán'
                : 'Tem QR truy xuất nguồn gốc'}
            </Typography.Title>
          </div>
          <Typography.Text
            style={{ fontSize: 13.5, color: 'var(--text-secondary)', display: 'block', marginTop: 4 }}
          >
            {isLockedAwaitingLabel
              ? 'Xem trước và in tem QR dán lên thiết bị, sau đó bấm xác nhận dán tem để đưa máy lên kệ bán lẻ.'
              : 'Thiết bị đã có mã QR cố định. Bạn có thể mở lại tem để in bổ sung bất cứ lúc nào.'}
          </Typography.Text>
        </div>

        <Tag color={statusMeta.tagColor} style={{ margin: 0, fontWeight: 600 }}>
          {statusMeta.label}
        </Tag>
      </div>

      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))',
          gap: 10,
        }}
      >
        <div
          style={{
            border: '1px solid #99F6E4',
            backgroundColor: '#F0FDFA',
            borderRadius: 10,
            padding: '10px 12px',
          }}
        >
          <div style={{ fontSize: 12, color: '#115E59', fontWeight: 500 }}>
            Giá bán lẻ niêm yết
          </div>
          <div className="tabular-nums" style={{ fontSize: 17, fontWeight: 700, color: '#0F766E' }}>
            {formatVnd(retailPrice)}
          </div>
        </div>

        <div
          style={{
            border: '1px solid var(--border-hairline)',
            backgroundColor: '#F8FAFC',
            borderRadius: 10,
            padding: '10px 12px',
          }}
        >
          <div style={{ fontSize: 12, color: 'var(--text-secondary)', fontWeight: 500 }}>
            Chất lượng niêm phong
          </div>
          <div className="tabular-nums" style={{ fontSize: 15, fontWeight: 700, color: 'var(--text-primary)' }}>
            {device.latest_inspection?.overall_score ?? '—'}/100
            {gradeMeta ? ` · ${gradeMeta.label}` : ''}
          </div>
        </div>

        <div
          style={{
            border: '1px solid var(--border-hairline)',
            backgroundColor: '#F8FAFC',
            borderRadius: 10,
            padding: '10px 12px',
          }}
        >
          <div style={{ fontSize: 12, color: 'var(--text-secondary)', fontWeight: 500 }}>
            Thời điểm khóa hồ sơ
          </div>
          <div className="tabular-nums" style={{ fontSize: 13.5, fontWeight: 600, color: 'var(--text-primary)' }}>
            {formatDateTimeVi(lockedAt)}
          </div>
        </div>
      </div>

      {isLockedAwaitingLabel ? (
        <Alert
          type="info"
          showIcon
          title="Chờ in và dán tem QR trước khi mở bán"
          description="Mở xem hoặc in tem QR sẽ giữ nguyên trạng thái hiện tại. Chỉ khi bấm 'Xác nhận đã dán tem', máy mới chuyển sang Sẵn sàng bán."
        />
      ) : (
        <Alert
          type="success"
          showIcon
          icon={<CheckCircle2 size={16} />}
          title="Tem QR cố định đang hoạt động công khai"
          description="Khách hàng có thể quét tem QR trên thân máy để xem tình trạng pin, linh kiện đã thay và 25 hạng mục kiểm định mà không lộ thông tin cá nhân."
        />
      )}

      <div className="decision-actions-row">
        <Button
          type={isLockedAwaitingLabel ? 'primary' : 'default'}
          icon={<Printer size={15} />}
          onClick={() => setModalOpen(true)}
          data-testid="open-qr-label-modal-btn"
          className="app-touch-target wrap-text-btn"
          style={{ fontWeight: 600 }}
        >
          {isLockedAwaitingLabel ? 'Xem / In tem QR & Xác nhận dán tem' : 'Xem / In lại tem QR'}
        </Button>

        {qrCode ? (
          <LinkButton
            to={`/trace/${encodeURIComponent(qrCode)}`}
            icon={<ExternalLink size={14} />}
            iconPlacement="end"
            className="app-touch-target wrap-text-btn"
          >
            Trang tra cứu công khai
          </LinkButton>
        ) : null}
      </div>

      <QrLabelModal
        open={modalOpen}
        deviceId={device.device_id}
        fallbackDevice={device}
        devMode={devMode}
        onClose={() => setModalOpen(false)}
        onMarkedReady={async (readyPayload) => {
          if (onMarkedReady) {
            await onMarkedReady(readyPayload);
          }
        }}
      />
    </section>
  );
}
