import {
  OVERALL_GRADE_META,
  PAYMENT_METHOD_META,
  formatDateTimeVi,
  formatDateVi,
  formatVnd,
} from '../constants/deviceMeta';

function escapeHtml(raw) {
  return String(raw ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

/**
 * In biên nhận hóa đơn bán lẻ & phiếu bảo hành điện tử qua hidden iframe (XSS-safe).
 */
export function printSalesInvoiceReceipt(invoice) {
  if (!invoice) {
    return;
  }

  const model = invoice.device_model || {};
  const deviceTitle = [model.brand, model.model_name, model.storage_capacity]
    .filter(Boolean)
    .join(' ');
  const gradeLabel = OVERALL_GRADE_META[invoice.overall_grade]?.label || 'Đã kiểm định';
  const paymentLabel = PAYMENT_METHOD_META[invoice.payment_method] || 'Thanh toán tại quầy';

  const html = `<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8" />
  <title>Hóa đơn ${escapeHtml(invoice.invoice_code)}</title>
  <style>
    @page { size: A5 portrait; margin: 12mm; }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      padding: 8px;
      font-family: 'Be Vietnam Pro', system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif;
      color: #0F172A;
      background: #FFFFFF;
      font-size: 13px;
      line-height: 1.5;
    }
    .sheet {
      max-width: 560px;
      margin: 0 auto;
      border: 1.5px solid #CBD5E1;
      border-radius: 10px;
      padding: 20px;
    }
    .head {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 12px;
      border-bottom: 1px solid #E2E8F0;
      padding-bottom: 12px;
      margin-bottom: 14px;
    }
    .title {
      font-size: 18px;
      font-weight: 700;
      margin: 0 0 2px;
    }
    .sub {
      color: #475569;
      font-size: 12px;
      margin: 0;
    }
    .code {
      font-family: 'JetBrains Mono', ui-monospace, Consolas, monospace;
      font-weight: 700;
      font-size: 14px;
      color: #0F766E;
    }
    .section {
      margin-bottom: 14px;
    }
    .section-title {
      font-size: 11.5px;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      color: #64748B;
      font-weight: 700;
      margin: 0 0 6px;
    }
    table {
      width: 100%;
      border-collapse: collapse;
    }
    td {
      padding: 4px 0;
      vertical-align: top;
    }
    td.label {
      color: #475569;
      width: 42%;
    }
    td.val {
      font-weight: 600;
      text-align: right;
    }
    .mono {
      font-family: 'JetBrains Mono', ui-monospace, Consolas, monospace;
    }
    .warranty-box {
      border: 1px solid #99F6E4;
      background: #F0FDFA;
      border-radius: 8px;
      padding: 10px 12px;
      margin-bottom: 14px;
    }
    .total-row {
      display: flex;
      justify-content: space-between;
      align-items: baseline;
      border-top: 1.5px solid #0F172A;
      padding-top: 10px;
      margin-top: 8px;
    }
    .total-amount {
      font-size: 20px;
      font-weight: 700;
      color: #0F766E;
    }
    .foot {
      margin-top: 14px;
      padding-top: 10px;
      border-top: 1px dashed #CBD5E1;
      font-size: 11.5px;
      color: #475569;
      text-align: center;
    }
  </style>
</head>
<body>
  <div class="sheet">
    <div class="head">
      <div>
        <h1 class="title">Hóa đơn bán lẻ &amp; Bảo hành điện tử</h1>
        <p class="sub">Ngày xuất: ${escapeHtml(formatDateTimeVi(invoice.sold_at))}</p>
      </div>
      <div class="code">${escapeHtml(invoice.invoice_code)}</div>
    </div>

    <div class="section">
      <div class="section-title">Thông tin thiết bị</div>
      <table>
        <tr><td class="label">Thiết bị</td><td class="val">${escapeHtml(deviceTitle)}</td></tr>
        ${invoice.color ? `<tr><td class="label">Màu sắc</td><td class="val">${escapeHtml(invoice.color)}</td></tr>` : ''}
        <tr><td class="label">IMEI</td><td class="val mono">${escapeHtml(invoice.imei_1)}</td></tr>
        <tr><td class="label">Mã phiếu thu mua</td><td class="val mono">${escapeHtml(invoice.receipt_code)}</td></tr>
        <tr><td class="label">Chất lượng kiểm định</td><td class="val">${escapeHtml(gradeLabel)}${invoice.overall_score !== null && invoice.overall_score !== undefined ? ` (${escapeHtml(invoice.overall_score)}/100 điểm)` : ''}</td></tr>
      </table>
    </div>

    <div class="section">
      <div class="section-title">Khách hàng &amp; Thanh toán</div>
      <table>
        <tr><td class="label">Người mua</td><td class="val">${escapeHtml(invoice.buyer?.full_name || '—')}</td></tr>
        <tr><td class="label">Số điện thoại</td><td class="val mono">${escapeHtml(invoice.buyer?.masked_phone_number || '—')}</td></tr>
        ${invoice.buyer?.masked_cccd_number ? `<tr><td class="label">CCCD</td><td class="val mono">${escapeHtml(invoice.buyer.masked_cccd_number)}</td></tr>` : ''}
        <tr><td class="label">Phương thức</td><td class="val">${escapeHtml(paymentLabel)}</td></tr>
        <tr><td class="label">Nhân viên bán hàng</td><td class="val">${escapeHtml(invoice.salesperson_name || '—')}</td></tr>
      </table>
    </div>

    <div class="warranty-box">
      <div class="section-title" style="color:#0F766E;margin-bottom:4px;">Bảo hành điện tử đã kích hoạt</div>
      <table>
        <tr><td class="label">Thời hạn áp dụng</td><td class="val">${escapeHtml(invoice.warranty_months)} tháng (${escapeHtml(gradeLabel)})</td></tr>
        <tr><td class="label">Hiệu lực từ – đến</td><td class="val">${escapeHtml(formatDateVi(invoice.warranty_start_date))} – ${escapeHtml(formatDateVi(invoice.warranty_end_date))}</td></tr>
      </table>
    </div>

    <div class="total-row">
      <span style="font-weight:700;">Tổng tiền thanh toán</span>
      <span class="total-amount">${escapeHtml(formatVnd(invoice.sale_price))}</span>
    </div>

    <div class="foot">
      Quét tem QR trên thiết bị hoặc đọc số IMEI tại quầy để tra cứu hạn bảo hành điện tử.
    </div>
  </div>
</body>
</html>`;

  const iframe = document.createElement('iframe');
  iframe.style.position = 'fixed';
  iframe.style.right = '0';
  iframe.style.bottom = '0';
  iframe.style.width = '0';
  iframe.style.height = '0';
  iframe.style.border = '0';
  iframe.setAttribute('aria-hidden', 'true');
  document.body.appendChild(iframe);

  const cleanup = () => {
    window.setTimeout(() => {
      if (iframe.parentNode) {
        iframe.parentNode.removeChild(iframe);
      }
    }, 600);
  };

  const doc = iframe.contentWindow?.document;
  if (!doc || !iframe.contentWindow) {
    cleanup();
    return;
  }

  doc.open();
  doc.write(html);
  doc.close();

  const triggerPrint = () => {
    try {
      iframe.contentWindow.focus();
      iframe.contentWindow.print();
    } finally {
      cleanup();
    }
  };

  window.setTimeout(triggerPrint, 180);
}
