import {
  Alert,
  App as AntApp,
  Button,
  Divider,
  Form,
  Image,
  Input,
  Modal,
  Radio,
  Select,
  Steps,
  Typography,
} from 'antd';
import { CheckCircle2, ExternalLink, XCircle } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';

import { resolveMediaUrl } from '../../api/client';
import { warrantiesApi } from '../../api/warrantiesApi';
import {
  WARRANTY_TICKET_STATUS_META,
  formatDateTimeVi,
  formatDateVi,
  humanizeApiMessage,
} from '../../constants/deviceMeta';
import { LinkButton } from '../common/LinkButton';

const STEP_INDEX_MAP = {
  RECEIVED: 0,
  DIAGNOSING: 1,
  REPAIRING: 2,
  COMPLETED: 3,
  REJECTED: 3,
};

const NEXT_STATUS_LABELS = {
  DIAGNOSING: 'Chuyển sang kiểm tra lỗi',
  REPAIRING: 'Tiến hành sửa chữa',
  COMPLETED: 'Hoàn tất trả máy',
  REJECTED: 'Từ chối bảo hành',
};

export function WarrantyStatusPill({ status, size = 'md' }) {
  const meta = WARRANTY_TICKET_STATUS_META[status] || {
    label: 'Đang cập nhật',
    bg: '#F1F5F9',
    border: '#CBD5E1',
    text: '#475569',
    dot: '#64748B',
  };
  return (
    <span
      className={`status-pill ${size === 'sm' ? 'status-pill--sm' : ''}`.trim()}
      style={{
        backgroundColor: meta.bg,
        borderColor: meta.border,
        color: meta.text,
      }}
    >
      <span
        className="status-pill-dot"
        style={{ backgroundColor: meta.dot }}
        aria-hidden="true"
      />
      <span>{meta.label}</span>
    </span>
  );
}

function WarrantyTicketUpdateForm({
  ticket,
  allowedNext,
  techOptions,
  readOnlyDemo,
  onClose,
  onUpdated,
}) {
  const { message } = AntApp.useApp();
  const [form] = Form.useForm();
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState(null);
  const [confirmingClose, setConfirmingClose] = useState(false);

  const selectedTargetStatus = Form.useWatch('ticket_status', form);
  const isClosingTarget =
    selectedTargetStatus === 'COMPLETED' || selectedTargetStatus === 'REJECTED';

  useEffect(() => {
    const defaultNext = allowedNext[0] || undefined;
    const timer = window.setTimeout(() => {
      setErrorMsg(null);
      setConfirmingClose(false);
      form.setFieldsValue({
        ticket_status: defaultNext,
        technician_id: ticket.technician_id || undefined,
        resolution_note: ticket.resolution_note || '',
      });
    }, 0);
    return () => window.clearTimeout(timer);
  }, [allowedNext, form, ticket]);

  const executeUpdate = async (values) => {
    if (readOnlyDemo) {
      message.info('Chế độ xem dữ liệu biên không ghi lên máy chủ.');
      return;
    }

    setSubmitting(true);
    setErrorMsg(null);
    try {
      const payload = {
        ticket_status: values.ticket_status,
        technician_id: values.technician_id || undefined,
        resolution_note: values.resolution_note?.trim() || undefined,
      };
      const res = await warrantiesApi.updateTicketStatus(ticket.ticket_id, payload);
      const updated = res?.data;
      message.success(
        humanizeApiMessage(res?.message) || `Đã cập nhật phiếu ${ticket.ticket_code}.`,
      );
      setConfirmingClose(false);
      if (onUpdated) {
        onUpdated(updated);
      }
    } catch (err) {
      setErrorMsg(
        humanizeApiMessage(err.message) || 'Chưa thể cập nhật trạng thái phiếu bảo hành.',
      );
      setConfirmingClose(false);
    } finally {
      setSubmitting(false);
    }
  };

  const handlePrimaryAction = async () => {
    try {
      const values = await form.validateFields();
      if (isClosingTarget && !confirmingClose) {
        setConfirmingClose(true);
        return;
      }
      await executeUpdate(values);
    } catch {
      // AntD Form tự hiển thị lỗi tại trường tương ứng
    }
  };

  return (
    <Form form={form} layout="vertical" requiredMark="optional">
      {errorMsg ? (
        <Alert
          type="error"
          showIcon
          message={errorMsg}
          style={{ marginBottom: 12 }}
          closable
          onClose={() => setErrorMsg(null)}
        />
      ) : null}

      <Form.Item
        name="ticket_status"
        label="Bước xử lý tiếp theo"
        rules={[{ required: true, message: 'Chọn trạng thái cần chuyển.' }]}
      >
        <Radio.Group
          onChange={() => setConfirmingClose(false)}
          style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}
        >
          {allowedNext.map((st) => (
            <Radio.Button key={st} value={st}>
              {NEXT_STATUS_LABELS[st] || st}
            </Radio.Button>
          ))}
        </Radio.Group>
      </Form.Item>

      <Form.Item
        name="technician_id"
        label="Kỹ thuật viên phụ trách"
        rules={[
          {
            validator: (_, val) => {
              if (selectedTargetStatus === 'REPAIRING' && !val && !ticket.technician_id) {
                return Promise.reject(
                  new Error(
                    'Chọn kỹ thuật viên phụ trách trước khi chuyển phiếu sang đang sửa chữa.',
                  ),
                );
              }
              return Promise.resolve();
            },
          },
        ]}
      >
        <Select
          allowClear={!ticket.technician_id || selectedTargetStatus !== 'REPAIRING'}
          placeholder={
            selectedTargetStatus === 'REPAIRING'
              ? 'Chọn kỹ thuật viên phụ trách (bắt buộc khi sửa chữa)'
              : 'Để trống nếu để kỹ thuật viên tự nhận'
          }
          options={techOptions}
        />
      </Form.Item>

      <Form.Item
        name="resolution_note"
        label={
          isClosingTarget
            ? selectedTargetStatus === 'REJECTED'
              ? 'Lý do từ chối bảo hành'
              : 'Kết quả sửa chữa bàn giao'
            : 'Ghi chú chẩn đoán / tiến độ'
        }
        style={{ marginBottom: 20 }}
        validateTrigger={['onBlur', 'onSubmit']}
        rules={[
          {
            validator: (_, val) => {
              const cleaned = String(val || '').trim();
              if (isClosingTarget && cleaned.length < 5) {
                return Promise.reject(
                  new Error('Nhập tối thiểu 5 ký tự mô tả rõ kết quả hoặc lý do.'),
                );
              }
              return Promise.resolve();
            },
          },
        ]}
      >
        <Input.TextArea
          rows={3}
          maxLength={2000}
          showCount
          placeholder={
            selectedTargetStatus === 'REJECTED'
              ? 'Ví dụ: Phát hiện máy vào nước, giấy quỳ đổi đỏ; không thuộc phạm vi bảo hành miễn phí'
              : 'Ví dụ: Đã vệ sinh và thay cụm loa ngoài bảo hành miễn phí, kiểm tra đạt chuẩn'
          }
        />
      </Form.Item>

      {/* Xác nhận 2 bước ngay tại chỗ khi đóng phiếu (không dùng Popconfirm trong Modal) */}
      {confirmingClose ? (
        <div
          style={{
            padding: '12px 14px',
            borderRadius: 10,
            border: `1px solid ${selectedTargetStatus === 'REJECTED' ? '#FECACA' : '#A7F3D0'}`,
            backgroundColor: selectedTargetStatus === 'REJECTED' ? '#FEF2F2' : '#ECFDF5',
            display: 'flex',
            flexWrap: 'wrap',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: 10,
          }}
        >
          <Typography.Text style={{ fontSize: 13, color: '#0F172A' }}>
            Xác nhận đóng phiếu và đưa thiết bị trở về trạng thái <strong>Đã bán lẻ</strong>?
          </Typography.Text>
          <div style={{ display: 'inline-flex', gap: 8 }}>
            <Button
              size="small"
              onClick={() => setConfirmingClose(false)}
              disabled={submitting}
            >
              Quay lại
            </Button>
            <Button
              size="small"
              type="primary"
              danger={selectedTargetStatus === 'REJECTED'}
              loading={submitting}
              onClick={handlePrimaryAction}
            >
              {selectedTargetStatus === 'REJECTED'
                ? 'Xác nhận từ chối & Đóng phiếu'
                : 'Xác nhận hoàn tất & Trả máy'}
            </Button>
          </div>
        </div>
      ) : (
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
          <LinkButton to={`/admin/devices/${ticket.device_id}`} size="small">
            Xem hồ sơ thiết bị
          </LinkButton>
          <div style={{ display: 'inline-flex', gap: 8 }}>
            <Button onClick={onClose}>Đóng cửa sổ</Button>
            <Button
              type="primary"
              danger={selectedTargetStatus === 'REJECTED'}
              loading={submitting}
              onClick={handlePrimaryAction}
            >
              {isClosingTarget ? 'Tiếp tục đóng phiếu' : 'Cập nhật tiến độ'}
            </Button>
          </div>
        </div>
      )}
    </Form>
  );
}

export function WarrantyTicketModal({
  open,
  ticket,
  technicians = [],
  readOnlyDemo = false,
  onClose,
  onUpdated,
}) {
  const allowedNext = useMemo(
    () => (Array.isArray(ticket?.allowed_next_statuses) ? ticket.allowed_next_statuses : []),
    [ticket],
  );
  const isClosed = allowedNext.length === 0;

  const techOptions = useMemo(
    () =>
      technicians.map((t) => ({
        value: t.user_id,
        label: `${t.full_name} (${t.open_ticket_count} phiếu mở)`,
      })),
    [technicians],
  );

  if (!ticket) {
    return null;
  }

  const model = ticket.device_model || {};
  const deviceTitle = [model.brand, model.model_name, model.storage_capacity]
    .filter(Boolean)
    .join(' ');
  const intakeImageSrc = resolveMediaUrl(ticket.intake_image_url);
  const currentStep = STEP_INDEX_MAP[ticket.ticket_status] ?? 0;
  const tracePath = ticket.qr_code ? `/trace/${ticket.qr_code}` : ticket.public_trace_url;

  return (
    <Modal
      open={open}
      onCancel={onClose}
      footer={null}
      width={660}
      destroyOnHidden
      title={
        <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap', paddingRight: 28 }}>
          <span className="mono-nowrap" style={{ fontWeight: 700, fontSize: 16 }}>
            {ticket.ticket_code}
          </span>
          <WarrantyStatusPill status={ticket.ticket_status} size="sm" />
        </div>
      }
    >
      <div style={{ display: 'flex', flexDirection: 'column', gap: 14, paddingTop: 4 }}>
        {/* Tiến trình xử lý 4 bước */}
        <Steps
          size="small"
          current={currentStep}
          status={ticket.ticket_status === 'REJECTED' ? 'error' : undefined}
          items={[
            { title: 'Tiếp nhận' },
            { title: 'Kiểm tra' },
            { title: 'Sửa chữa' },
            {
              title: ticket.ticket_status === 'REJECTED' ? 'Từ chối' : 'Trả máy',
            },
          ]}
        />

        {/* Thông tin thiết bị & sự cố gọn gàng */}
        <div
          style={{
            padding: 14,
            borderRadius: 10,
            backgroundColor: '#F8FAFC',
            border: '1px solid #E2E8F0',
            display: 'flex',
            flexDirection: 'column',
            gap: 8,
          }}
        >
          <div
            style={{
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'flex-start',
              flexWrap: 'wrap',
              gap: 8,
            }}
          >
            <div>
              <div style={{ fontWeight: 700, fontSize: 14.5, color: '#0F172A' }}>{deviceTitle}</div>
              <div style={{ fontSize: 12.5, color: '#475569', marginTop: 2 }}>
                IMEI: <span className="mono-nowrap">{ticket.imei_1}</span> · Hóa đơn:{' '}
                <span className="mono-nowrap">{ticket.invoice_code}</span>
              </div>
            </div>
            <div className="tabular-nums" style={{ fontSize: 12.5, color: '#475569', textAlign: 'right' }}>
              <div>Khách: {ticket.buyer?.full_name || '—'} ({ticket.buyer?.masked_phone_number || '—'})</div>
              <div>
                Hạn BH: {formatDateVi(ticket.warranty_start_date)} – {formatDateVi(ticket.warranty_end_date)}
              </div>
            </div>
          </div>

          <Divider style={{ marginBlock: 6 }} />

          <div style={{ fontSize: 13.5, color: '#0F172A' }}>
            <span style={{ fontWeight: 600, color: '#475569' }}>Mô tả sự cố: </span>
            {ticket.issue_description}
          </div>

          <div
            className="tabular-nums"
            style={{
              display: 'flex',
              flexWrap: 'wrap',
              gap: '4px 16px',
              fontSize: 12.5,
              color: '#64748B',
            }}
          >
            <span>Tiếp nhận: {formatDateTimeVi(ticket.created_at)}</span>
            <span>Người nhận: {ticket.received_by_name || '—'}</span>
            <span>Kỹ thuật viên: {ticket.technician_name || 'Chưa phân công'}</span>
          </div>

          {intakeImageSrc ? (
            <div style={{ marginTop: 4 }}>
              <Image
                src={intakeImageSrc}
                alt="Ảnh hiện trạng tiếp nhận bảo hành"
                width={120}
                height={90}
                style={{ objectFit: 'cover', borderRadius: 8, border: '1px solid #CBD5E1' }}
              />
            </div>
          ) : null}
        </div>

        {/* Nếu phiếu đã đóng -> chỉ hiển thị kết quả cuối và nút điều hướng */}
        {isClosed ? (
          <div
            style={{
              padding: 14,
              borderRadius: 10,
              border: `1px solid ${ticket.ticket_status === 'COMPLETED' ? '#A7F3D0' : '#FECACA'}`,
              backgroundColor: ticket.ticket_status === 'COMPLETED' ? '#ECFDF5' : '#FEF2F2',
            }}
          >
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: 8,
                fontWeight: 700,
                color: ticket.ticket_status === 'COMPLETED' ? '#15803D' : '#B91C1C',
              }}
            >
              {ticket.ticket_status === 'COMPLETED' ? (
                <CheckCircle2 size={17} aria-hidden="true" />
              ) : (
                <XCircle size={17} aria-hidden="true" />
              )}
              <span>
                {ticket.ticket_status === 'COMPLETED'
                  ? 'Kết quả xử lý & bàn giao máy'
                  : 'Lý do từ chối bảo hành'}
              </span>
            </div>
            <div style={{ marginTop: 6, fontSize: 13.5, color: '#0F172A' }}>
              {ticket.resolution_note || 'Không có ghi chú bổ sung.'}
            </div>
            {ticket.closed_at ? (
              <div className="tabular-nums" style={{ marginTop: 6, fontSize: 12, color: '#475569' }}>
                Đóng phiếu lúc: {formatDateTimeVi(ticket.closed_at)}
              </div>
            ) : null}
          </div>
        ) : open ? (
          <WarrantyTicketUpdateForm
            key={ticket.ticket_id}
            ticket={ticket}
            allowedNext={allowedNext}
            techOptions={techOptions}
            readOnlyDemo={readOnlyDemo}
            onClose={onClose}
            onUpdated={onUpdated}
          />
        ) : null}

        {isClosed ? (
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
            <div style={{ display: 'inline-flex', gap: 8, flexWrap: 'wrap' }}>
              <LinkButton to={`/admin/devices/${ticket.device_id}`} size="small">
                Xem hồ sơ thiết bị
              </LinkButton>
              {tracePath ? (
                <Button
                  href={tracePath}
                  target="_blank"
                  rel="noopener noreferrer"
                  size="small"
                  icon={<ExternalLink size={14} />}
                >
                  Xem trên trang QR
                </Button>
              ) : null}
            </div>
            <Button type="primary" onClick={onClose}>
              Đóng
            </Button>
          </div>
        ) : null}
      </div>
    </Modal>
  );
}
