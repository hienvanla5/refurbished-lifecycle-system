import { Alert, Button, Form, Input, InputNumber, Modal, Select, Typography } from 'antd';
import { useEffect, useState } from 'react';

import { catalogAuditApi } from '../../api/catalogAuditApi';
import { DEVICE_TYPE_META, formatVnd, humanizeApiMessage } from '../../constants/deviceMeta';

const { Text } = Typography;

const STORAGE_PRESETS = ['64GB', '128GB', '256GB', '512GB', '1TB'];

const DEVICE_TYPE_OPTIONS = Object.entries(DEVICE_TYPE_META).map(([value, meta]) => ({
  value,
  label: meta.label,
}));

function formatCurrencyInput(value) {
  if (value === undefined || value === null || value === '') {
    return '';
  }
  const str = String(value);
  const isNegative = str.startsWith('-');
  const digits = str.replace(/[^0-9]/g, '');
  if (!digits) {
    return isNegative ? '-' : '';
  }
  const grouped = digits.replace(/\B(?=(\d{3})+(?!\d))/g, '.');
  return isNegative ? `-${grouped}` : grouped;
}

function parseCurrencyInput(displayValue) {
  if (displayValue === undefined || displayValue === null) {
    return '';
  }
  const str = String(displayValue).trim();
  const isNegative = str.startsWith('-');
  const digits = str.replace(/[^0-9]/g, '');
  if (!digits) {
    return isNegative ? '-' : '';
  }
  return isNegative ? `-${digits}` : digits;
}

export function DeviceModelFormModal({ open, editingModel, onCancel, onSuccess }) {
  const [form] = Form.useForm();
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState('');

  const isEditMode = Boolean(editingModel);

  useEffect(() => {
    if (!open) {
      return;
    }
    if (editingModel) {
      form.setFieldsValue({
        device_type: editingModel.device_type || 'SMARTPHONE',
        brand: editingModel.brand || '',
        model_name: editingModel.model_name || '',
        storage_capacity: editingModel.storage_capacity || '',
        base_market_price:
          editingModel.base_market_price !== undefined && editingModel.base_market_price !== null
            ? Number(editingModel.base_market_price)
            : 0,
      });
    } else {
      form.resetFields();
      form.setFieldsValue({
        device_type: 'SMARTPHONE',
      });
    }
  }, [open, editingModel, form]);

  const handleClose = () => {
    if (submitting) {
      return;
    }
    setSubmitError('');
    onCancel?.();
  };

  const handleSubmit = async (values) => {
    setSubmitting(true);
    setSubmitError('');
    try {
      const payload = {
        device_type: values.device_type,
        brand: String(values.brand || '').trim(),
        model_name: String(values.model_name || '').trim(),
        storage_capacity: String(values.storage_capacity || '').trim(),
        base_market_price: Number(values.base_market_price).toFixed(2),
      };

      const res = isEditMode
        ? await catalogAuditApi.updateDeviceModel(editingModel.model_id, payload)
        : await catalogAuditApi.createDeviceModel(payload);

      onSuccess?.(res?.data, isEditMode);
    } catch (error) {
      const firstFieldError = error?.errors?.[0]?.message;
      const friendly = humanizeApiMessage(
        firstFieldError || error?.message || 'Không thể lưu thông tin dòng máy.',
      );
      setSubmitError(friendly);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Modal
      open={open}
      onCancel={handleClose}
      title={isEditMode ? 'Chỉnh sửa dòng máy & giá tham chiếu' : 'Thêm dòng máy mới'}
      destroyOnHidden
      width={560}
      footer={null}
      mask={{ closable: !submitting }}
    >
      {submitError ? (
        <Alert
          type="error"
          showIcon
          title={submitError}
          style={{ marginBottom: 16 }}
        />
      ) : null}

      <Form
        form={form}
        layout="vertical"
        requiredMark="optional"
        onFinish={handleSubmit}
        autoComplete="off"
      >
        <div className="catalog-form-grid-2">
          <Form.Item
            name="device_type"
            label="Loại thiết bị"
            rules={[{ required: true, message: 'Vui lòng chọn loại thiết bị.' }]}
          >
            <Select options={DEVICE_TYPE_OPTIONS} placeholder="Chọn loại thiết bị" />
          </Form.Item>

          <Form.Item
            name="brand"
            label="Hãng sản xuất"
            rules={[
              { required: true, whitespace: true, message: 'Vui lòng nhập tên hãng sản xuất.' },
              { max: 50, message: 'Tên hãng tối đa 50 ký tự.' },
            ]}
          >
            <Input placeholder="Ví dụ: Apple, Samsung, Xiaomi" maxLength={50} />
          </Form.Item>
        </div>

        <Form.Item
          name="model_name"
          label="Tên dòng máy"
          rules={[
            { required: true, whitespace: true, message: 'Vui lòng nhập tên dòng máy.' },
            { max: 100, message: 'Tên dòng máy tối đa 100 ký tự.' },
          ]}
        >
          <Input placeholder="Ví dụ: iPhone 16 Pro, Galaxy S24 Ultra" maxLength={100} />
        </Form.Item>

        <Form.Item
          name="storage_capacity"
          label="Dung lượng lưu trữ"
          rules={[
            { required: true, whitespace: true, message: 'Vui lòng nhập dung lượng lưu trữ.' },
            { max: 20, message: 'Dung lượng tối đa 20 ký tự.' },
          ]}
          extra={
            <div className="catalog-preset-row">
              {STORAGE_PRESETS.map((preset) => (
                <button
                  key={preset}
                  type="button"
                  className="catalog-preset-chip"
                  onClick={() => form.setFieldValue('storage_capacity', preset)}
                >
                  {preset}
                </button>
              ))}
            </div>
          }
        >
          <Input placeholder="Ví dụ: 128GB, 256GB, 512GB" maxLength={20} />
        </Form.Item>

        <Form.Item
          name="base_market_price"
          label="Giá tham chiếu thị trường (VNĐ)"
          rules={[
            {
              validator: (_, rawValue) => {
                if (rawValue === undefined || rawValue === null || rawValue === '') {
                  return Promise.reject(new Error('Vui lòng nhập giá tham chiếu thị trường.'));
                }
                const numeric = Number(rawValue);
                if (!Number.isFinite(numeric)) {
                  return Promise.reject(new Error('Giá tham chiếu phải là số hợp lệ.'));
                }
                if (numeric < 0) {
                  return Promise.reject(new Error('Giá tham chiếu thị trường không được âm.'));
                }
                if (numeric > 9999999999) {
                  return Promise.reject(new Error('Giá tham chiếu vượt quá giới hạn cho phép.'));
                }
                return Promise.resolve();
              },
            },
          ]}
          extra={
            isEditMode ? (
              <Text type="secondary" style={{ fontSize: 12.5 }}>
                Giá hiện tại: <strong>{formatVnd(editingModel?.base_market_price)}</strong>. Giá mới
                chỉ áp dụng cho các phiếu kiểm định lập sau thời điểm lưu.
              </Text>
            ) : (
              <Text type="secondary" style={{ fontSize: 12.5 }}>
                Dùng làm mốc tính giá thu mua đề xuất khi hoàn tất kiểm định.
              </Text>
            )
          }
        >
          <InputNumber
            style={{ width: '100%' }}
            placeholder="Ví dụ: 18.500.000"
            formatter={formatCurrencyInput}
            parser={parseCurrencyInput}
            controls={false}
            suffix="₫"
          />
        </Form.Item>

        <div className="catalog-modal-footer">
          <Button onClick={handleClose} disabled={submitting} style={{ minHeight: 40 }}>
            Hủy
          </Button>
          <Button
            type="primary"
            htmlType="submit"
            loading={submitting}
            style={{ minHeight: 40 }}
          >
            {isEditMode ? 'Lưu thay đổi' : 'Thêm dòng máy'}
          </Button>
        </div>
      </Form>
    </Modal>
  );
}
