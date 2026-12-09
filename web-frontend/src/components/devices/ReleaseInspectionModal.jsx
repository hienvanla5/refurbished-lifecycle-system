import { Alert, App as AntApp, Button, Form, Input, Modal, Typography } from 'antd';
import { Unlock } from 'lucide-react';
import { useEffect, useState } from 'react';

import { devicesApi } from '../../api/devicesApi';
import { formatDateTimeVi, humanizeApiMessage } from '../../constants/deviceMeta';

/**
 * Hộp thoại xác nhận Quản trị viên nhả khóa máy đang kẹt ở bước kiểm định về lại hàng đợi.
 */
export function ReleaseInspectionModal({
  open,
  device,
  holderInfo,
  devMode = 'live',
  onClose,
  onReleased,
}) {
  const { message } = AntApp.useApp();
  const [form] = Form.useForm();
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState(null);

  useEffect(() => {
    if (!open) {
      return undefined;
    }
    const timer = window.setTimeout(() => {
      setErrorMsg(null);
      form.resetFields();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [form, open]);

  if (!device) {
    return null;
  }

  const model = device.device_model || {};
  const deviceLabel = [model.brand, model.model_name, model.storage_capacity]
    .filter(Boolean)
    .join(' ');

  const handleConfirm = async (values) => {
    const trimmedReason = String(values.reason || '').trim();

    if (devMode !== 'live') {
      message.success('Đã nhả khóa kiểm định và đưa thiết bị trở lại hàng đợi (dữ liệu mô phỏng).');
      onReleased?.({
        status: 'PENDING_INSPECTION',
        previous_holder_name: holderInfo?.name || null,
        reason: trimmedReason || null,
        released_at: new Date().toISOString(),
      });
      onClose?.();
      return;
    }

    setSubmitting(true);
    setErrorMsg(null);
    try {
      const res = await devicesApi.releaseInspection(device.device_id, {
        reason: trimmedReason || undefined,
      });
      message.success(
        humanizeApiMessage(res?.message) ||
          'Đã nhả khóa kiểm định và đưa thiết bị trở lại hàng đợi.',
      );
      await onReleased?.(res?.data);
      onClose?.();
    } catch (err) {
      setErrorMsg(
        humanizeApiMessage(err.message) ||
          'Chưa thể nhả khóa kiểm định cho thiết bị này. Vui lòng thử lại.',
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
      width={500}
      destroyOnHidden
      mask={{ closable: !submitting }}
      keyboard={!submitting}
      title={
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, paddingRight: 24 }}>
          <Unlock size={17} color="#B45309" style={{ flexShrink: 0 }} aria-hidden="true" />
          <span style={{ fontWeight: 700, fontSize: 16, color: '#0F172A' }}>
            Nhả khóa kiểm định về hàng đợi
          </span>
        </div>
      }
    >
      <div style={{ display: 'flex', flexDirection: 'column', gap: 14, paddingTop: 4 }}>
        <div
          style={{
            padding: '12px 14px',
            borderRadius: 10,
            backgroundColor: '#F8FAFC',
            border: '1px solid #E2E8F0',
            display: 'flex',
            flexDirection: 'column',
            gap: 4,
          }}
        >
          <div style={{ fontWeight: 700, fontSize: 14.5, color: '#0F172A', overflowWrap: 'anywhere' }}>
            {deviceLabel || 'Thiết bị kiểm định'}
          </div>
          <div
            style={{
              display: 'flex',
              flexWrap: 'wrap',
              gap: '2px 12px',
              fontSize: 12.5,
              color: '#475569',
            }}
          >
            <span>
              Mã phiếu: <strong className="mono-nowrap" style={{ color: '#0F766E' }}>{device.receipt_code}</strong>
            </span>
            <span>
              IMEI: <strong className="mono-nowrap" style={{ color: '#0F172A' }}>{device.imei_1}</strong>
            </span>
          </div>
          {holderInfo?.name ? (
            <div style={{ fontSize: 12.5, color: '#475569', marginTop: 2, overflowWrap: 'anywhere' }}>
              Đang giữ khóa: <strong style={{ color: '#0F172A' }}>{holderInfo.name}</strong>
              {holderInfo.startedAt ? (
                <span className="tabular-nums" style={{ color: '#64748B' }}>
                  {' '}
                  · từ {formatDateTimeVi(holderInfo.startedAt)}
                </span>
              ) : null}
            </div>
          ) : null}
        </div>

        <Typography.Text style={{ fontSize: 13.5, color: '#334155', lineHeight: 1.5 }}>
          Thiết bị sẽ trở về trạng thái <strong>Chờ kiểm định</strong> để kỹ thuật viên khác tiếp
          nhận; bản nháp chưa gửi từ người giữ khóa trước sẽ không còn hiệu lực.
        </Typography.Text>

        {errorMsg ? (
          <Alert
            type="error"
            showIcon
            title={errorMsg}
            closable
            onClose={() => setErrorMsg(null)}
          />
        ) : null}

        <Form form={form} layout="vertical" onFinish={handleConfirm} requiredMark="optional">
          <Form.Item
            name="reason"
            label="Lý do nhả khóa"
            style={{ marginBottom: 24 }}
            rules={[{ max: 500, message: 'Lý do tối đa 500 ký tự.' }]}
          >
            <Input.TextArea
              rows={3}
              maxLength={500}
              showCount
              placeholder="Ví dụ: Kỹ thuật viên phụ trách nghỉ đột xuất, điều phối sang ca khác..."
              data-testid="release-inspection-reason-input"
            />
          </Form.Item>

          <div
            style={{
              display: 'flex',
              flexWrap: 'wrap',
              justifyContent: 'flex-end',
              gap: 8,
            }}
          >
            <Button
              onClick={onClose}
              disabled={submitting}
              className="app-touch-target"
              data-testid="release-inspection-cancel-btn"
            >
              Hủy
            </Button>
            <Button
              type="primary"
              htmlType="submit"
              loading={submitting}
              icon={<Unlock size={15} />}
              className="app-touch-target"
              data-testid="release-inspection-confirm-btn"
              style={{ backgroundColor: '#B45309', borderColor: '#B45309' }}
            >
              Xác nhận nhả khóa
            </Button>
          </div>
        </Form>
      </div>
    </Modal>
  );
}
