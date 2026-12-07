import { Alert, App as AntApp, Button, Image, Input, Skeleton, Tag, Typography } from 'antd';
import {
  AlertTriangle,
  Camera,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Package,
  RefreshCw,
  ShieldCheck,
  XCircle,
} from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';

import { resolveMediaUrl } from '../../api/client';
import { inspectionsApi } from '../../api/inspectionsApi';
import {
  INSPECTION_RESULT_STATUS_META,
  OVERALL_GRADE_META,
  formatDateTimeVi,
  formatVnd,
  humanizeApiMessage,
} from '../../constants/deviceMeta';

function findRecordedSellerNote(timeline) {
  if (!Array.isArray(timeline)) {
    return null;
  }
  const decisionEvents = timeline.filter((ev) => ev?.event_type === 'SELLER_DECISION');
  if (decisionEvents.length === 0) {
    return null;
  }
  const latest = decisionEvents[decisionEvents.length - 1];
  const note = latest?.metadata?.note;
  return typeof note === 'string' && note.trim() ? note.trim() : null;
}

function MetricCell({ label, value, caption, highlighted = false, danger = false }) {
  return (
    <div
      className="valuation-metric-cell"
      style={{
        border: highlighted
          ? '1px solid #99F6E4'
          : danger
            ? '1px solid #FECACA'
            : '1px solid var(--border-hairline)',
        backgroundColor: highlighted ? '#F0FDFA' : danger ? '#FEF2F2' : '#F8FAFC',
        borderRadius: 10,
        padding: '12px 14px',
        display: 'flex',
        flexDirection: 'column',
        gap: 4,
        minWidth: 0,
      }}
    >
      <span
        style={{
          fontSize: 12.5,
          fontWeight: 500,
          color: highlighted ? '#115E59' : danger ? '#991B1B' : 'var(--text-secondary)',
          lineHeight: 1.35,
        }}
      >
        {label}
      </span>
      <span
        className="tabular-nums"
        style={{
          fontSize: highlighted || danger ? 19 : 16.5,
          fontWeight: 700,
          color: highlighted ? '#0F766E' : danger ? '#DC2626' : 'var(--text-primary)',
          lineHeight: 1.3,
          overflowWrap: 'anywhere',
        }}
      >
        {value}
      </span>
      {caption ? (
        <span
          style={{
            fontSize: 12,
            color: highlighted ? '#0F766E' : danger ? '#991B1B' : 'var(--text-muted)',
            lineHeight: 1.4,
            overflowWrap: 'anywhere',
          }}
        >
          {caption}
        </span>
      ) : null}
    </div>
  );
}

function DefectInlinePreview({ url, criteriaName }) {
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
        width: 54,
        height: 54,
        borderRadius: 8,
        overflow: 'hidden',
        border: '1px solid var(--border-hairline)',
        backgroundColor: '#0F172A',
        flexShrink: 0,
      }}
    >
      <Image
        src={src}
        alt={`Ảnh lỗi kiểm định: ${criteriaName}`}
        width={54}
        height={54}
        style={{ width: 54, height: 54, objectFit: 'cover', display: 'block' }}
        preview={{ cover: 'Xem' }}
        onError={() => setBroken(true)}
      />
    </div>
  );
}

function DefectItemRow({ item }) {
  const resultMeta = INSPECTION_RESULT_STATUS_META[item.result_status] || {
    label: item.result_status,
    tagColor: 'default',
  };
  const part = item.suggested_part;
  const outOfStock = part ? Boolean(part.is_out_of_stock || Number(part.stock_quantity) <= 0) : false;

  return (
    <div
      style={{
        border: '1px solid var(--border-hairline)',
        borderRadius: 10,
        padding: '12px 14px',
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
          flexWrap: 'wrap',
          alignItems: 'flex-start',
          justifyContent: 'space-between',
          gap: 8,
        }}
      >
        <div style={{ minWidth: 0, flex: '1 1 210px' }}>
          <span
            style={{
              fontWeight: 600,
              fontSize: 13.5,
              color: 'var(--text-primary)',
              overflowWrap: 'anywhere',
              lineHeight: 1.4,
            }}
          >
            {item.criteria_name}
          </span>
          {item.group_name ? (
            <div style={{ fontSize: 12, color: 'var(--text-muted)', marginTop: 2 }}>
              {item.group_name}
            </div>
          ) : null}
        </div>

        <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 6, flexShrink: 0 }}>
          <Tag color={resultMeta.tagColor} style={{ margin: 0, whiteSpace: 'nowrap' }}>
            {resultMeta.label}
          </Tag>
          {item.deducted_points > 0 ? (
            <Tag color="default" style={{ margin: 0, whiteSpace: 'nowrap', fontWeight: 600 }}>
              <span className="tabular-nums">-{item.deducted_points} điểm</span>
            </Tag>
          ) : null}
        </div>
      </div>

      {item.note || item.evidence_image_url ? (
        <div
          style={{
            display: 'flex',
            flexWrap: 'wrap',
            alignItems: 'flex-start',
            justifyContent: 'space-between',
            gap: 10,
          }}
        >
          {item.note ? (
            <div
              style={{
                fontSize: 13,
                color: 'var(--text-secondary)',
                lineHeight: 1.45,
                overflowWrap: 'anywhere',
                flex: '1 1 200px',
              }}
            >
              {item.note}
            </div>
          ) : (
            <span />
          )}
          <DefectInlinePreview
            url={item.evidence_image_url}
            criteriaName={item.criteria_name}
          />
        </div>
      ) : null}

      {part ? (
        <div
          style={{
            marginTop: 2,
            padding: '8px 10px',
            borderRadius: 8,
            backgroundColor: '#F8FAFC',
            border: '1px solid var(--border-hairline)',
            display: 'flex',
            flexWrap: 'wrap',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: 8,
          }}
        >
          <div style={{ display: 'flex', alignItems: 'flex-start', gap: 8, minWidth: 0, flex: '1 1 200px' }}>
            <Package size={15} color="#0F766E" style={{ marginTop: 2, flexShrink: 0 }} aria-hidden="true" />
            <div style={{ minWidth: 0 }}>
              <div style={{ fontSize: 13, fontWeight: 600, color: 'var(--text-primary)', overflowWrap: 'anywhere' }}>
                {part.part_name}
              </div>
              <div className="mono-code" style={{ fontSize: 12, color: 'var(--text-muted)' }}>
                Mã kho: {part.part_code}
              </div>
            </div>
          </div>

          <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 8, flexShrink: 0 }}>
            <span className="tabular-nums" style={{ fontWeight: 600, fontSize: 13, color: '#0F766E' }}>
              {formatVnd(part.unit_price)}
            </span>
            <Tag color={outOfStock ? 'red' : 'green'} style={{ margin: 0, whiteSpace: 'nowrap' }}>
              <span className="tabular-nums">
                {outOfStock ? 'Hết hàng trong kho' : `Kho còn ${part.stock_quantity}`}
              </span>
            </Tag>
          </div>
        </div>
      ) : null}
    </div>
  );
}

export function SellerDecisionPanel({
  device,
  devMode = 'live',
  mockInspectionDetail = null,
  userRole = '',
  refreshNonce = 0,
  onInspectionLoaded,
  onDecisionCompleted,
}) {
  const { message } = AntApp.useApp();
  const latestInspection = device?.latest_inspection;
  const recordId = latestInspection?.record_id;

  const [detailFetch, setDetailFetch] = useState({
    recordId: null,
    loading: false,
    data: null,
    error: null,
  });
  const [showAllCriteria, setShowAllCriteria] = useState(false);
  const [noteText, setNoteText] = useState('');
  const [pendingAction, setPendingAction] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState(null);
  const [committedDecision, setCommittedDecision] = useState(null);

  const loadInspectionDetail = useCallback(async () => {
    if (!recordId || devMode !== 'live') {
      return;
    }
    setDetailFetch((prev) => ({
      recordId,
      loading: true,
      data: prev.recordId === recordId ? prev.data : null,
      error: null,
    }));
    try {
      const res = await inspectionsApi.getInspectionDetail(recordId, {
        skipGlobalErrorHandler: true,
      });
      setDetailFetch({
        recordId,
        loading: false,
        data: res.data || null,
        error: null,
      });
      if (onInspectionLoaded && res.data) {
        onInspectionLoaded(res.data);
      }
    } catch (err) {
      setDetailFetch((prev) => ({
        recordId,
        loading: false,
        data: prev.recordId === recordId ? prev.data : null,
        error: humanizeApiMessage(err.message) || 'Chưa tải được chi tiết từng hạng mục kiểm tra.',
      }));
    }
  }, [devMode, onInspectionLoaded, recordId]);

  useEffect(() => {
    if (!recordId || devMode !== 'live') {
      return undefined;
    }
    const timer = window.setTimeout(() => {
      loadInspectionDetail();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [devMode, loadInspectionDetail, recordId, refreshNonce]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setPendingAction(null);
      setSubmitError(null);
      setNoteText('');
      setCommittedDecision(null);
      setShowAllCriteria(false);
    }, 0);
    return () => window.clearTimeout(timer);
  }, [device?.device_id, recordId]);

  const resolvedInspection = useMemo(() => {
    if (devMode !== 'live') {
      return mockInspectionDetail || latestInspection;
    }
    if (detailFetch.recordId === recordId && detailFetch.data) {
      return detailFetch.data;
    }
    return latestInspection;
  }, [detailFetch.data, detailFetch.recordId, devMode, latestInspection, mockInspectionDetail, recordId]);

  if (!latestInspection || !resolvedInspection) {
    return null;
  }

  const gradeKey = resolvedInspection.overall_grade;
  const gradeMeta = OVERALL_GRADE_META[gradeKey] || {
    label: gradeKey,
    tagColor: 'default',
    warrantyMonths: null,
  };

  const details = Array.isArray(resolvedInspection.details) ? resolvedInspection.details : [];
  const nonPassDetails = details.filter((item) => item.result_status !== 'PASS');
  const replaceCount = details.filter((item) => item.result_status === 'FAIL_REPLACE').length;
  const degradedCount = details.filter((item) => item.result_status === 'DEGRADED').length;

  const isGate1Rejected =
    gradeKey === 'REJECTED' || resolvedInspection.is_rejected === true;
  const sellerAgreed =
    committedDecision?.seller_agreed ??
    resolvedInspection.seller_agreed ??
    latestInspection.seller_agreed ??
    null;
  const effectiveDeviceStatus = committedDecision?.device_status || device.status;
  const isLocked = Boolean(resolvedInspection.is_locked ?? latestInspection.is_locked);
  const canRoleDecide = userRole === 'SALESPERSON' || userRole === 'ADMIN';
  const canTakeGate2Decision =
    !isGate1Rejected &&
    sellerAgreed === null &&
    !isLocked &&
    effectiveDeviceStatus === 'INSPECTING' &&
    canRoleDecide;

  const requiresRefurbish =
    resolvedInspection.requires_refurbish !== undefined
      ? Boolean(resolvedInspection.requires_refurbish)
      : Number(resolvedInspection.total_replacement_cost || 0) > 0 || replaceCount > 0;

  const warrantyMonths =
    resolvedInspection.recommended_warranty_months ?? gradeMeta.warrantyMonths ?? null;
  const totalDeductedPoints = Math.max(0, 100 - Number(resolvedInspection.overall_score ?? 100));

  const recordedSellerNote = committedDecision?.note || findRecordedSellerNote(device.timeline);
  const rejectedReasons = Array.isArray(resolvedInspection.rejected_reasons)
    ? resolvedInspection.rejected_reasons.map(humanizeApiMessage).filter(Boolean)
    : [];

  const handleConfirmDecision = async () => {
    if (!pendingAction || submitting) {
      return;
    }
    const agreed = pendingAction === 'AGREE';
    setSubmitting(true);
    setSubmitError(null);

    if (devMode !== 'live') {
      const simulatedStatus = agreed ? 'WAITING_APPROVAL' : 'RETURNED_TO_SELLER';
      const simulatedHint = agreed
        ? requiresRefurbish
          ? 'Đã ghi nhận người bán đồng ý giá thu mua. Thiết bị chuyển sang chờ duyệt xuất kho linh kiện.'
          : 'Đã ghi nhận người bán đồng ý giá thu mua. Thiết bị sẵn sàng chờ khóa hồ sơ.'
        : 'Đã ghi nhận người bán từ chối giá thu mua. Thiết bị đã chuyển hoàn trả khách.';

      setPendingAction(null);
      setSubmitting(false);
      setCommittedDecision({
        seller_agreed: agreed,
        device_status: simulatedStatus,
        note: noteText.trim() || null,
        hint: simulatedHint,
      });
      message.success(simulatedHint);
      if (onDecisionCompleted) {
        await onDecisionCompleted({
          seller_agreed: agreed,
          device_status: simulatedStatus,
          note: noteText.trim() || null,
          next_step_hint: simulatedHint,
        });
      }
      return;
    }

    try {
      const res = await inspectionsApi.submitSellerDecision(recordId, {
        sellerAgreed: agreed,
        note: noteText,
      });
      const payload = res.data;
      const hint =
        humanizeApiMessage(payload?.next_step_hint) ||
        humanizeApiMessage(res.message) ||
        (agreed
          ? 'Đã ghi nhận người bán đồng ý giá thu mua.'
          : 'Đã ghi nhận người bán từ chối giá thu mua — hoàn trả thiết bị.');

      setPendingAction(null);
      setCommittedDecision({
        seller_agreed: agreed,
        device_status: payload?.device_status || (agreed ? 'WAITING_APPROVAL' : 'RETURNED_TO_SELLER'),
        note: noteText.trim() || null,
        hint,
      });
      message.success(hint);
      await loadInspectionDetail();
      if (onDecisionCompleted) {
        await onDecisionCompleted(payload);
      }
    } catch (err) {
      const friendly =
        humanizeApiMessage(err.message) ||
        'Không thể cập nhật thỏa thuận giá lúc này. Vui lòng thử lại.';
      setSubmitError(friendly);
      setPendingAction(null);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <section
      aria-label="Định giá thu mua và thỏa thuận người bán"
      data-testid="seller-decision-panel"
      style={{
        backgroundColor: '#FFFFFF',
        border: '1px solid var(--border-hairline)',
        borderRadius: 12,
        boxShadow: '0 1px 2px rgba(15, 23, 42, 0.04)',
        padding: 20,
        display: 'flex',
        flexDirection: 'column',
        gap: 16,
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
          <Typography.Title level={4} style={{ margin: '0 0 4px', fontSize: 16.5, lineHeight: 1.35 }}>
            Định giá thu mua và kết quả kiểm định
          </Typography.Title>
          <div style={{ fontSize: 13, color: 'var(--text-secondary)', lineHeight: 1.45, overflowWrap: 'anywhere' }}>
            Kỹ thuật viên: <strong>{resolvedInspection.technician_name || 'Chưa cập nhật'}</strong> ·{' '}
            Kiểm định lúc <span className="tabular-nums">{formatDateTimeVi(resolvedInspection.created_at)}</span>
          </div>
        </div>

        {canTakeGate2Decision ? (
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, flexShrink: 0 }}>
            <Tag color="orange" style={{ margin: 0, fontWeight: 600, whiteSpace: 'nowrap' }}>
              Chờ thỏa thuận giá
            </Tag>
          </div>
        ) : null}
      </div>

      <div className="valuation-metrics-grid">
        <MetricCell
          label="Giá thu mua đề xuất"
          value={
            isGate1Rejected
              ? 'Không thu mua'
              : formatVnd(resolvedInspection.suggested_price)
          }
          caption={
            isGate1Rejected
              ? 'Máy không đạt tiêu chuẩn kiểm định đầu vào'
              : 'Đã khấu trừ điểm hao mòn & linh kiện cần thay'
          }
          highlighted={!isGate1Rejected}
          danger={isGate1Rejected}
        />

        <MetricCell
          label="Giá thị trường tham khảo"
          value={formatVnd(device.device_model?.base_market_price)}
          caption="Mức tham chiếu theo dòng máy và dung lượng"
        />

        <MetricCell
          label="Chi phí linh kiện dự kiến"
          value={formatVnd(resolvedInspection.total_replacement_cost)}
          caption={
            Number(resolvedInspection.total_replacement_cost || 0) > 0 || requiresRefurbish
              ? isLocked
                ? 'Tổng chi phí linh kiện đã thay thế'
                : 'Phát sinh linh kiện cần thay thế sau kiểm định'
              : 'Không phát sinh chi phí thay linh kiện'
          }
        />

        <MetricCell
          label="Khấu trừ & Bảo hành dự kiến"
          value={
            warrantyMonths
              ? `-${totalDeductedPoints} điểm · BH ${warrantyMonths} tháng`
              : `-${totalDeductedPoints} điểm · Không đạt`
          }
          caption={gradeMeta.description || gradeMeta.label}
        />
      </div>

      {isGate1Rejected ? (
        <Alert
          type="error"
          showIcon
          icon={<XCircle size={18} />}
          title="Thiết bị không đạt chuẩn kiểm định đầu vào — Đã hoàn trả khách"
          description={
            <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
              <span>
                Không áp dụng thỏa thuận giá thu mua hoặc duyệt xuất kho linh kiện cho hồ sơ này.
              </span>
              {rejectedReasons.length > 0 ? (
                <ul style={{ margin: 0, paddingLeft: 18 }}>
                  {rejectedReasons.map((reason, idx) => (
                    <li key={idx} style={{ overflowWrap: 'anywhere' }}>
                      {reason}
                    </li>
                  ))}
                </ul>
              ) : null}
            </div>
          }
        />
      ) : sellerAgreed === true ? (
        <div
          data-testid="seller-agreed-strip"
          style={{
            display: 'flex',
            flexWrap: 'wrap',
            alignItems: 'center',
            gap: '6px 10px',
            padding: '10px 14px',
            borderRadius: 10,
            border: '1px solid #A7F3D0',
            backgroundColor: '#ECFDF5',
            color: '#065F46',
            fontSize: 13.5,
            lineHeight: 1.45,
          }}
        >
          <CheckCircle2 size={16} color="#16A34A" style={{ flexShrink: 0 }} aria-hidden="true" />
          <span style={{ fontWeight: 600 }}>
            {committedDecision?.hint || 'Người bán đã đồng ý giá thu mua'}
          </span>
          {effectiveDeviceStatus === 'WAITING_APPROVAL' ? (
            <span style={{ color: '#047857', fontSize: 13 }}>
              ·{' '}
              {requiresRefurbish
                ? 'Chờ Quản trị viên duyệt xuất kho linh kiện'
                : 'Không cần thay linh kiện — chờ chốt giá & khóa hồ sơ'}
            </span>
          ) : null}
          {recordedSellerNote ? (
            <span style={{ color: '#047857', fontSize: 13, overflowWrap: 'anywhere' }}>
              · Ghi chú: {recordedSellerNote}
            </span>
          ) : null}
        </div>
      ) : sellerAgreed === false ? (
        <Alert
          type="warning"
          showIcon
          icon={<AlertTriangle size={18} />}
          title={committedDecision?.hint || 'Người bán từ chối giá thu mua — Đã hoàn trả máy'}
          description={
            <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
              <span>
                Giao dịch thu mua đã dừng tại bước thỏa thuận và chặn duyệt xuất kho linh kiện.
              </span>
              {recordedSellerNote ? (
                <span style={{ color: 'var(--text-secondary)', overflowWrap: 'anywhere' }}>
                  Ghi chú lý do: {recordedSellerNote}
                </span>
              ) : null}
            </div>
          }
        />
      ) : canTakeGate2Decision ? (
        <div
          data-testid="seller-decision-actions-box"
          style={{
            border: '1px solid var(--border-strong)',
            backgroundColor: '#F8FAFC',
            borderRadius: 10,
            padding: 16,
            display: 'flex',
            flexDirection: 'column',
            gap: 12,
          }}
        >
          <div style={{ display: 'flex', alignItems: 'flex-start', gap: 8 }}>
            <ShieldCheck
              size={18}
              color="#0F766E"
              style={{ marginTop: 2, flexShrink: 0 }}
              aria-hidden="true"
            />
            <span
              style={{
                fontSize: 15,
                fontWeight: 600,
                color: 'var(--text-primary)',
                lineHeight: 1.4,
              }}
            >
              Xác nhận thỏa thuận giá với người bán
            </span>
          </div>

          <Typography.Text style={{ fontSize: 13.5, color: 'var(--text-secondary)', lineHeight: 1.45 }}>
            Báo lại mức giá thu mua đề xuất cho khách hàng, nhập ghi chú nếu cần rồi chọn kết quả.
          </Typography.Text>

          <div style={{ marginBottom: 20 }}>
            <label
              htmlFor="seller-decision-note"
              style={{
                display: 'block',
                fontSize: 13,
                fontWeight: 500,
                color: 'var(--text-primary)',
                marginBottom: 6,
              }}
            >
              Ghi chú thỏa thuận tại quầy (không bắt buộc)
            </label>
            <Input.TextArea
              id="seller-decision-note"
              value={noteText}
              onChange={(e) => setNoteText(e.target.value)}
              disabled={submitting}
              maxLength={1000}
              showCount
              rows={2}
              placeholder="Ví dụ: Khách đồng ý mức giá sau khi trừ chi phí thay pin mới."
            />
          </div>

          {submitError ? (
            <Alert
              type="error"
              showIcon
              title="Chưa thể cập nhật thỏa thuận giá"
              description={
                <div style={{ display: 'flex', flexDirection: 'column', gap: 8, alignItems: 'flex-start' }}>
                  <span style={{ overflowWrap: 'anywhere' }}>{submitError}</span>
                  {onDecisionCompleted && devMode === 'live' ? (
                    <Button
                      size="small"
                      icon={<RefreshCw size={13} />}
                      onClick={() => onDecisionCompleted(null)}
                    >
                      Tải lại trạng thái mới nhất
                    </Button>
                  ) : null}
                </div>
              }
            />
          ) : null}

          {pendingAction ? (
            <div
              data-testid="seller-decision-confirm-box"
              style={{
                border: pendingAction === 'AGREE' ? '1px solid #5EEAD4' : '1px solid #FCA5A5',
                backgroundColor: pendingAction === 'AGREE' ? '#F0FDFA' : '#FEF2F2',
                borderRadius: 10,
                padding: 14,
                display: 'flex',
                flexDirection: 'column',
                gap: 12,
              }}
            >
              <div
                style={{
                  fontSize: 13.5,
                  fontWeight: 500,
                  color: pendingAction === 'AGREE' ? '#115E59' : '#991B1B',
                  lineHeight: 1.5,
                }}
              >
                {pendingAction === 'AGREE' ? (
                  <>
                    Xác nhận người bán đồng ý mức giá thu mua{' '}
                    <strong className="tabular-nums">
                      {formatVnd(resolvedInspection.suggested_price)}
                    </strong>
                    ?{' '}
                    {requiresRefurbish
                      ? 'Thiết bị sẽ chuyển sang trạng thái Chờ duyệt xuất kho linh kiện.'
                      : 'Thiết bị sẽ chuyển sang trạng thái Chờ duyệt để chốt giá bán.'}
                  </>
                ) : (
                  <>
                    Xác nhận người bán từ chối bán máy? Thiết bị sẽ chuyển sang{' '}
                    <strong>Đã hoàn trả khách</strong> và chặn duyệt xuất kho linh kiện.
                  </>
                )}
              </div>

              <div className="decision-actions-row">
                <Button
                  type={pendingAction === 'AGREE' ? 'primary' : 'default'}
                  danger={pendingAction === 'REJECT'}
                  loading={submitting}
                  onClick={handleConfirmDecision}
                  className="app-touch-target wrap-text-btn"
                  style={{ fontWeight: 600 }}
                >
                  {pendingAction === 'AGREE'
                    ? 'Xác nhận đồng ý thu mua'
                    : 'Xác nhận hoàn trả máy'}
                </Button>
                <Button
                  disabled={submitting}
                  onClick={() => setPendingAction(null)}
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
                icon={<CheckCircle2 size={16} />}
                onClick={() => {
                  setSubmitError(null);
                  setPendingAction('AGREE');
                }}
                className="app-touch-target wrap-text-btn"
                style={{ fontWeight: 600 }}
              >
                Đồng ý thu mua
              </Button>
              <Button
                danger
                icon={<XCircle size={16} />}
                onClick={() => {
                  setSubmitError(null);
                  setPendingAction('REJECT');
                }}
                className="app-touch-target wrap-text-btn"
                style={{ fontWeight: 500 }}
              >
                Từ chối - Hoàn trả máy
              </Button>
            </div>
          )}
        </div>
      ) : (
        <Alert
          type="info"
          showIcon
          title="Chưa đến bước hoặc không thể cập nhật thỏa thuận giá"
          description={
            !canRoleDecide
              ? 'Chỉ Nhân viên kinh doanh hoặc Quản trị viên mới được ghi nhận thỏa thuận giá với khách.'
              : 'Thiết bị hiện không ở trạng thái cho phép cập nhật thỏa thuận giá tại quầy.'
          }
        />
      )}

      {devMode === 'live' && detailFetch.loading && details.length === 0 ? (
        <Skeleton active paragraph={{ rows: 3 }} />
      ) : null}

      {devMode === 'live' && detailFetch.error && details.length === 0 ? (
        <Alert
          type="warning"
          showIcon
          title="Không tải được danh sách chi tiết từng tiêu chí"
          description={
            <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10 }}>
              <span>{detailFetch.error}</span>
              <Button size="small" icon={<RefreshCw size={13} />} onClick={loadInspectionDetail}>
                Thử lại
              </Button>
            </div>
          }
        />
      ) : null}

      {details.length > 0 ? (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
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
              <span style={{ fontWeight: 600, fontSize: 14, color: 'var(--text-primary)' }}>
                Các hạng mục lưu ý khi định giá
              </span>
              <Tag color="default" style={{ margin: 0, whiteSpace: 'nowrap' }}>
                <span className="tabular-nums">
                  {replaceCount} cần thay · {degradedCount} hao mòn · {details.length} tiêu chí
                </span>
              </Tag>
            </div>

            <Button
              type="link"
              size="small"
              onClick={() => setShowAllCriteria((prev) => !prev)}
              aria-expanded={showAllCriteria}
              icon={showAllCriteria ? <ChevronUp size={15} /> : <ChevronDown size={15} />}
              iconPlacement="end"
              style={{ paddingInline: 4, fontWeight: 500 }}
            >
              {showAllCriteria ? 'Thu gọn danh sách đầy đủ' : `Xem đủ ${details.length} tiêu chí`}
            </Button>
          </div>

          {nonPassDetails.length === 0 ? (
            <div
              style={{
                border: '1px solid #BBF7D0',
                backgroundColor: '#F0FDF4',
                borderRadius: 10,
                padding: '10px 14px',
                fontSize: 13.5,
                color: '#166534',
                fontWeight: 500,
              }}
            >
              Tất cả {details.length} tiêu chí kiểm tra đều đạt chuẩn, không phát sinh điểm trừ hay thay linh kiện.
            </div>
          ) : (
            <Image.PreviewGroup>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                {nonPassDetails.map((item) => (
                  <DefectItemRow key={item.detail_id || item.criteria_id} item={item} />
                ))}
              </div>
            </Image.PreviewGroup>
          )}

          {showAllCriteria ? (
            <div
              style={{
                border: '1px solid var(--border-hairline)',
                borderRadius: 10,
                overflow: 'hidden',
                backgroundColor: '#FFFFFF',
              }}
            >
              {details.map((item, idx) => {
                const statusMeta = INSPECTION_RESULT_STATUS_META[item.result_status] || {
                  label: item.result_status,
                  tagColor: 'default',
                };
                return (
                  <div
                    key={item.detail_id || item.criteria_id}
                    style={{
                      padding: '10px 14px',
                      borderTop: idx === 0 ? 'none' : '1px solid var(--border-hairline)',
                      display: 'flex',
                      flexWrap: 'wrap',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      gap: 8,
                    }}
                  >
                    <div style={{ minWidth: 0, flex: '1 1 200px' }}>
                      <div style={{ fontSize: 13.5, fontWeight: 500, overflowWrap: 'anywhere' }}>
                        {item.criteria_name}
                      </div>
                      <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>
                        {item.group_name}
                      </div>
                    </div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexShrink: 0 }}>
                      <Tag color={statusMeta.tagColor} style={{ margin: 0, whiteSpace: 'nowrap' }}>
                        {statusMeta.label}
                      </Tag>
                      <span
                        className="tabular-nums"
                        style={{
                          fontSize: 12.5,
                          fontWeight: 600,
                          color: item.deducted_points > 0 ? '#DC2626' : 'var(--text-muted)',
                          minWidth: 54,
                          textAlign: 'right',
                        }}
                      >
                        {item.deducted_points > 0 ? `-${item.deducted_points} đ` : '0 đ'}
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>
          ) : null}
        </div>
      ) : null}

      {Array.isArray(device.replacements) && device.replacements.length > 0 ? (
        <div
          data-testid="integrated-replacements-block"
          style={{
            borderTop: '1px solid var(--border-hairline)',
            paddingTop: 14,
            display: 'flex',
            flexDirection: 'column',
            gap: 8,
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8 }}>
            <span style={{ fontWeight: 600, fontSize: 14, color: 'var(--text-primary)' }}>
              Linh kiện xuất kho &amp; thay thế ({device.replacements.length})
            </span>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            {device.replacements.map((rep) => (
              <div
                key={rep.replacement_id}
                style={{
                  border: '1px solid var(--border-hairline)',
                  backgroundColor: '#F8FAFC',
                  borderRadius: 9,
                  padding: '9px 12px',
                  display: 'flex',
                  flexWrap: 'wrap',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  gap: 8,
                }}
              >
                <div style={{ minWidth: 0, flex: '1 1 220px' }}>
                  <div style={{ fontWeight: 600, fontSize: 13.5, color: 'var(--text-primary)', overflowWrap: 'anywhere' }}>
                    {rep.part_name}{' '}
                    <span className="mono-nowrap" style={{ fontSize: 12, fontWeight: 500, color: 'var(--text-muted)' }}>
                      ({rep.part_code})
                    </span>
                  </div>
                  <div style={{ fontSize: 12, color: 'var(--text-secondary)', marginTop: 2 }}>
                    Duyệt xuất: {rep.approved_by_name || 'Quản trị viên'} · Lắp đặt:{' '}
                    {rep.replaced_by_name || 'Đang chờ kỹ thuật viên'} ·{' '}
                    <span className="tabular-nums">{formatDateTimeVi(rep.replaced_at)}</span>
                  </div>
                </div>
                <span className="tabular-nums" style={{ fontWeight: 700, fontSize: 13.5, color: '#0F766E', whiteSpace: 'nowrap' }}>
                  {formatVnd(rep.unit_cost_snapshot)} × {rep.quantity}
                </span>
              </div>
            ))}
          </div>
        </div>
      ) : null}
    </section>
  );
}
