import { Button, Typography } from 'antd';
import { ExternalLink, Printer, QrCode } from 'lucide-react';
import { useState } from 'react';

import {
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
          gap: 12,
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
              ? 'In tem QR dán lên thiết bị, sau đó bấm xác nhận dán tem để đưa máy lên kệ bán lẻ.'
              : 'Mở tem QR để in bổ sung hoặc kiểm tra trang tra cứu công khai của thiết bị.'}
          </Typography.Text>
        </div>

        <div
          style={{
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'flex-end',
            gap: 2,
            flexShrink: 0,
          }}
        >
          <span style={{ fontSize: 12, color: 'var(--text-secondary)' }}>Giá bán lẻ niêm yết</span>
          <strong className="tabular-nums" style={{ fontSize: 18, color: '#0F766E', lineHeight: 1.25 }}>
            {formatVnd(retailPrice)}
          </strong>
          {lockedAt ? (
            <span className="tabular-nums" style={{ fontSize: 12, color: 'var(--text-muted)' }}>
              Khóa lúc {formatDateTimeVi(lockedAt)}
            </span>
          ) : null}
        </div>
      </div>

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
