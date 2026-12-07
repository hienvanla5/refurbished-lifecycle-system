import { Button } from 'antd';
import { Keyboard, ScanBarcode } from 'lucide-react';

export function IntakeScannerFocusBar({
  focusedField,
  lastScanNotice,
  onFocusImei1,
}) {
  const isImei1Focused = focusedField === 'imei_1';

  return (
    <div
      style={{
        display: 'flex',
        flexWrap: 'wrap',
        alignItems: 'center',
        justifyContent: 'space-between',
        gap: 12,
        padding: '12px 14px',
        borderRadius: 10,
        border: isImei1Focused ? '1px solid #7DD3FC' : '1px solid var(--border-hairline)',
        backgroundColor: isImei1Focused ? '#F0F9FF' : 'var(--surface-subtle)',
      }}
    >
      <div style={{ display: 'flex', alignItems: 'flex-start', gap: 10, minWidth: 0, flex: '1 1 260px' }}>
        <div
          style={{
            width: 34,
            height: 34,
            borderRadius: 8,
            backgroundColor: isImei1Focused ? '#0284C7' : '#E2E8F0',
            color: isImei1Focused ? '#FFFFFF' : '#334155',
            display: 'grid',
            placeItems: 'center',
            flexShrink: 0,
          }}
        >
          <ScanBarcode size={18} strokeWidth={1.9} aria-hidden="true" />
        </div>

        <div style={{ minWidth: 0, flex: 1 }}>
          <div
            style={{
              fontSize: 13.5,
              fontWeight: 600,
              color: isImei1Focused ? '#0C4A6E' : 'var(--text-primary)',
            }}
          >
            {isImei1Focused
              ? 'Đang chờ quét mã vạch USB vào ô IMEI 1'
              : 'Nhấn F2 hoặc bấm nút bên cạnh để quét nhanh IMEI 1'}
          </div>
          <div
            style={{
              fontSize: 12.5,
              color: isImei1Focused ? '#0369A1' : 'var(--text-secondary)',
              marginTop: 2,
              lineHeight: 1.45,
              overflowWrap: 'anywhere',
            }}
          >
            {lastScanNotice ||
              'Quét tem IMEI bằng đầu đọc USB, hệ thống tự điền 15 số và chuyển sang ô tiếp theo.'}
          </div>
        </div>
      </div>

      <Button
        type="default"
        size="small"
        icon={<Keyboard size={14} />}
        onClick={onFocusImei1}
        className="app-touch-target"
        style={{
          flexShrink: 0,
          borderColor: isImei1Focused ? '#7DD3FC' : undefined,
          color: isImei1Focused ? '#0369A1' : undefined,
        }}
      >
        Quét IMEI 1 (F2)
      </Button>
    </div>
  );
}
