import {
  Alert,
  App as AntApp,
  Button,
  Form,
  Input,
  InputNumber,
  Modal,
  Tag,
} from 'antd';
import { Lock, ShieldAlert, ShieldCheck } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';

import { inspectionsApi } from '../../api/inspectionsApi';
import {
  OVERALL_GRADE_META,
  formatVnd,
  humanizeApiMessage,
  mapApiErrorsToFormFields,
} from '../../constants/deviceMeta';

function formatVndInput(val) {
  if (val === null || val === undefined || val === '') {
    return '';
  }
  const clean = String(val).replace(/[^\d-]/g, '');
  const isNeg = clean.startsWith('-');
  const digits = clean.replace(/-/g, '');
  const formatted = digits.replace(/\B(?=(\d{3})+(?!\d))/g, '.');
  return isNeg ? `-${formatted}` : formatted;
}

function parseVndInput(val) {
  const digits = String(val || '').replace(/[^\d-]/g, '');
  return digits ? Number(digits) : '';
}

function generateDevHex64Token(seedText) {
  const raw = String(seedText || 'device-passport-2026');
  let hex = '';
  let acc = 0x5a17;
  for (let i = 0; i < 64; i += 1) {
    const ch = raw.charCodeAt(i % raw.length) || 48;
    acc = (acc * 31 + ch + i * 17) & 0xffffffff;
    hex += (acc & 0xf).toString(16);
  }
  return hex;
}

export function LockInspectionModal({
  open,
  device,
  inspection,
  lockBranchLabel = '',
  devMode = 'live',
  onClose,
  onLocked,
}) {
  const { message } = AntApp.useApp();
  const [form] = Form.useForm();
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState(null);
  const [watchedPrice, setWatchedPrice] = useState(null);

  const suggestedBaseCost = useMemo(() => {
    const buyPrice = Number(inspection?.suggested_price || 0);
    const partsCost = Number(inspection?.total_replacement_cost || 0);
    return Math.max(0, Math.round(buyPrice + partsCost));
  }, [inspection?.suggested_price, inspection?.total_replacement_cost]);

  const marketRefPrice = useMemo(() => {
    const val = Number(device?.device_model?.base_market_price || 0);
    return Number.isFinite(val) && val > 0 ? Math.round(val) : null;
  }, [device?.device_model?.base_market_price]);

  const recommendedRetailPrice = useMemo(() => {
    if (marketRefPrice) {
      return marketRefPrice;
    }
    if (suggestedBaseCost > 0) {
      return Math.round(suggestedBaseCost * 1.15);
    }
    return undefined;
  }, [marketRefPrice, suggestedBaseCost]);

  useEffect(() => {
    if (!open) {
      return;
    }
    const timer = window.setTimeout(() => {
      setSubmitError(null);
      form.setFieldsValue({
        final_retail_price: recommendedRetailPrice,
        note: '',
      });
      setWatchedPrice(recommendedRetailPrice ?? null);
    }, 0);
    return () => window.clearTimeout(timer);
  }, [form, open, recommendedRetailPrice]);

  if (!inspection || !device) {
    return null;
  }

  const gradeMeta = OVERALL_GRADE_META[inspection.overall_grade] || {
    label: inspection.overall_grade,
    tagColor: 'default',
    warrantyMonths: null,
  };
  const warrantyMonths =
    inspection.recommended_warranty_months ?? gradeMeta.warrantyMonths ?? null;

  const numericPrice = Number(watchedPrice);
  const validPositivePrice = Number.isFinite(numericPrice) && numericPrice > 0;
  const projectedGrossMargin = validPositivePrice ? numericPrice - suggestedBaseCost : null;

  const handleFinish = async (values) => {
    setSubmitting(true);
    setSubmitError(null);

    const priceNumber = Number(values.final_retail_price);
    const cleanNote = values.note?.trim() ? values.note.trim() : null;

    if (devMode !== 'live') {
      const nowIso = new Date().toISOString();
      const qrToken = generateDevHex64Token(`${device.device_id}-${Date.now()}`);
      const isDirect = device.status === 'WAITING_APPROVAL';
      const simulatedPayload = {
        record_id: inspection.record_id,
        device_id: device.device_id,
        receipt_code: device.receipt_code,
        imei_1: device.imei_1,
        previous_device_status: device.status,
        device_status: 'LOCKED',
        lock_branch: isDirect ? 'DIRECT_WITHOUT_REPLACEMENT' : 'AFTER_REFURBISH',
        overall_score: inspection.overall_score,
        overall_grade: inspection.overall_grade,
        recommended_warranty_months: warrantyMonths,
        total_replacement_cost: inspection.total_replacement_cost,
        suggested_price: inspection.suggested_price,
        final_retail_price: priceNumber.toFixed(2),
        is_locked: true,
        locked_at: nowIso,
        approved_by: 'usr-admin-dev',
        approved_by_name: 'Quản trị viên',
        qr_code: qrToken,
        public_trace_url: `/trace/${qrToken}`,
        note: cleanNote,
        next_step_hint:
          'Đã khóa cố định phiếu kiểm định và cấp mã truy xuất QR cho thiết bị.',
      };
      setSubmitting(false);
      message.success('Đã chốt giá bán lẻ và khóa cố định hồ sơ kiểm định.');
      if (onLocked) {
        await onLocked(simulatedPayload);
      }
      onClose();
      return;
    }

    try {
      const res = await inspectionsApi.lockInspection(inspection.record_id, {
        finalRetailPrice: priceNumber,
        note: cleanNote,
      });
      const payload = res.data;
      message.success(
        humanizeApiMessage(res.message) ||
          'Đã chốt giá bán lẻ và khóa cố định hồ sơ kiểm định.',
      );
      if (onLocked) {
        await onLocked(payload);
      }
      onClose();
    } catch (err) {
      const fieldErrors = mapApiErrorsToFormFields(err.errors);
      if (fieldErrors.length > 0) {
        form.setFields(fieldErrors);
      }
      setSubmitError(
        humanizeApiMessage(err.message) ||
          'Chưa thể khóa hồ sơ kiểm định lúc này. Vui lòng kiểm tra lại điều kiện.',
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Modal
      open={open}
      onCancel={submitting ? undefined : onClose}
      footer={null}
      width={620}
      destroyOnHidden={false}
      title={
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <Lock size={18} color="#0F766E" aria-hidden="true" />
          <span>Chốt giá bán lẻ &amp; Khóa cố định hồ sơ</span>
        </div>
      }
    >
      <div style={{ display: 'flex', flexDirection: 'column', gap: 14, paddingTop: 6 }}>
        <div
          style={{
            border: '1px solid var(--border-hairline)',
            backgroundColor: '#F8FAFC',
            borderRadius: 10,
            padding: 12,
            display: 'flex',
            flexDirection: 'column',
            gap: 8,
          }}
        >
          <div
            style={{
              display: 'flex',
              flexWrap: 'wrap',
              alignItems: 'center',
              justifyContent: 'space-between',
              gap: 8,
            }}
          >
            <div>
              <div style={{ fontWeight: 700, fontSize: 14.5, color: 'var(--text-primary)' }}>
                {device.device_model?.brand} {device.device_model?.model_name} (
                {device.device_model?.storage_capacity})
              </div>
              <div style={{ fontSize: 12.5, color: 'var(--text-secondary)' }}>
                Phiếu <span className="mono-nowrap">{device.receipt_code}</span> · IMEI{' '}
                <span className="mono-nowrap">{device.imei_1}</span>
              </div>
            </div>
            <Tag color={gradeMeta.tagColor} style={{ margin: 0, fontWeight: 600 }}>
              <span className="tabular-nums">
                {gradeMeta.label} · {inspection.overall_score}/100
                {warrantyMonths ? ` · BH ${warrantyMonths} tháng` : ''}
              </span>
            </Tag>
          </div>

          <div
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(155px, 1fr))',
              gap: 8,
              paddingTop: 4,
              borderTop: '1px solid var(--border-hairline)',
              fontSize: 12.5,
            }}
          >
            <div>
              <span style={{ color: 'var(--text-secondary)' }}>Giá thu mua thỏa thuận:</span>
              <div className="tabular-nums" style={{ fontWeight: 600, color: 'var(--text-primary)' }}>
                {formatVnd(inspection.suggested_price)}
              </div>
            </div>
            <div>
              <span style={{ color: 'var(--text-secondary)' }}>Chi phí linh kiện thực tế:</span>
              <div className="tabular-nums" style={{ fontWeight: 600, color: 'var(--text-primary)' }}>
                {formatVnd(inspection.total_replacement_cost)}
              </div>
            </div>
            <div>
              <span style={{ color: 'var(--text-secondary)' }}>Tổng giá vốn ban đầu:</span>
              <div className="tabular-nums" style={{ fontWeight: 700, color: '#0F766E' }}>
                {formatVnd(suggestedBaseCost)}
              </div>
            </div>
          </div>

          {lockBranchLabel ? (
            <div style={{ fontSize: 12.5, color: '#0F766E', fontWeight: 500 }}>
              <ShieldCheck size={14} style={{ marginRight: 5, verticalAlign: 'text-bottom' }} aria-hidden="true" />
              {lockBranchLabel}
            </div>
          ) : null}
        </div>

        <Alert
          type="warning"
          showIcon
          icon={<ShieldAlert size={17} />}
          title="Thao tác khóa cố định không thể hoàn tác"
          description="Sau khi xác nhận, điểm chất lượng, chi tiết kiểm định và giá bán lẻ niêm yết sẽ được niêm phong vĩnh viễn và hệ thống sẽ sinh mã QR truy xuất nguồn gốc cho thiết bị."
        />

        {submitError ? (
          <Alert
            type="error"
            showIcon
            data-testid="lock-modal-error-alert"
            title="Chưa thể khóa hồ sơ kiểm định"
            description={submitError}
          />
        ) : null}

        <Form
          form={form}
          layout="vertical"
          onFinish={handleFinish}
          requiredMark
        >
          <Form.Item
            name="final_retail_price"
            label="Giá bán lẻ niêm yết cuối cùng (VNĐ)"
            rules={[
              { required: true, message: 'Vui lòng nhập giá bán lẻ niêm yết.' },
              {
                validator(_, value) {
                  if (value === undefined || value === null || value === '') {
                    return Promise.resolve();
                  }
                  const num = Number(value);
                  if (!Number.isFinite(num) || num <= 0) {
                    return Promise.reject(new Error('Giá bán lẻ niêm yết phải lớn hơn 0 đồng.'));
                  }
                  if (num > 9999999999) {
                    return Promise.reject(new Error('Giá bán lẻ vượt quá giới hạn tối đa cho phép.'));
                  }
                  return Promise.resolve();
                },
              },
            ]}
            extra={
              <div style={{ display: 'flex', flexDirection: 'column', gap: 6, marginTop: 6 }}>
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                  {marketRefPrice ? (
                    <Button
                      size="small"
                      type="default"
                      onClick={() => {
                        form.setFieldValue('final_retail_price', marketRefPrice);
                        setWatchedPrice(marketRefPrice);
                      }}
                    >
                      Dùng giá tham khảo ({formatVnd(marketRefPrice)})
                    </Button>
                  ) : null}
                  {suggestedBaseCost > 0 ? (
                    <Button
                      size="small"
                      type="default"
                      onClick={() => {
                        const withMargin = Math.round(suggestedBaseCost * 1.15);
                        form.setFieldValue('final_retail_price', withMargin);
                        setWatchedPrice(withMargin);
                      }}
                    >
                      Giá vốn + 15% ({formatVnd(Math.round(suggestedBaseCost * 1.15))})
                    </Button>
                  ) : null}
                </div>

                {projectedGrossMargin !== null ? (
                  <span
                    className="tabular-nums"
                    style={{
                      fontSize: 12.5,
                      color: projectedGrossMargin >= 0 ? '#15803D' : '#B45309',
                      fontWeight: 500,
                    }}
                  >
                    Chênh lệch dự kiến so với giá vốn thu mua &amp; linh kiện:{' '}
                    {projectedGrossMargin >= 0 ? '+' : ''}
                    {formatVnd(projectedGrossMargin)}
                  </span>
                ) : null}
              </div>
            }
          >
            <InputNumber
              id="lock_final_retail_price"
              style={{ width: '100%' }}
              formatter={formatVndInput}
              parser={parseVndInput}
              onChange={(val) => setWatchedPrice(val)}
              placeholder="Ví dụ: 15.990.000"
              disabled={submitting}
            />
          </Form.Item>

          <div style={{ marginBottom: 20 }}>
            <Form.Item
              name="note"
              label="Ghi chú duyệt khóa hồ sơ (không bắt buộc)"
              style={{ marginBottom: 0 }}
            >
              <Input.TextArea
                id="lock_inspection_note"
                rows={2}
                maxLength={1000}
                showCount
                disabled={submitting}
                placeholder="Ví dụ: Đã đối chiếu chất lượng sau thay pin mới, duyệt giá bán lẻ theo khung Hạng B."
              />
            </Form.Item>
          </div>

          <div
            className="decision-actions-row"
            style={{ justifyContent: 'flex-end', marginTop: 8 }}
          >
            <Button
              disabled={submitting}
              onClick={onClose}
              className="app-touch-target"
            >
              Quay lại
            </Button>
            <Button
              type="primary"
              htmlType="submit"
              icon={<Lock size={15} />}
              loading={submitting}
              data-testid="confirm-lock-inspection-btn"
              className="app-touch-target wrap-text-btn"
              style={{ fontWeight: 600 }}
            >
              Xác nhận chốt giá &amp; Khóa hồ sơ
            </Button>
          </div>
        </Form>
      </div>
    </Modal>
  );
}
