import { OVERALL_GRADE_META, formatVnd } from '../constants/deviceMeta';

function escapeHtml(raw) {
  return String(raw ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

const BRAND_MARK_MONO_SVG =
  '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" width="14" height="14" aria-hidden="true" style="display:block;flex-shrink:0">' +
  '<path fill="#0F172A" d="M 54 28 H 90 A 14 14 0 0 1 104 42 V 214 A 14 14 0 0 1 90 228 H 54 A 14 14 0 0 1 40 214 V 42 A 14 14 0 0 1 54 28 Z"/>' +
  '<path fill="#0F766E" d="M 132 28 H 170 A 46 46 0 0 1 170 120 H 132 A 12 12 0 0 1 120 108 V 40 A 12 12 0 0 1 132 28 Z"/>' +
  '<path fill="#14B8A6" d="M 120 146 Q 120 136 129.62 136.5 A 92 92 0 0 1 211.5 218.38 Q 212 228 202 228 H 162 Q 154 228 153.26 220.93 A 34 34 0 0 0 127.07 194.74 Q 120 194 120 184 Z"/>' +
  '</svg>';

function buildStickerCardHtml(label) {
  const gradeMeta = OVERALL_GRADE_META[label.overall_grade] || {
    label: label.overall_grade,
  };
  const titleText = `${label.brand} ${label.model_name}`;
  const specLine = [label.storage_capacity, label.color].filter(Boolean).join(' · ');
  const priceText = formatVnd(label.final_retail_price);

  return `
  <div class="sticker">
    <div class="sticker-head">
      <span class="sticker-brand">${BRAND_MARK_MONO_SVG}<span>${escapeHtml(label.receipt_code)}</span></span>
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
        <div class="imei">IMEI: ${escapeHtml(label.masked_imei)}</div>
      </div>
    </div>
    <div class="foot">Quét mã QR để xem hồ sơ kiểm định &amp; bảo hành điện tử</div>
  </div>`;
}

/**
 * Dựng trang in 1 hoặc nhiều tem QR qua hidden iframe (XSS-safe).
 */
export function printBatchQrStickers(labels) {
  const list = Array.isArray(labels) ? labels.filter(Boolean) : [];
  if (list.length === 0) {
    return;
  }

  const pageTitle =
    list.length === 1
      ? `Tem QR ${list[0].receipt_code}`
      : `In hàng loạt ${list.length} tem QR`;

  const html = `<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8" />
  <title>${escapeHtml(pageTitle)}</title>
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
    .stickers-grid {
      display: flex;
      flex-wrap: wrap;
      gap: 12px;
      align-items: flex-start;
    }
    .sticker {
      width: 340px;
      border: 1.5px solid #0F172A;
      border-radius: 10px;
      padding: 12px;
      background: #FFFFFF;
      break-inside: avoid;
      page-break-inside: avoid;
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
    .sticker-brand {
      display: inline-flex;
      align-items: center;
      gap: 6px;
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
    .imei { font-family: ui-monospace, Consolas, monospace; font-size: 10.5px; color: #475569; }
    .foot {
      margin-top: 8px;
      padding-top: 6px;
      border-top: 1px dashed #CBD5E1;
      font-size: 10px;
      color: #475569;
      text-align: center;
    }
  </style>
</head>
<body>
  <div class="stickers-grid">
    ${list.map(buildStickerCardHtml).join('\n')}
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

    const frameWin = iframe.contentWindow;
    const frameDoc = frameWin?.document;
    if (!frameWin || !frameDoc) {
      document.body.removeChild(iframe);
      window.print();
      return;
    }

    let cleanedUp = false;
    let fallbackTimer = null;
    let printMediaQuery = null;

    const handleMediaChange = (event) => {
      if (!event.matches) {
        cleanup();
      }
    };

    const cleanup = () => {
      if (cleanedUp) {
        return;
      }
      cleanedUp = true;
      if (fallbackTimer !== null) {
        window.clearTimeout(fallbackTimer);
        fallbackTimer = null;
      }
      frameWin.removeEventListener('afterprint', cleanup);
      window.removeEventListener('afterprint', cleanup);
      if (printMediaQuery) {
        if (typeof printMediaQuery.removeEventListener === 'function') {
          printMediaQuery.removeEventListener('change', handleMediaChange);
        } else if (typeof printMediaQuery.removeListener === 'function') {
          printMediaQuery.removeListener(handleMediaChange);
        }
      }
      if (iframe.parentNode) {
        iframe.parentNode.removeChild(iframe);
      }
    };

    frameDoc.open();
    frameDoc.write(html);
    frameDoc.close();

    // Đăng ký listener SAU frameDoc.open()/close() để trình duyệt không xóa listener khi nạp lại document
    frameWin.addEventListener('afterprint', cleanup, { once: true });
    window.addEventListener('afterprint', cleanup, { once: true });
    if (typeof frameWin.matchMedia === 'function') {
      printMediaQuery = frameWin.matchMedia('print');
      if (typeof printMediaQuery.addEventListener === 'function') {
        printMediaQuery.addEventListener('change', handleMediaChange);
      } else if (typeof printMediaQuery.addListener === 'function') {
        printMediaQuery.addListener(handleMediaChange);
      }
    }

    const triggerPrint = () => {
      if (cleanedUp) {
        return;
      }
      // Giữ iframe cho đến khi hộp thoại in đóng hẳn (afterprint); chỉ dọn dự phòng sau 60s
      fallbackTimer = window.setTimeout(cleanup, 60000);
      try {
        frameWin.focus();
        frameWin.print();
      } catch {
        cleanup();
        window.print();
      }
    };

    const images = Array.from(frameDoc.images || []);
    const pendingImages = images.filter((img) => !img.complete);
    if (pendingImages.length === 0) {
      window.setTimeout(triggerPrint, 80);
    } else {
      let printTriggered = false;
      let loadedCount = 0;
      const runOnce = () => {
        if (printTriggered) {
          return;
        }
        printTriggered = true;
        window.clearTimeout(imageWaitGuard);
        triggerPrint();
      };
      const imageWaitGuard = window.setTimeout(runOnce, 800);
      const onImageSettled = () => {
        loadedCount += 1;
        if (loadedCount >= pendingImages.length) {
          runOnce();
        }
      };
      pendingImages.forEach((img) => {
        img.addEventListener('load', onImageSettled, { once: true });
        img.addEventListener('error', onImageSettled, { once: true });
      });
    }
  } catch {
    window.print();
  }
}

export function printQrStickerDocument(label) {
  printBatchQrStickers([label]);
}
