import { Button, Tag } from 'antd';
import { CheckCircle2, Keyboard, ScanBarcode } from 'lucide-react';

export function IntakeScannerFocusBar({
  focusedField,
  imei1DigitsCount,
  isImei1Valid,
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
        border: isImei1Focused ? '1px solid #0F766E' : '1px solid var(--border-hairline)',
        backgroundColor: isImei1Focused ? '#F0FDFA' : 'var(--surface-subtle)',
      }}
    >
      <div style={{ display: 'flex', alignItems: 'flex-start', gap: 10, minWidth: 0, flex: '1 1 260px' }}>
        <div
          style={{
            width: 34,
            height: 34,
            borderRadius: 8,
            backgroundColor: isImei1Focused ? '#0F766E' : '#E2E8F0',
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
              display: 'flex',
              flexWrap: 'wrap',
              alignItems: 'center',
              gap: 8,
              fontSize: 13,
              fontWeight: 600,
              color: 'var(--text-primary)',
            }}
          >
            <span>
              {isImei1Focused
                ? 'Đang chờ quét mã vạch USB vào ô IMEI 1'
                : 'Bấm nút bên cạnh (hoặc phím F2) để quét nhanh IMEI 1'}
            </span>
            {isImei1Valid ? (
              <Tag
                color="success"
                icon={<CheckCircle2 size={12} style={{ marginInlineEnd: 4, verticalAlign: '-2px' }} />}
                style={{ margin: 0, whiteSpace: 'nowrap' }}
              >
                <span className="tabular-nums">15/15 số</span>
              </Tag>
            ) : (
              <Tag style={{ margin: 0, whiteSpace: 'nowrap' }}>
                <span className="tabular-nums">{imei1DigitsCount}/15 số</span>
              </Tag>
            )}
          </div>
          <div
            style={{
              fontSize: 12,
              color: 'var(--text-secondary)',
              marginTop: 3,
              lineHeight: 1.45,
              overflowWrap: 'anywhere',
            }}
          >
            {lastScanNotice ||
              'Bấm cò máy quét trên tem IMEI, hệ thống tự điền số và nhảy sang ô tiếp theo.'}
          </div>
        </div>
      </div>

      <Button
        type={isImei1Focused ? 'default' : 'primary'}
        size="small"
        icon={<Keyboard size={14} />}
        onClick={onFocusImei1}
        className="app-touch-target"
        style={{ flexShrink: 0 }}
      >
        Quét IMEI 1 (F2)
      </Button>
    </div>
  );
}
