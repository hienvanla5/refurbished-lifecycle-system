import {
  Alert,
  App as AntApp,
  Button,
  Input,
  Modal,
  Skeleton,
  Tag,
  Typography,
} from 'antd';
import {
  CheckCircle2,
  Copy,
  Download,
  ExternalLink,
  Printer,
  QrCode,
  RefreshCw,
  ShieldCheck,
} from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';

import { devicesApi } from '../../api/devicesApi';
import {
  DEVICE_STATUS_META,
  OVERALL_GRADE_META,
  formatDateTimeVi,
  formatVnd,
  humanizeApiMessage,
} from '../../constants/deviceMeta';

const DEV_MOCK_QR_SVG =
  'data:image/svg+xml;utf8,' +
  encodeURIComponent(
    '<svg xmlns="http://www.w3.org/2000/svg" width="220" height="220" viewBox="0 0 220 220">' +
      '<rect width="220" height="220" fill="#FFFFFF"/>' +
      '<rect x="16" y="16" width="56" height="56" fill="none" stroke="#0F172A" stroke-width="8"/>' +
      '<rect x="30" y="30" width="28" height="28" fill="#0F172A"/>' +
      '<rect x="148" y="16" width="56" height="56" fill="none" stroke="#0F172A" stroke-width="8"/>' +
      '<rect x="162" y="30" width="28" height="28" fill="#0F172A"/>' +
      '<rect x="16" y="148" width="56" height="56" fill="none" stroke="#0F172A" stroke-width="8"/>' +
      '<rect x="30" y="162" width="28" height="28" fill="#0F172A"/>' +
      '<rect x="88" y="24" width="14" height="14" fill="#0F172A"/>' +
      '<rect x="112" y="24" width="14" height="28" fill="#0F172A"/>' +
      '<rect x="88" y="54" width="28" height="14" fill="#0F172A"/>' +
      '<rect x="24" y="92" width="28" height="14" fill="#0F172A"/>' +
      '<rect x="64" y="92" width="42" height="14" fill="#0F172A"/>' +
      '<rect x="120" y="88" width="20" height="20" fill="#0F766E"/>' +
      '<rect x="156" y="92" width="40" height="14" fill="#0F172A"/>' +
      '<rect x="88" y="120" width="14" height="40" fill="#0F172A"/>' +
      '<rect x="116" y="128" width="28" height="14" fill="#0F172A"/>' +
      '<rect x="156" y="124" width="14" height="36" fill="#0F172A"/>' +
      '<rect x="180" y="148" width="16" height="48" fill="#0F172A"/>' +
      '<rect x="112" y="164" width="44" height="16" fill="#0F172A"/>' +
      '<rect x="104" y="188" width="28" height="16" fill="#0F172A"/>' +
      '</svg>',
  );

function escapeHtml(raw) {
  return String(raw ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function buildDevLabelFromDevice(device) {
  if (!device) {
    return null;
  }
  const grade = device.latest_inspection?.overall_grade || 'A';
  const gradeMeta = OVERALL_GRADE_META[grade] || OVERALL_GRADE_META.A;
  const qrToken =
    device.qr_code ||
    'a1b2c3d4e5f60718293a4b5c6d7e8f90a1b2c3d4e5f60718293a4b5c6d7e8f90';
  const imeiTail = String(device.imei_1 || '0000').slice(-4);
  const currentStatus = device.status || 'LOCKED';
  return {
    device_id: device.device_id,
    receipt_code: device.receipt_code || 'REC-20261207-0001',
    status: currentStatus,
    device_type: device.device_model?.device_type || 'SMARTPHONE',
    brand: device.device_model?.brand || 'Apple',
    model_name: device.device_model?.model_name || 'iPhone 14 Pro',
    storage_capacity: device.device_model?.storage_capacity || '256GB',
    color: device.color || 'Đen không gian',
    masked_imei: `***********${imeiTail}`,
    overall_score: device.latest_inspection?.overall_score ?? 94,
    overall_grade: grade,
    final_retail_price:
      device.latest_inspection?.final_retail_price ??
      device.device_model?.base_market_price ??
      '15990000.00',
    recommended_warranty_months: gradeMeta.warrantyMonths ?? 6,
    locked_at: device.latest_inspection?.locked_at || new Date().toISOString(),
    qr_code: qrToken,
    public_trace_url: `${window.location.origin}/trace/${qrToken}`,
    qr_image_mime_type: 'image/png',
    qr_image_base64: '',
    qr_image_data_url: DEV_MOCK_QR_SVG,
    can_mark_ready: currentStatus === 'LOCKED',
    is_reprint: currentStatus !== 'LOCKED',
  };
}

function printQrStickerDocument(label) {
  const gradeMeta = OVERALL_GRADE_META[label.overall_grade] || {
    label: label.overall_grade,
  };
  const titleText = `${label.brand} ${label.model_name}`;
  const specLine = [label.storage_capacity, label.color].filter(Boolean).join(' · ');
  const priceText = formatVnd(label.final_retail_price);
  const warrantyText = label.recommended_warranty_months
    ? `Bảo hành ${label.recommended_warranty_months} tháng`
    : 'Đã kiểm định chất lượng';

  const html = `<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8" />
  <title>Tem QR ${escapeHtml(label.receipt_code)}</title>
  <style>
    @page { size: auto; margin: 8mm; }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      padding: 12px;
      font-family: 'Be Vietnam Pro', system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif;
      color: #0F172A;
      background: #FFFFFF;
    }
    .sticker {
      width: 340px;
      border: 1.5px solid #0F172A;
      border-radius: 10px;
      padding: 12px;
      background: #FFFFFF;
    }
    .sticker-head {
      display: flex;
      justify-content: space-between;
      align-items: center;
      border-bottom: 1px solid #CBD5E1;
      padding-bottom: 6px;
      margin-bottom: 10px;
      font-size: 11px;
      font-weight: 700;
    }
    .grade-pill {
      padding: 2px 8px;
      border: 1px solid #0F766E;
      border-radius: 999px;
      color: #0F766E;
    }
    .sticker-body {
      display: flex;
      gap: 12px;
      align-items: center;
    }
    .qr-box {
      width: 112px;
      height: 112px;
      flex-shrink: 0;
      border: 1px solid #E2E8F0;
      border-radius: 6px;
      padding: 4px;
      background: #FFFFFF;
    }
    .qr-box img {
      width: 100%;
      height: 100%;
      display: block;
      image-rendering: pixelated;
    }
    .meta { flex: 1; min-width: 0; }
    .model { font-size: 14px; font-weight: 700; line-height: 1.3; margin-bottom: 2px; }
    .spec { font-size: 11px; color: #475569; margin-bottom: 6px; }
    .price { font-size: 16px; font-weight: 800; color: #0F766E; margin-bottom: 4px; font-variant-numeric: tabular-nums; }
    .score { font-size: 11.5px; font-weight: 600; margin-bottom: 3px; font-variant-numeric: tabular-nums; }
    .imei { font-family: ui-monospace, Consolas, monospace; font-size: 10.5px; color: #475569; }
    .foot {
      margin-top: 8px;
      padding-top: 6px;
      border-top: 1px dashed #CBD5E1;
      font-size: 10px;
      color: #475569;
      display: flex;
      justify-content: space-between;
      gap: 8px;
    }
  </style>
</head>
<body>
  <div class="sticker">
    <div class="sticker-head">
      <span>CHỨNG NHẬN KIỂM ĐỊNH · ${escapeHtml(label.receipt_code)}</span>
      <span class="grade-pill">${escapeHtml(gradeMeta.label)} · ${escapeHtml(label.overall_score)}/100</span>
    </div>
    <div class="sticker-body">
      <div class="qr-box">
        <img src="${escapeHtml(label.qr_image_data_url)}" alt="Mã QR tra cứu nguồn gốc" />
      </div>
      <div class="meta">
        <div class="model">${escapeHtml(titleText)}</div>
        <div class="spec">${escapeHtml(specLine)}</div>
        <div class="price">${escapeHtml(priceText)}</div>
        <div class="score">${escapeHtml(warrantyText)}</div>
        <div class="imei">IMEI: ${escapeHtml(label.masked_imei)}</div>
      </div>
    </div>
    <div class="foot">
      <span>Quét mã QR để xem 25 hạng mục kiểm định</span>
      <span>Ẩn thông tin cá nhân</span>
    </div>
  </div>
</body>
</html>`;

  try {
    const iframe = document.createElement('iframe');
    iframe.style.position = 'fixed';
    iframe.style.right = '0';
    iframe.style.bottom = '0';
    iframe.style.width = '0';
    iframe.style.height = '0';
    iframe.style.border = '0';
    iframe.setAttribute('aria-hidden', 'true');
    document.body.appendChild(iframe);

    const frameDoc = iframe.contentWindow?.document;
    if (!frameDoc) {
      document.body.removeChild(iframe);
      window.print();
      return;
    }

    frameDoc.open();
    frameDoc.write(html);
    frameDoc.close();

    window.setTimeout(() => {
      try {
        iframe.contentWindow?.focus();
        iframe.contentWindow?.print();
      } finally {
        window.setTimeout(() => {
          if (iframe.parentNode) {
            iframe.parentNode.removeChild(iframe);
          }
        }, 1200);
      }
    }, 180);
  } catch {
    window.print();
  }
}

export function QrLabelModal({
  open,
  deviceId,
  fallbackDevice = null,
  devMode = 'live',
  onClose,
  onMarkedReady,
}) {
  const { message } = AntApp.useApp();

  const [labelState, setLabelState] = useState({
    loading: false,
    data: null,
    error: null,
  });
  const [confirmReadyOpen, setConfirmReadyOpen] = useState(false);
  const [markNote, setMarkNote] = useState('');
  const [markingReady, setMarkingReady] = useState(false);
  const [markError, setMarkError] = useState(null);

  const loadQrLabel = useCallback(async () => {
    if (!open || !deviceId) {
      return;
    }
    if (devMode !== 'live') {
      const mockLabel = buildDevLabelFromDevice(fallbackDevice);
      setLabelState({
        loading: false,
        data: mockLabel,
        error: mockLabel ? null : 'Không tìm thấy dữ liệu tem QR mô phỏng.',
      });
      return;
    }

    setLabelState((prev) => ({
      loading: true,
      data: prev.data?.device_id === deviceId ? prev.data : null,
      error: null,
    }));
    try {
      const res = await devicesApi.getQrLabel(deviceId);
      setLabelState({
        loading: false,
        data: res.data || null,
        error: null,
      });
    } catch (err) {
      setLabelState({
        loading: false,
        data: null,
        error:
          humanizeApiMessage(err.message) ||
          'Chưa thể tải tem QR cho thiết bị này. Vui lòng kiểm tra trạng thái khóa hồ sơ.',
      });
    }
  }, [devMode, deviceId, fallbackDevice, open]);

  useEffect(() => {
    if (!open) {
      return undefined;
    }
    const timer = window.setTimeout(() => {
      setConfirmReadyOpen(false);
      setMarkNote('');
      setMarkError(null);
      loadQrLabel();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [loadQrLabel, open]);

  const label = labelState.data;
  const gradeMeta = label?.overall_grade
    ? OVERALL_GRADE_META[label.overall_grade] || {
        label: label.overall_grade,
        tagColor: 'default',
      }
    : null;
  const statusMeta = label?.status
    ? DEVICE_STATUS_META[label.status] || {
        label: label.status,
        tagColor: 'default',
      }
    : null;

  const localTracePath = label?.qr_code ? `/trace/${encodeURIComponent(label.qr_code)}` : '';
  const shareableTraceUrl =
    localTracePath && typeof window !== 'undefined'
      ? `${window.location.origin}${localTracePath}`
      : label?.public_trace_url || '';

  const handleCopyTraceUrl = async () => {
    if (!shareableTraceUrl) {
      return;
    }
    try {
      if (navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
        await navigator.clipboard.writeText(shareableTraceUrl);
        message.success('Đã sao chép đường dẫn trang tra cứu QR.');
        return;
      }
      message.info('Trình duyệt không hỗ trợ sao chép tự động.');
    } catch {
      message.info('Chưa thể sao chép vào khay nhớ tạm.');
    }
  };

  const handleDownloadQrPng = () => {
    if (!label?.qr_image_data_url) {
      return;
    }
    const anchor = document.createElement('a');
    anchor.href = label.qr_image_data_url;
    anchor.download = `tem-qr-${label.receipt_code || label.device_id}.png`;
    document.body.appendChild(anchor);
    anchor.click();
    document.body.removeChild(anchor);
  };

  const handleConfirmMarkReady = async () => {
    if (!label || markingReady) {
      return;
    }
    setMarkingReady(true);
    setMarkError(null);

    if (devMode !== 'live') {
      const simulated = {
        device_id: label.device_id,
        receipt_code: label.receipt_code,
        previous_status: 'LOCKED',
        status: 'READY_FOR_SALE',
        qr_code: label.qr_code,
        public_trace_url: label.public_trace_url,
        marked_by: 'usr-sales-dev',
        marked_by_name: 'Nhân viên kinh doanh',
        marked_at: new Date().toISOString(),
        note: markNote.trim() || null,
      };
      setLabelState((prev) => ({
        ...prev,
        data: prev.data
          ? {
              ...prev.data,
              status: 'READY_FOR_SALE',
              can_mark_ready: false,
              is_reprint: true,
            }
          : prev.data,
      }));
      setConfirmReadyOpen(false);
      setMarkingReady(false);
      message.success('Đã xác nhận dán tem QR và chuyển thiết bị sang Sẵn sàng bán.');
      if (onMarkedReady) {
        await onMarkedReady(simulated);
      }
      return;
    }

    try {
      const res = await devicesApi.markDeviceReady(label.device_id, { note: markNote });
      const readyPayload = res.data;
      setLabelState((prev) => ({
        ...prev,
        data: prev.data
          ? {
              ...prev.data,
              status: readyPayload?.status || 'READY_FOR_SALE',
              can_mark_ready: false,
              is_reprint: true,
            }
          : prev.data,
      }));
      setConfirmReadyOpen(false);
      message.success(
        humanizeApiMessage(res.message) ||
          'Đã xác nhận dán tem QR và chuyển thiết bị sang Sẵn sàng bán.',
      );
      if (onMarkedReady) {
        await onMarkedReady(readyPayload);
      }
    } catch (err) {
      setMarkError(
        humanizeApiMessage(err.message) ||
          'Chưa thể xác nhận dán tem cho thiết bị này. Vui lòng tải lại và thử lại.',
      );
    } finally {
      setMarkingReady(false);
    }
  };

  return (
    <Modal
      open={open}
      onCancel={markingReady ? undefined : onClose}
      footer={null}
      width={720}
      destroyOnHidden={false}
      title={
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <QrCode size={18} color="#0F766E" aria-hidden="true" />
          <span>{label?.is_reprint ? 'Xem & In lại tem QR thiết bị' : 'Xem & In tem QR thiết bị'}</span>
        </div>
      }
    >
      <div
        data-testid="qr-label-modal-body"
        style={{ display: 'flex', flexDirection: 'column', gap: 14, paddingTop: 6 }}
      >
        {labelState.loading && !label ? (
          <Skeleton active paragraph={{ rows: 6 }} />
        ) : labelState.error ? (
          <Alert
            type="error"
            showIcon
            data-testid="qr-label-error-alert"
            title="Chưa thể hiển thị tem QR"
            description={
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8, alignItems: 'flex-start' }}>
                <span>{labelState.error}</span>
                <Button size="small" icon={<RefreshCw size={13} />} onClick={loadQrLabel}>
                  Thử tải lại
                </Button>
              </div>
            }
          />
        ) : label ? (
          <>
            <div
              style={{
                display: 'flex',
                flexWrap: 'wrap',
                alignItems: 'center',
                justifyContent: 'space-between',
                gap: 8,
              }}
            >
              <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 8 }}>
                <span className="mono-nowrap" style={{ fontWeight: 700, color: '#0F766E' }}>
                  {label.receipt_code}
                </span>
                {statusMeta ? (
                  <Tag
                    color={statusMeta.tagColor}
                    data-testid="qr-modal-device-status"
                    style={{ margin: 0, fontWeight: 600 }}
                  >
                    {statusMeta.label}
                  </Tag>
                ) : null}
              </div>

              <span className="tabular-nums" style={{ fontSize: 12.5, color: 'var(--text-secondary)' }}>
                Khóa hồ sơ: {formatDateTimeVi(label.locked_at)}
              </span>
            </div>

            <div
              data-testid="qr-label-sticker-preview"
              style={{
                border: '1.5px solid #0F172A',
                borderRadius: 12,
                backgroundColor: '#FFFFFF',
                padding: 16,
                display: 'flex',
                flexDirection: 'column',
                gap: 12,
              }}
            >
              <div
                style={{
                  display: 'flex',
                  flexWrap: 'wrap',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  gap: 8,
                  paddingBottom: 10,
                  borderBottom: '1px solid var(--border-hairline)',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                  <ShieldCheck size={16} color="#0F766E" aria-hidden="true" />
                  <span style={{ fontSize: 13, fontWeight: 700, color: 'var(--text-primary)' }}>
                    Chứng nhận kiểm định thiết bị
                  </span>
                </div>
                {gradeMeta ? (
                  <Tag
                    style={{
                      margin: 0,
                      fontWeight: 700,
                      color: gradeMeta.text || '#134E4A',
                      backgroundColor: gradeMeta.bg || '#CCFBF1',
                      borderColor: '#99F6E4',
                    }}
                  >
                    <span className="tabular-nums">
                      {gradeMeta.label} · {label.overall_score}/100 điểm
                    </span>
                  </Tag>
                ) : null}
              </div>

              <div className="qr-label-preview-grid">
                <div
                  style={{
                    width: 164,
                    height: 164,
                    padding: 8,
                    borderRadius: 10,
                    border: '1px solid var(--border-hairline)',
                    backgroundColor: '#FFFFFF',
                    display: 'grid',
                    placeItems: 'center',
                    flexShrink: 0,
                    marginInline: 'auto',
                  }}
                >
                  <img
                    src={label.qr_image_data_url}
                    alt={`Mã QR tra cứu công khai cho ${label.brand} ${label.model_name}`}
                    data-testid="qr-label-image"
                    width={148}
                    height={148}
                    style={{
                      width: 148,
                      height: 148,
                      display: 'block',
                      imageRendering: 'pixelated',
                    }}
                  />
                </div>

                <div
                  style={{
                    display: 'flex',
                    flexDirection: 'column',
                    gap: 6,
                    minWidth: 0,
                    justifyContent: 'center',
                  }}
                >
                  <Typography.Title
                    level={4}
                    style={{ margin: 0, fontSize: 18, lineHeight: 1.3, overflowWrap: 'anywhere' }}
                  >
                    {label.brand} {label.model_name}
                  </Typography.Title>
                  <div style={{ fontSize: 13.5, color: 'var(--text-secondary)', overflowWrap: 'anywhere' }}>
                    {label.storage_capacity}
                    {label.color ? ` · ${label.color}` : ''}
                  </div>
                  <div
                    className="tabular-nums"
                    style={{ fontSize: 22, fontWeight: 700, color: '#0F766E', lineHeight: 1.25 }}
                  >
                    {formatVnd(label.final_retail_price)}
                  </div>
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginTop: 2 }}>
                    {label.recommended_warranty_months ? (
                      <Tag
                        style={{
                          margin: 0,
                          fontWeight: 600,
                          color: '#134E4A',
                          backgroundColor: '#CCFBF1',
                          borderColor: '#5EEAD4',
                        }}
                      >
                        <span className="tabular-nums">
                          Bảo hành điện tử {label.recommended_warranty_months} tháng
                        </span>
                      </Tag>
                    ) : null}
                    <Tag color="default" style={{ margin: 0 }}>
                      <span className="mono-nowrap">IMEI: {label.masked_imei}</span>
                    </Tag>
                  </div>
                  <div style={{ fontSize: 12.5, color: 'var(--text-secondary)', marginTop: 2 }}>
                    Quét mã QR bằng camera điện thoại để xem chi tiết 25 hạng mục kiểm tra và lịch sử linh kiện.
                  </div>
                </div>
              </div>

              <div
                style={{
                  borderTop: '1px dashed var(--border-strong)',
                  paddingTop: 10,
                  display: 'flex',
                  flexWrap: 'wrap',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  gap: 8,
                  fontSize: 12,
                  color: 'var(--text-secondary)',
                }}
              >
                <span className="mono-code" style={{ fontSize: 11.5 }}>
                  Mã tra cứu: {label.qr_code.slice(0, 14)}...{label.qr_code.slice(-10)}
                </span>
                <span>Giữ nguyên mã QR cố định khi in lại tem</span>
              </div>
            </div>

            <div className="decision-actions-row">
              <Button
                type="default"
                icon={<Printer size={15} />}
                onClick={() => printQrStickerDocument(label)}
                data-testid="print-qr-label-btn"
                className="app-touch-target wrap-text-btn"
                style={{ fontWeight: 600 }}
              >
                {label.is_reprint ? 'In lại tem QR' : 'In tem QR'}
              </Button>
              <Button
                icon={<Download size={15} />}
                onClick={handleDownloadQrPng}
                className="app-touch-target wrap-text-btn"
              >
                Tải ảnh QR
              </Button>
              <Button
                icon={<Copy size={14} />}
                onClick={handleCopyTraceUrl}
                className="app-touch-target wrap-text-btn"
              >
                Sao chép liên kết
              </Button>
              <Button
                icon={<ExternalLink size={14} />}
                iconPlacement="end"
                href={localTracePath}
                target="_blank"
                rel="noopener noreferrer"
                data-testid="open-public-trace-btn"
                className="app-touch-target wrap-text-btn"
              >
                Mở trang công khai
              </Button>
            </div>

            {markError ? (
              <Alert
                type="error"
                showIcon
                data-testid="mark-ready-error-alert"
                title="Chưa thể chuyển trạng thái Sẵn sàng bán"
                description={markError}
              />
            ) : null}

            {label.can_mark_ready ? (
              <div
                data-testid="mark-ready-section"
                style={{
                  border: '1px solid #99F6E4',
                  backgroundColor: '#F0FDFA',
                  borderRadius: 10,
                  padding: 14,
                  display: 'flex',
                  flexDirection: 'column',
                  gap: 10,
                }}
              >
                <div>
                  <div style={{ fontWeight: 700, fontSize: 14, color: '#115E59' }}>
                    Bước tiếp theo: Xác nhận đã dán tem QR lên máy
                  </div>
                  <div style={{ fontSize: 13, color: '#134E4A', marginTop: 2 }}>
                    Việc xem hoặc in tem không tự đổi trạng thái máy. Sau khi dán tem xong, hãy bấm xác nhận để đưa thiết bị sang mục Sẵn sàng bán.
                  </div>
                </div>

                {confirmReadyOpen ? (
                  <div
                    data-testid="mark-ready-confirm-box"
                    style={{ display: 'flex', flexDirection: 'column', gap: 10 }}
                  >
                    <div style={{ marginBottom: 20 }}>
                      <label
                        htmlFor="mark-ready-note-input"
                        style={{
                          display: 'block',
                          fontSize: 12.5,
                          fontWeight: 600,
                          color: '#115E59',
                          marginBottom: 4,
                        }}
                      >
                        Ghi chú dán tem (không bắt buộc)
                      </label>
                      <Input.TextArea
                        id="mark-ready-note-input"
                        rows={2}
                        maxLength={500}
                        showCount
                        value={markNote}
                        onChange={(e) => setMarkNote(e.target.value)}
                        disabled={markingReady}
                        placeholder="Ví dụ: Đã dán tem QR mặt lưng, kiểm tra quét thử tốt và đặt lên kệ bán lẻ."
                      />
                    </div>
                    <div className="decision-actions-row">
                      <Button
                        type="primary"
                        icon={<CheckCircle2 size={15} />}
                        loading={markingReady}
                        onClick={handleConfirmMarkReady}
                        data-testid="confirm-mark-ready-btn"
                        className="app-touch-target wrap-text-btn"
                        style={{ fontWeight: 600 }}
                      >
                        Hoàn tất — Chuyển Sẵn sàng bán
                      </Button>
                      <Button
                        disabled={markingReady}
                        onClick={() => setConfirmReadyOpen(false)}
                        className="app-touch-target"
                      >
                        Quay lại
                      </Button>
                    </div>
                  </div>
                ) : (
                  <div className="decision-actions-row">
                    <Button
                      type="primary"
                      icon={<CheckCircle2 size={15} />}
                      onClick={() => {
                        setMarkError(null);
                        setConfirmReadyOpen(true);
                      }}
                      data-testid="open-mark-ready-confirm-btn"
                      className="app-touch-target wrap-text-btn"
                      style={{ fontWeight: 600 }}
                    >
                      Xác nhận đã dán tem
                    </Button>
                  </div>
                )}
              </div>
            ) : (
              <Alert
                type="success"
                showIcon
                icon={<CheckCircle2 size={16} />}
                data-testid="qr-already-marked-ready-banner"
                title={`Thiết bị đã qua bước dán tem (${statusMeta?.label || 'Sẵn sàng bán'})`}
                description="Nếu tem giấy bị mờ hoặc bong tróc, bạn có thể bấm 'In lại tem QR' bên trên — hệ thống luôn giữ đúng một mã QR cố định duy nhất."
              />
            )}
          </>
        ) : null}
      </div>
    </Modal>
  );
}
