import {
  Alert,
  App as AntApp,
  Button,
  Image,
  Input,
  InputNumber,
  Select,
  Skeleton,
  Tag,
  Typography,
} from 'antd';
import {
  AlertTriangle,
  ArrowRight,
  Camera,
  CheckCircle2,
  Copy,
  ExternalLink,
  Lock,
  PackageCheck,
  Printer,
  QrCode,
  RefreshCw,
  ShieldCheck,
  Wrench,
} from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';

import { resolveMediaUrl } from '../../api/client';
import { inspectionsApi } from '../../api/inspectionsApi';
import { partsApi } from '../../api/partsApi';
import { LinkButton } from '../common/LinkButton';
import {
  OVERALL_GRADE_META,
  formatDateTimeVi,
  formatVnd,
  getPartCategoryMeta,
  humanizeApiMessage,
} from '../../constants/deviceMeta';
import { QrLabelModal } from '../devices/QrLabelModal';
import { LockInspectionModal } from './LockInspectionModal';

function DefectInlineThumb({ url, criteriaName }) {
  const [broken, setBroken] = useState(false);
  const src = resolveMediaUrl(url);
  if (!src) {
    return null;
  }
  if (broken) {
    return (
      <span
        style={{
          display: 'inline-flex',
          alignItems: 'center',
          gap: 4,
          fontSize: 12,
          color: '#B45309',
          backgroundColor: '#FFFBEB',
          border: '1px solid #FDE68A',
          borderRadius: 6,
          padding: '4px 8px',
        }}
      >
        <Camera size={13} aria-hidden="true" />
        Không tải được ảnh lỗi
      </span>
    );
  }
  return (
    <div
      style={{
        width: 56,
        height: 56,
        borderRadius: 8,
        overflow: 'hidden',
        border: '1px solid var(--border-hairline)',
        backgroundColor: '#0F172A',
        flexShrink: 0,
      }}
    >
      <Image
        src={src}
        alt={`Ảnh minh chứng lỗi: ${criteriaName}`}
        width={56}
        height={56}
        style={{ width: 56, height: 56, objectFit: 'cover', display: 'block' }}
        preview={{ cover: 'Xem' }}
        onError={() => setBroken(true)}
      />
    </div>
  );
}

function RefurbishingIssuedList({
  items = [],
  completedCount = 0,
  totalCount = 0,
  isRefurbishCompleted = false,
  overallScore = null,
  overallGrade = null,
  warrantyMonths = null,
}) {
  const gradeMeta = overallGrade ? OVERALL_GRADE_META[overallGrade] : null;
  const readyLabel = isRefurbishCompleted
    ? 'Đã hoàn tất thay linh kiện — Sẵn sàng chốt giá & khóa hồ sơ'
    : 'Đang chờ kỹ thuật viên hoàn tất lắp đặt linh kiện';

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
      <Alert
        type={isRefurbishCompleted ? 'success' : 'info'}
        showIcon
        icon={isRefurbishCompleted ? <CheckCircle2 size={17} /> : <Wrench size={17} />}
        title={readyLabel}
        description={
          <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
            <span>
              {isRefurbishCompleted
                ? 'Kỹ thuật viên đã xác nhận hoàn tất thay thế và hệ thống đã tính lại điểm chất lượng. Bạn có thể chốt giá bán lẻ và khóa cố định hồ sơ ngay.'
                : 'Kho đã trừ tồn linh kiện cho thiết bị này. Cần đợi kỹ thuật viên xác nhận đã thay xong trên ứng dụng kỹ thuật trước khi khóa hồ sơ.'}
            </span>
            {totalCount > 0 ? (
              <span className="tabular-nums" style={{ fontWeight: 600, color: '#0F172A' }}>
                Tiến độ thay thế: {completedCount}/{totalCount} hạng mục đã hoàn tất
                {isRefurbishCompleted && gradeMeta && overallScore !== null
                  ? ` · Điểm cập nhật: ${overallScore}/100 (${gradeMeta.label}${warrantyMonths ? `, BH ${warrantyMonths} tháng` : ''})`
                  : ''}
              </span>
            ) : null}
          </div>
        }
      />

      {items.length > 0 ? (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
          {items.map((rep) => {
            const isDone = Boolean(rep.replaced_by || rep.is_completed);
            const remaining =
              rep.remaining_stock !== undefined && rep.remaining_stock !== null
                ? Number(rep.remaining_stock)
                : null;
            return (
              <div
                key={rep.replacement_id || `${rep.criteria_id}-${rep.part_id}`}
                style={{
                  border: isDone ? '1px solid #BBF7D0' : '1px solid var(--border-hairline)',
                  borderRadius: 10,
                  padding: '10px 12px',
                  backgroundColor: isDone ? '#F0FDF4' : '#F8FAFC',
                  display: 'flex',
                  flexWrap: 'wrap',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  gap: 8,
                }}
              >
                <div style={{ minWidth: 0, flex: '1 1 220px' }}>
                  <div style={{ fontSize: 13.5, fontWeight: 600, overflowWrap: 'anywhere' }}>
                    {rep.part_name}{' '}
                    <span className="mono-code" style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
                      ({rep.part_code})
                    </span>
                  </div>
                  <div className="tabular-nums" style={{ fontSize: 12.5, color: 'var(--text-secondary)' }}>
                    Số lượng xuất: <strong>{rep.quantity}</strong> · Đơn giá:{' '}
                    <strong>{formatVnd(rep.unit_cost_snapshot)}</strong>
                    {remaining !== null ? ` · Kho còn ${remaining.toLocaleString('vi-VN')}` : ''}
                    {rep.replaced_at ? ` · Cập nhật lúc ${formatDateTimeVi(rep.replaced_at)}` : ''}
                  </div>
                </div>

                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, flexShrink: 0 }}>
                  {rep.is_low_stock ? (
                    <Tag color={rep.is_out_of_stock ? 'red' : 'orange'} style={{ margin: 0 }}>
                      {rep.is_out_of_stock ? 'Kho vừa hết hàng' : 'Cảnh báo tồn thấp'}
                    </Tag>
                  ) : null}
                  <Tag color={isDone ? 'success' : 'gold'} style={{ margin: 0, whiteSpace: 'nowrap' }}>
                    {isDone
                      ? `Đã thay (${rep.replaced_by_name || 'Kỹ thuật viên'})`
                      : 'Chờ kỹ thuật viên lắp đặt'}
                  </Tag>
                </div>
              </div>
            );
          })}
        </div>
      ) : null}
    </div>
  );
}

function LockedDossierSummary({
  inspection,
  deviceStatus,
  qrCode,
  finalRetailPrice,
  lockedAt,
  approvedByName,
  replacements = [],
  onCopyQr,
  onOpenQrLabel,
}) {
  const gradeMeta = OVERALL_GRADE_META[inspection.overall_grade] || {
    label: inspection.overall_grade,
    tagColor: 'default',
    warrantyMonths: null,
  };
  const warrantyMonths =
    inspection.recommended_warranty_months ?? gradeMeta.warrantyMonths ?? null;
  const maskedQrPreview =
    qrCode && qrCode.length > 20
      ? `${qrCode.slice(0, 12)}...${qrCode.slice(-8)}`
      : qrCode || '';

  return (
    <div data-testid="locked-dossier-summary" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      <Alert
        type="success"
        showIcon
        icon={<ShieldCheck size={17} />}
        title="Hồ sơ kiểm định đã được khóa cố định"
        description={
          <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
            <span>
              Mọi điểm chất lượng, hạng mục kiểm tra, linh kiện đã thay và giá bán lẻ đã được niêm phong an toàn, không thể sửa hoặc xóa.
            </span>
            <span className="tabular-nums" style={{ fontSize: 12.5, color: 'var(--text-secondary)' }}>
              Người duyệt: <strong>{approvedByName || 'Quản trị viên'}</strong> · Thời điểm khóa:{' '}
              <strong>{formatDateTimeVi(lockedAt)}</strong>
            </span>
          </div>
        }
      />

      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(195px, 1fr))',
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
            Giá bán lẻ niêm yết đã chốt
          </div>
          <div className="tabular-nums" style={{ fontSize: 17, fontWeight: 700, color: '#0F766E' }}>
            {formatVnd(finalRetailPrice)}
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
            Điểm chất lượng &amp; Bảo hành
          </div>
          <div className="tabular-nums" style={{ fontSize: 15.5, fontWeight: 700, color: 'var(--text-primary)' }}>
            {inspection.overall_score}/100 · {gradeMeta.label}
            {warrantyMonths ? ` · ${warrantyMonths} tháng` : ''}
          </div>
        </div>
      </div>

      {qrCode ? (
        <div
          style={{
            border: '1px solid var(--border-hairline)',
            backgroundColor: '#F8FAFC',
            borderRadius: 10,
            padding: '12px 14px',
            display: 'flex',
            flexWrap: 'wrap',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: 10,
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, minWidth: 0 }}>
            <div
              style={{
                width: 34,
                height: 34,
                borderRadius: 8,
                backgroundColor: '#CCFBF1',
                display: 'grid',
                placeItems: 'center',
                flexShrink: 0,
              }}
            >
              <QrCode size={18} color="#0F766E" aria-hidden="true" />
            </div>
            <div style={{ minWidth: 0 }}>
              <div style={{ fontSize: 13, fontWeight: 600, color: 'var(--text-primary)' }}>
                Mã truy xuất nguồn gốc QR đã cấp
              </div>
              <div className="mono-code" style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
                {maskedQrPreview}
              </div>
            </div>
          </div>

          <div
            style={{
              display: 'flex',
              flexWrap: 'wrap',
              gap: 8,
              minWidth: 0,
              maxWidth: '100%',
            }}
          >
            <Button
              size="small"
              type="primary"
              icon={<Printer size={13} />}
              onClick={onOpenQrLabel}
              data-testid="locked-summary-open-qr-btn"
              className="app-touch-target wrap-text-btn"
            >
              {deviceStatus === 'LOCKED' ? 'Xem / In tem QR' : 'In lại tem QR'}
            </Button>
            <Button
              size="small"
              icon={<Copy size={13} />}
              onClick={() => onCopyQr(qrCode)}
              className="app-touch-target wrap-text-btn"
            >
              Sao chép mã
            </Button>
            <LinkButton
              to={`/trace/${encodeURIComponent(qrCode)}`}
              size="small"
              icon={<ExternalLink size={13} />}
              iconPlacement="end"
              className="app-touch-target wrap-text-btn"
            >
              Trang tra cứu công khai
            </LinkButton>
          </div>
        </div>
      ) : null}

      {replacements.length > 0 ? (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
          <div style={{ fontSize: 13, fontWeight: 600, color: 'var(--text-primary)' }}>
            Linh kiện đã hoàn tất thay thế trước khi khóa
          </div>
          {replacements.map((rep) => (
            <div
              key={rep.replacement_id || `${rep.criteria_id}-${rep.part_id}`}
              style={{
                border: '1px solid var(--border-hairline)',
                borderRadius: 8,
                padding: '8px 12px',
                backgroundColor: '#FFFFFF',
                display: 'flex',
                flexWrap: 'wrap',
                alignItems: 'center',
                justifyContent: 'space-between',
                gap: 8,
              }}
            >
              <span style={{ fontSize: 13, fontWeight: 600, overflowWrap: 'anywhere' }}>
                {rep.part_name}{' '}
                <span className="mono-code" style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
                  ({rep.part_code})
                </span>
              </span>
              <span className="tabular-nums" style={{ fontSize: 12.5, color: '#0F766E', fontWeight: 600 }}>
                SL {rep.quantity} · {formatVnd(rep.unit_cost_snapshot)}
              </span>
            </div>
          ))}
        </div>
      ) : null}
    </div>
  );
}

export function Gate3ApprovePartsPanel({
  device,
  inspection,
  userRole = '',
  devMode = 'live',
  mockCompatibleParts = [],
  detailLink = null,
  onApproveSuccess,
  onLockSuccess,
  onReloadRequest,
}) {
  const { message } = AntApp.useApp();

  const isAdmin = userRole === 'ADMIN';
  const recordId = inspection?.record_id || device?.latest_inspection?.record_id || '';
  const deviceStatus = inspection?.device_status || device?.status || '';
  const modelId = inspection?.device_model?.model_id || device?.device_model?.model_id || '';

  const details = useMemo(
    () => (Array.isArray(inspection?.details) ? inspection.details : []),
    [inspection?.details],
  );
  const failReplaceDetails = useMemo(
    () => details.filter((det) => det.result_status === 'FAIL_REPLACE'),
    [details],
  );

  const [compatibleFetch, setCompatibleFetch] = useState({
    modelId: null,
    loading: false,
    items: [],
    error: null,
  });
  const [draftAdjustments, setDraftAdjustments] = useState({});
  const [noteByRecord, setNoteByRecord] = useState({});
  const [confirmRecordId, setConfirmRecordId] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [errorState, setErrorState] = useState(null);
  const [approvedByRecord, setApprovedByRecord] = useState({});
  const [lockedByRecord, setLockedByRecord] = useState({});
  const [lockModalRecordId, setLockModalRecordId] = useState(null);
  const [qrModalDeviceId, setQrModalDeviceId] = useState(null);

  const loadCompatibleParts = useCallback(async () => {
    if (!isAdmin || devMode !== 'live' || !modelId || deviceStatus !== 'WAITING_APPROVAL') {
      return;
    }
    if (failReplaceDetails.length === 0) {
      return;
    }
    setCompatibleFetch((prev) => ({
      modelId,
      loading: true,
      items: prev.modelId === modelId ? prev.items : [],
      error: null,
    }));
    try {
      const res = await partsApi.listParts(
        { modelId, page: 1, pageSize: 100 },
        { skipGlobalErrorHandler: true },
      );
      setCompatibleFetch({
        modelId,
        loading: false,
        items: Array.isArray(res.data?.items) ? res.data.items : [],
        error: null,
      });
    } catch (err) {
      setCompatibleFetch((prev) => ({
        modelId,
        loading: false,
        items: prev.modelId === modelId ? prev.items : [],
        error:
          humanizeApiMessage(err.message) ||
          'Chưa tải được danh sách linh kiện tương thích trong kho.',
      }));
    }
  }, [deviceStatus, devMode, failReplaceDetails.length, isAdmin, modelId]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      loadCompatibleParts();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [loadCompatibleParts]);

  // Kết hợp kho linh kiện tương thích với suggested_part trên từng hạng mục để không bị khuyết mã gốc.
  const partsCatalog = useMemo(() => {
    const source = devMode !== 'live' ? mockCompatibleParts : compatibleFetch.items;
    const byId = new Map();

    for (const part of source || []) {
      if (part?.part_id) {
        byId.set(part.part_id, part);
      }
    }
    for (const det of failReplaceDetails) {
      const sp = det.suggested_part;
      if (sp?.part_id && !byId.has(sp.part_id)) {
        byId.set(sp.part_id, {
          ...sp,
          min_stock_threshold: sp.min_stock_threshold ?? 0,
          is_low_stock: Number(sp.stock_quantity ?? 0) <= (sp.min_stock_threshold ?? 0),
        });
      }
    }

    return Array.from(byId.values()).sort((a, b) => {
      const stockA = Number(a.stock_quantity ?? 0) > 0 ? 0 : 1;
      const stockB = Number(b.stock_quantity ?? 0) > 0 ? 0 : 1;
      if (stockA !== stockB) {
        return stockA - stockB;
      }
      return String(a.part_name || '').localeCompare(String(b.part_name || ''), 'vi');
    });
  }, [compatibleFetch.items, devMode, failReplaceDetails, mockCompatibleParts]);

  const partsById = useMemo(() => {
    const map = new Map();
    for (const p of partsCatalog) {
      map.set(p.part_id, p);
    }
    return map;
  }, [partsCatalog]);

  const partSelectOptions = useMemo(
    () =>
      partsCatalog.map((part) => {
        const stock = Number(part.stock_quantity ?? 0);
        const catMeta = getPartCategoryMeta(part.category);
        const stockText = stock > 0 ? `Còn ${stock.toLocaleString('vi-VN')}` : 'Hết hàng';
        return {
          value: part.part_id,
          label: `${part.part_name} (${part.part_code}) · ${formatVnd(part.unit_price)} · ${stockText}`,
          searchText: `${part.part_name} ${part.part_code} ${catMeta.label}`.toLowerCase(),
          part,
        };
      }),
    [partsCatalog],
  );

  const recordDrafts = useMemo(
    () => (recordId && draftAdjustments[recordId]) || {},
    [draftAdjustments, recordId],
  );
  const noteText = (recordId && noteByRecord[recordId]) || '';
  const justApprovedResult = recordId ? approvedByRecord[recordId] || null : null;
  const justLockedResult = recordId ? lockedByRecord[recordId] || null : null;
  const confirmOpen = Boolean(recordId && confirmRecordId === recordId);
  const submitError =
    recordId && errorState?.recordId === recordId ? errorState.message : null;

  const issuePlanRows = useMemo(
    () =>
      failReplaceDetails.map((det) => {
        const draft = recordDrafts[det.criteria_id];
        const selectedPartId = draft?.partId !== undefined ? draft.partId : det.suggested_part_id || '';
        const selectedQty = Number(draft?.quantity ?? 1) || 1;
        const selectedPart =
          (selectedPartId ? partsById.get(selectedPartId) : null) ||
          (selectedPartId && selectedPartId === det.suggested_part?.part_id
            ? det.suggested_part
            : null);
        const isOverridden = Boolean(selectedPartId && selectedPartId !== det.suggested_part_id);
        return {
          detail: det,
          selectedPartId,
          selectedQty,
          selectedPart,
          isOverridden,
        };
      }),
    [failReplaceDetails, partsById, recordDrafts],
  );

  const demandAnalysis = useMemo(() => {
    const demandByPartId = new Map();
    const missingCriteriaNames = [];
    let totalUnits = 0;
    let totalEstimatedCost = 0;
    let hasChangesFromDefault = false;

    for (const row of issuePlanRows) {
      totalUnits += row.selectedQty;
      if (!row.selectedPartId) {
        missingCriteriaNames.push(row.detail.criteria_name);
        continue;
      }
      if (row.isOverridden || row.selectedQty !== 1 || !row.detail.suggested_part_id) {
        hasChangesFromDefault = true;
      }
      demandByPartId.set(
        row.selectedPartId,
        (demandByPartId.get(row.selectedPartId) || 0) + row.selectedQty,
      );
      if (row.selectedPart?.unit_price !== undefined) {
        totalEstimatedCost += Number(row.selectedPart.unit_price) * row.selectedQty;
      }
    }

    const shortages = [];
    for (const [partId, needed] of demandByPartId.entries()) {
      const part = partsById.get(partId);
      if (!part) {
        continue;
      }
      const available = Number(part.stock_quantity ?? 0);
      if (available < needed) {
        shortages.push({
          partId,
          partCode: part.part_code,
          partName: part.part_name,
          available,
          needed,
        });
      }
    }

    return {
      demandByPartId,
      missingCriteriaNames,
      shortages,
      totalUnits,
      totalEstimatedCost,
      hasChangesFromDefault,
    };
  }, [issuePlanRows, partsById]);

  if (!isAdmin || !inspection || !device) {
    return null;
  }

  const isLocked = Boolean(
    inspection.is_locked ||
      justLockedResult ||
      ['LOCKED', 'READY_FOR_SALE', 'SOLD', 'IN_WARRANTY'].includes(deviceStatus),
  );
  const isRejected =
    inspection.overall_grade === 'REJECTED' ||
    inspection.is_rejected === true ||
    deviceStatus === 'RETURNED_TO_SELLER';
  const canOpenApproveFlow =
    !isLocked &&
    !isRejected &&
    inspection.seller_agreed === true &&
    deviceStatus === 'WAITING_APPROVAL' &&
    failReplaceDetails.length > 0;

  const isDirectLockReady =
    !isLocked &&
    !isRejected &&
    inspection.seller_agreed === true &&
    deviceStatus === 'WAITING_APPROVAL' &&
    failReplaceDetails.length === 0;

  const refurbishItems =
    justApprovedResult?.items?.length > 0
      ? justApprovedResult.items
      : Array.isArray(device.replacements)
        ? device.replacements
        : [];
  const refurbishTotalCount = Number(
    inspection.total_replacements || justApprovedResult?.total_items_issued || refurbishItems.length || 0,
  );
  const refurbishCompletedCount =
    inspection.total_replacements > 0
      ? Number(inspection.completed_replacements ?? 0)
      : refurbishItems.filter((rep) => Boolean(rep.replaced_by || rep.is_completed)).length;
  const refurbishPendingCount = Math.max(0, refurbishTotalCount - refurbishCompletedCount);
  const isRefurbishCompleted =
    !isLocked &&
    deviceStatus === 'REFURBISHING' &&
    Boolean(
      inspection.is_refurbish_completed ||
        inspection.ready_for_lock ||
        (refurbishTotalCount > 0 && refurbishPendingCount === 0),
    );
  const isRefurbishingWaiting =
    !isLocked && (deviceStatus === 'REFURBISHING' || Boolean(justApprovedResult)) && !isRefurbishCompleted;

  const effectiveFinalRetailPrice =
    justLockedResult?.final_retail_price ??
    inspection.final_retail_price ??
    device.latest_inspection?.final_retail_price ??
    null;
  const effectiveLockedAt =
    justLockedResult?.locked_at ?? inspection.locked_at ?? device.latest_inspection?.locked_at ?? null;
  const effectiveApprovedByName =
    justLockedResult?.approved_by_name ??
    inspection.approved_by_name ??
    null;
  const effectiveQrCode = justLockedResult?.qr_code ?? device.qr_code ?? null;
  const gradeMeta = OVERALL_GRADE_META[inspection.overall_grade] || {
    label: inspection.overall_grade,
    warrantyMonths: null,
  };
  const effectiveWarrantyMonths =
    inspection.recommended_warranty_months ?? gradeMeta.warrantyMonths ?? null;

  const handleCopyQrCode = async (qrText) => {
    try {
      if (navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
        await navigator.clipboard.writeText(qrText);
        message.success('Đã sao chép mã truy xuất QR.');
        return;
      }
      message.info('Trình duyệt không hỗ trợ sao chép tự động.');
    } catch {
      message.info('Không thể sao chép tự động vào khay nhớ tạm.');
    }
  };

  const handleSelectPart = (criteriaId, nextPartId) => {
    setErrorState(null);
    setConfirmRecordId(null);
    setDraftAdjustments((prev) => ({
      ...prev,
      [recordId]: {
        ...(prev[recordId] || {}),
        [criteriaId]: {
          partId: nextPartId || '',
          quantity: prev[recordId]?.[criteriaId]?.quantity ?? 1,
        },
      },
    }));
  };

  const handleChangeQty = (criteriaId, currentPartId, nextVal) => {
    const qty = Math.min(50, Math.max(1, Number(nextVal) || 1));
    setErrorState(null);
    setConfirmRecordId(null);
    setDraftAdjustments((prev) => ({
      ...prev,
      [recordId]: {
        ...(prev[recordId] || {}),
        [criteriaId]: {
          partId: prev[recordId]?.[criteriaId]?.partId ?? currentPartId ?? '',
          quantity: qty,
        },
      },
    }));
  };

  const handleRefreshStock = async () => {
    setErrorState(null);
    await loadCompatibleParts();
    if (onReloadRequest) {
      await onReloadRequest();
    }
  };

  const handleExecuteApprove = async () => {
    if (submitting) {
      return;
    }

    if (demandAnalysis.missingCriteriaNames.length > 0) {
      setErrorState({
        recordId,
        message: `Chưa chọn linh kiện thay thế cho: ${demandAnalysis.missingCriteriaNames.join(', ')}.`,
      });
      setConfirmRecordId(null);
      return;
    }

    setSubmitting(true);
    setErrorState(null);

    if (devMode !== 'live') {
      if (demandAnalysis.shortages.length > 0) {
        const shortageLabels = demandAnalysis.shortages.map(
          (s) => `${s.partName} (${s.partCode}: còn ${s.available}, cần ${s.needed})`,
        );
        setErrorState({
          recordId,
          message: `Linh kiện trong kho không đủ: ${shortageLabels.join('; ')}`,
        });
        setConfirmRecordId(null);
        setSubmitting(false);
        return;
      }

      const nowIso = new Date().toISOString();
      const simulatedItems = issuePlanRows.map((row) => {
        const remainingStock = Math.max(
          0,
          Number(row.selectedPart?.stock_quantity ?? 0) -
            (demandAnalysis.demandByPartId.get(row.selectedPartId) || row.selectedQty),
        );
        const minThreshold = Number(row.selectedPart?.min_stock_threshold ?? 3);
        const unitCost = Number(row.selectedPart?.unit_price ?? 0);
        return {
          replacement_id: `rep-sim-${row.detail.criteria_id}`,
          criteria_id: row.detail.criteria_id,
          part_id: row.selectedPartId,
          part_code: row.selectedPart?.part_code || 'SKU',
          part_name: row.selectedPart?.part_name || 'Linh kiện kho',
          category: row.selectedPart?.category || 'PIN',
          quantity: row.selectedQty,
          unit_cost_snapshot: unitCost.toFixed(2),
          line_total_cost: (unitCost * row.selectedQty).toFixed(2),
          remaining_stock: remainingStock,
          min_stock_threshold: minThreshold,
          is_low_stock: remainingStock <= minThreshold,
          is_out_of_stock: remainingStock === 0,
          is_overridden: row.isOverridden,
          original_suggested_part_id: row.detail.suggested_part_id,
          approved_by: 'usr-admin-dev',
          approved_by_name: 'Quản trị viên',
          replaced_by: null,
          replaced_at: nowIso,
        };
      });

      const simulatedPayload = {
        record_id: recordId,
        device_id: device.device_id,
        receipt_code: device.receipt_code,
        imei_1: device.imei_1,
        previous_device_status: 'WAITING_APPROVAL',
        device_status: 'REFURBISHING',
        approved_by: 'usr-admin-dev',
        approved_by_name: 'Quản trị viên',
        approved_at: nowIso,
        total_items_issued: simulatedItems.length,
        total_units_issued: demandAnalysis.totalUnits,
        approved_total_cost: demandAnalysis.totalEstimatedCost.toFixed(2),
        items: simulatedItems,
        next_step_hint:
          'Đã xuất kho linh kiện và chuyển thiết bị sang Đang thay linh kiện chờ kỹ thuật viên xác nhận.',
      };

      setApprovedByRecord((prev) => ({ ...prev, [recordId]: simulatedPayload }));
      setConfirmRecordId(null);
      setSubmitting(false);
      message.success(
        `Đã duyệt xuất kho ${simulatedPayload.total_units_issued} linh kiện thành công.`,
      );
      if (onApproveSuccess) {
        await onApproveSuccess(simulatedPayload);
      }
      return;
    }

    try {
      const overrideItems = demandAnalysis.hasChangesFromDefault
        ? issuePlanRows.map((row) => ({
            criteria_id: row.detail.criteria_id,
            part_id: row.selectedPartId,
            quantity: row.selectedQty,
          }))
        : undefined;

      const res = await inspectionsApi.approveParts(recordId, {
        items: overrideItems,
        note: noteText,
      });
      const payload = res.data;
      setApprovedByRecord((prev) => ({ ...prev, [recordId]: payload }));
      setConfirmRecordId(null);
      setDraftAdjustments((prev) => {
        const next = { ...prev };
        delete next[recordId];
        return next;
      });
      message.success(
        humanizeApiMessage(res.message) ||
          `Đã duyệt xuất kho ${payload?.total_units_issued || demandAnalysis.totalUnits} linh kiện.`,
      );
      if (onApproveSuccess) {
        await onApproveSuccess(payload);
      }
    } catch (err) {
      const friendly =
        humanizeApiMessage(err.message) ||
        'Không thể duyệt xuất kho linh kiện lúc này. Vui lòng kiểm tra tồn kho và thử lại.';
      setErrorState({ recordId, message: friendly });
      setConfirmRecordId(null);
    } finally {
      setSubmitting(false);
    }
  };

  const panelTitle = isLocked
    ? 'Hồ sơ kiểm định đã khóa cố định'
    : isDirectLockReady || isRefurbishCompleted || isRefurbishingWaiting
      ? 'Theo dõi thay thế & Chốt giá khóa hồ sơ'
      : 'Phê duyệt xuất kho linh kiện';

  const panelSubtitle = isLocked
    ? 'Toàn bộ kết quả kiểm định, linh kiện thay thế và giá bán lẻ đã được niêm phong an toàn.'
    : isDirectLockReady
      ? 'Kiểm tra lại thông tin đánh giá và chốt giá bán lẻ để khóa hồ sơ, cấp mã QR cho thiết bị.'
      : isRefurbishCompleted
        ? 'Kỹ thuật viên đã thay xong linh kiện. Hãy chốt giá bán lẻ để niêm phong hồ sơ và cấp mã QR.'
        : isRefurbishingWaiting
          ? 'Theo dõi tiến độ lắp đặt linh kiện tại bàn kỹ thuật trước khi mở khóa chốt giá.'
          : 'Kiểm tra mã linh kiện đề xuất, tồn kho hiện có và xác nhận trừ kho để kỹ thuật viên tiến hành thay thế.';

  return (
    <section
      aria-label={panelTitle}
      data-testid="gate3-approve-parts-panel"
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
          alignItems: 'flex-start',
          justifyContent: 'space-between',
          gap: 10,
        }}
      >
        <div style={{ minWidth: 0, flex: '1 1 240px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            {isLocked ? (
              <ShieldCheck size={18} color="#0F766E" aria-hidden="true" />
            ) : isDirectLockReady || isRefurbishCompleted ? (
              <Lock size={18} color="#0F766E" aria-hidden="true" />
            ) : (
              <PackageCheck size={18} color="#0F766E" aria-hidden="true" />
            )}
            <Typography.Title level={4} style={{ margin: 0, fontSize: 16.5, lineHeight: 1.35 }}>
              {panelTitle}
            </Typography.Title>
          </div>
          <Typography.Text style={{ fontSize: 13.5, color: 'var(--text-secondary)', display: 'block', marginTop: 4 }}>
            {panelSubtitle}
          </Typography.Text>
        </div>

        <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 8, flexShrink: 0 }}>
          {detailLink ? (
            <LinkButton
              to={detailLink}
              size="small"
              icon={<ArrowRight size={14} />}
              iconPlacement="end"
              className="app-touch-target"
            >
              Xem đủ 25 hạng mục
            </LinkButton>
          ) : null}
        </div>
      </div>

      {isLocked ? (
        <LockedDossierSummary
          inspection={inspection}
          deviceStatus={deviceStatus}
          qrCode={effectiveQrCode}
          finalRetailPrice={effectiveFinalRetailPrice}
          lockedAt={effectiveLockedAt}
          approvedByName={effectiveApprovedByName}
          replacements={Array.isArray(device.replacements) ? device.replacements : []}
          onCopyQr={handleCopyQrCode}
          onOpenQrLabel={() => setQrModalDeviceId(device.device_id)}
        />
      ) : isRejected ? (
        <Alert
          type="error"
          showIcon
          title="Thiết bị đã dừng quy trình — Không áp dụng xuất kho hoặc khóa hồ sơ"
          description="Thiết bị không đạt kiểm định đầu vào hoặc người bán từ chối giá thu mua nên không thể duyệt xuất kho linh kiện hay khóa phiếu."
        />
      ) : deviceStatus === 'REFURBISHING' || justApprovedResult ? (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          <RefurbishingIssuedList
            items={refurbishItems}
            completedCount={refurbishCompletedCount}
            totalCount={refurbishTotalCount}
            isRefurbishCompleted={isRefurbishCompleted}
            overallScore={inspection.overall_score}
            overallGrade={inspection.overall_grade}
            warrantyMonths={effectiveWarrantyMonths}
          />

          <div
            style={{
              border: isRefurbishCompleted ? '1px solid #99F6E4' : '1px solid var(--border-hairline)',
              backgroundColor: isRefurbishCompleted ? '#F0FDFA' : '#F8FAFC',
              borderRadius: 10,
              padding: 14,
              display: 'flex',
              flexDirection: 'column',
              gap: 10,
            }}
          >
            <div className="decision-actions-row">
              <Button
                type="primary"
                icon={<Lock size={15} />}
                disabled={!isRefurbishCompleted}
                onClick={() => setLockModalRecordId(recordId)}
                data-testid="lock-inspection-btn"
                className="app-touch-target wrap-text-btn"
                style={{ fontWeight: 600 }}
              >
                Chốt giá &amp; Khóa hồ sơ
              </Button>
              {!isRefurbishCompleted ? (
                <Button
                  icon={<RefreshCw size={14} />}
                  onClick={handleRefreshStock}
                  className="app-touch-target"
                >
                  Tải lại tiến độ
                </Button>
              ) : null}
            </div>

            {!isRefurbishCompleted ? (
              <div
                data-testid="lock-blocked-reason"
                style={{ fontSize: 12.5, color: '#9A3412', fontWeight: 500, lineHeight: 1.45 }}
              >
                Chưa thể khóa hồ sơ: còn {Math.max(1, refurbishPendingCount)} linh kiện đang chờ kỹ thuật viên xác nhận hoàn tất lắp đặt trên ứng dụng kỹ thuật.
              </div>
            ) : null}
          </div>
        </div>
      ) : isDirectLockReady ? (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          <Alert
            type="success"
            showIcon
            icon={<CheckCircle2 size={17} />}
            title="Không phát sinh linh kiện cần thay thế"
            description="Người bán đã đồng ý giá thu mua và toàn bộ tiêu chí kiểm tra không yêu cầu thay linh kiện. Thiết bị đủ điều kiện chốt giá bán lẻ và khóa cố định hồ sơ ngay."
          />

          <div className="decision-actions-row">
            <Button
              type="primary"
              icon={<Lock size={15} />}
              onClick={() => setLockModalRecordId(recordId)}
              data-testid="lock-inspection-btn"
              className="app-touch-target wrap-text-btn"
              style={{ fontWeight: 600 }}
            >
              Chốt giá &amp; Khóa hồ sơ
            </Button>
          </div>
        </div>
      ) : !canOpenApproveFlow ? (
        <Alert
          type="info"
          showIcon
          title="Chưa đến bước duyệt xuất kho linh kiện"
          description="Chỉ có thể duyệt xuất kho sau khi kỹ thuật viên nộp đủ 25 hạng mục và người bán đã xác nhận đồng ý giá thu mua."
        />
      ) : (
        <>
          {devMode === 'live' && compatibleFetch.loading && partsCatalog.length === 0 ? (
            <Skeleton active paragraph={{ rows: 4 }} />
          ) : null}

          {compatibleFetch.error ? (
            <Alert
              type="warning"
              showIcon
              title="Chưa tải được danh sách linh kiện tương thích theo dòng máy"
              description={
                <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10 }}>
                  <span>{compatibleFetch.error}</span>
                  <Button size="small" icon={<RefreshCw size={13} />} onClick={loadCompatibleParts}>
                    Thử lại
                  </Button>
                </div>
              }
            />
          ) : null}

          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            {issuePlanRows.map((row) => {
              const { detail, selectedPartId, selectedQty, selectedPart, isOverridden } = row;
              const stockQty = selectedPart ? Number(selectedPart.stock_quantity ?? 0) : null;
              const totalNeededForPart = selectedPartId
                ? demandAnalysis.demandByPartId.get(selectedPartId) || selectedQty
                : selectedQty;
              const isShortStock = stockQty !== null && stockQty < totalNeededForPart;
              const lineCost =
                selectedPart?.unit_price !== undefined
                  ? Number(selectedPart.unit_price) * selectedQty
                  : 0;
              const orderNo = detail.display_order || '';

              return (
                <div
                  key={detail.detail_id || detail.criteria_id}
                  data-testid={`gate3-item-${detail.criteria_id}`}
                  style={{
                    border: isShortStock ? '1px solid #FCA5A5' : '1px solid var(--border-hairline)',
                    backgroundColor: isShortStock ? '#FEF2F2' : '#F8FAFC',
                    borderRadius: 10,
                    padding: 14,
                    display: 'flex',
                    flexDirection: 'column',
                    gap: 10,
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
                      <div style={{ fontWeight: 600, fontSize: 14, color: 'var(--text-primary)', overflowWrap: 'anywhere' }}>
                        {orderNo ? `#${String(orderNo).padStart(2, '0')} · ` : ''}
                        {detail.criteria_name}
                      </div>
                      <div style={{ fontSize: 12.5, color: 'var(--text-secondary)', marginTop: 2, overflowWrap: 'anywhere' }}>
                        {detail.group_name ? `${detail.group_name} · ` : ''}
                        Trừ{' '}
                        <span className="tabular-nums" style={{ fontWeight: 600 }}>
                          {detail.deducted_points} điểm
                        </span>
                        {detail.note ? ` · ${detail.note}` : ''}
                      </div>
                    </div>

                    <div
                      style={{
                        display: 'flex',
                        flexWrap: 'wrap',
                        alignItems: 'center',
                        gap: 8,
                        minWidth: 0,
                        maxWidth: '100%',
                      }}
                    >
                      <DefectInlineThumb
                        url={detail.evidence_image_url}
                        criteriaName={detail.criteria_name}
                      />
                      <Tag
                        color={
                          !selectedPartId
                            ? 'orange'
                            : isShortStock
                              ? 'red'
                              : 'success'
                        }
                        style={{ margin: 0, maxWidth: '100%', fontWeight: 600 }}
                      >
                        {!selectedPartId ? (
                          'Chưa chọn linh kiện'
                        ) : (
                          <span className="tabular-nums">
                            {stockQty === 0
                              ? 'Hết hàng (tồn 0)'
                              : isShortStock
                                ? `Không đủ (tồn ${stockQty}, cần ${totalNeededForPart})`
                                : `Kho còn ${stockQty} -> sau xuất ${stockQty - totalNeededForPart}`}
                          </span>
                        )}
                      </Tag>
                    </div>
                  </div>

                  <div className="gate3-part-controls">
                    <div style={{ minWidth: 0, flex: '1 1 220px', maxWidth: '100%' }}>
                      <label
                        htmlFor={`part-select-${detail.criteria_id}`}
                        style={{
                          display: 'block',
                          fontSize: 12.5,
                          fontWeight: 500,
                          color: 'var(--text-secondary)',
                          marginBottom: 4,
                        }}
                      >
                        Linh kiện xuất kho {isOverridden ? '(Đã điều chỉnh)' : '(Theo đề xuất kỹ thuật)'}
                      </label>
                      <Select
                        id={`part-select-${detail.criteria_id}`}
                        showSearch
                        style={{ width: '100%' }}
                        value={selectedPartId || undefined}
                        placeholder="Chọn linh kiện tương thích trong kho"
                        optionFilterProp="label"
                        onChange={(val) => handleSelectPart(detail.criteria_id, val)}
                        options={partSelectOptions}
                        disabled={submitting}
                      />
                    </div>

                    <div style={{ width: 96, flexShrink: 0 }}>
                      <label
                        htmlFor={`part-qty-${detail.criteria_id}`}
                        style={{
                          display: 'block',
                          fontSize: 12.5,
                          fontWeight: 500,
                          color: 'var(--text-secondary)',
                          marginBottom: 4,
                        }}
                      >
                        Số lượng
                      </label>
                      <InputNumber
                        id={`part-qty-${detail.criteria_id}`}
                        min={1}
                        max={50}
                        precision={0}
                        style={{ width: '100%' }}
                        value={selectedQty}
                        onChange={(val) => handleChangeQty(detail.criteria_id, selectedPartId, val)}
                        disabled={submitting}
                      />
                    </div>

                    <div
                      style={{
                        minWidth: 120,
                        textAlign: 'right',
                        display: 'flex',
                        flexDirection: 'column',
                        alignItems: 'flex-end',
                        justifyContent: 'flex-end',
                        flexShrink: 0,
                      }}
                    >
                      <span style={{ fontSize: 12, color: 'var(--text-muted)' }}>Thành tiền xuất</span>
                      <strong className="tabular-nums" style={{ fontSize: 15, color: '#0F766E' }}>
                        {selectedPart ? formatVnd(lineCost) : '—'}
                      </strong>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>

          <div
            style={{
              border: '1px solid #99F6E4',
              backgroundColor: '#F0FDFA',
              borderRadius: 10,
              padding: '12px 14px',
              display: 'flex',
              flexWrap: 'wrap',
              alignItems: 'center',
              justifyContent: 'space-between',
              gap: 10,
            }}
          >
            <div style={{ fontSize: 13.5, color: '#115E59' }}>
              Tổng dự kiến xuất kho:{' '}
              <strong className="tabular-nums">{issuePlanRows.length}</strong> hạng mục (
              <strong className="tabular-nums">{demandAnalysis.totalUnits}</strong> linh kiện)
            </div>
            <div className="tabular-nums" style={{ fontSize: 16, fontWeight: 700, color: '#0F766E' }}>
              {formatVnd(demandAnalysis.totalEstimatedCost)}
            </div>
          </div>

          {!submitError && demandAnalysis.shortages.length > 0 ? (
            <Alert
              type="warning"
              showIcon
              icon={<AlertTriangle size={17} />}
              title="Cảnh báo tồn kho không đủ để xuất"
              description={
                <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                  <span>
                    Một số linh kiện đang hết hàng hoặc nhỏ hơn số lượng cần xuất. Hãy đổi sang mã tương thích còn hàng bên trên hoặc nhập thêm tồn kho trước khi xác nhận.
                  </span>
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
                    <Button
                      size="small"
                      icon={<RefreshCw size={13} />}
                      onClick={handleRefreshStock}
                    >
                      Tải lại tồn kho mới nhất
                    </Button>
                    <LinkButton to="/admin/parts" size="small">
                      Mở Kho linh kiện
                    </LinkButton>
                  </div>
                </div>
              }
            />
          ) : null}

          <div style={{ marginBottom: 20 }}>
            <label
              htmlFor={`gate3-approve-note-${recordId}`}
              style={{
                display: 'block',
                fontSize: 13,
                fontWeight: 500,
                color: 'var(--text-primary)',
                marginBottom: 6,
              }}
            >
              Ghi chú xuất kho cho kỹ thuật viên (không bắt buộc)
            </label>
            <Input.TextArea
              id={`gate3-approve-note-${recordId}`}
              value={noteText}
              onChange={(e) =>
                setNoteByRecord((prev) => ({ ...prev, [recordId]: e.target.value }))
              }
              disabled={submitting}
              maxLength={1000}
              showCount
              rows={2}
              placeholder="Ví dụ: Xuất đúng mã pin chính hãng mới nhập, nhờ kỹ thuật kiểm tra dòng sạc sau thay."
            />
          </div>

          {submitError ? (
            <Alert
              type="error"
              showIcon
              data-testid="gate3-approve-error-alert"
              title="Không thể duyệt xuất kho linh kiện"
              description={
                <div style={{ display: 'flex', flexDirection: 'column', gap: 8, alignItems: 'flex-start' }}>
                  <span style={{ overflowWrap: 'anywhere' }}>{submitError}</span>
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
                    <Button
                      size="small"
                      icon={<RefreshCw size={13} />}
                      onClick={handleRefreshStock}
                    >
                      Tải lại tồn kho mới nhất
                    </Button>
                    <LinkButton to="/admin/parts" size="small">
                      Kiểm tra Kho linh kiện
                    </LinkButton>
                  </div>
                </div>
              }
            />
          ) : null}

          {confirmOpen ? (
            <div
              data-testid="gate3-approve-confirm-box"
              style={{
                border: '1px solid #5EEAD4',
                backgroundColor: '#F0FDFA',
                borderRadius: 10,
                padding: 14,
                display: 'flex',
                flexDirection: 'column',
                gap: 10,
              }}
            >
              <div style={{ fontSize: 13.5, fontWeight: 600, color: '#115E59' }}>
                Xác nhận trừ tồn kho và giao linh kiện cho kỹ thuật viên?
              </div>
              <ul style={{ margin: 0, paddingLeft: 18, fontSize: 13, color: '#0F172A' }}>
                {issuePlanRows.map((row) => (
                  <li key={row.detail.criteria_id} style={{ overflowWrap: 'anywhere' }}>
                    <strong>{row.selectedPart?.part_name || 'Linh kiện đã chọn'}</strong>{' '}
                    <span className="mono-code">({row.selectedPart?.part_code || '—'})</span> — SL:{' '}
                    <strong className="tabular-nums">{row.selectedQty}</strong>
                  </li>
                ))}
              </ul>
              <div className="decision-actions-row">
                <Button
                  type="primary"
                  loading={submitting}
                  onClick={handleExecuteApprove}
                  className="app-touch-target wrap-text-btn"
                  style={{ fontWeight: 600 }}
                >
                  Xác nhận duyệt xuất kho
                </Button>
                <Button
                  disabled={submitting}
                  onClick={() => setConfirmRecordId(null)}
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
                icon={<PackageCheck size={16} />}
                loading={submitting}
                onClick={() => {
                  setErrorState(null);
                  setConfirmRecordId(recordId);
                }}
                className="app-touch-target wrap-text-btn"
                style={{ fontWeight: 600 }}
              >
                Duyệt xuất kho
              </Button>
            </div>
          )}
        </>
      )}

      <LockInspectionModal
        open={Boolean(recordId && lockModalRecordId === recordId)}
        device={device}
        inspection={inspection}
        lockBranchLabel={
          deviceStatus === 'WAITING_APPROVAL'
            ? 'Khóa hồ sơ trực tiếp (không cần thay linh kiện)'
            : 'Khóa hồ sơ sau khi kỹ thuật viên hoàn tất thay linh kiện'
        }
        devMode={devMode}
        onClose={() => setLockModalRecordId(null)}
        onLocked={async (lockPayload) => {
          setLockedByRecord((prev) => ({ ...prev, [recordId]: lockPayload }));
          setLockModalRecordId(null);
          if (onLockSuccess) {
            await onLockSuccess(lockPayload);
          }
        }}
      />

      <QrLabelModal
        open={Boolean(device?.device_id && qrModalDeviceId === device.device_id)}
        deviceId={device.device_id}
        fallbackDevice={{
          ...device,
          status: justLockedResult ? 'LOCKED' : deviceStatus,
          qr_code: effectiveQrCode,
          latest_inspection: {
            ...(device.latest_inspection || {}),
            overall_score: inspection.overall_score,
            overall_grade: inspection.overall_grade,
            final_retail_price: effectiveFinalRetailPrice,
            locked_at: effectiveLockedAt,
          },
        }}
        devMode={devMode}
        onClose={() => setQrModalDeviceId(null)}
        onMarkedReady={async () => {
          if (onReloadRequest) {
            await onReloadRequest();
          }
        }}
      />
    </section>
  );
}
