import { Alert, Button, Form, Input, InputNumber, Modal, Switch, Tag, Typography } from 'antd';
import { useEffect, useState } from 'react';

import { catalogAuditApi } from '../../api/catalogAuditApi';
import { humanizeApiMessage } from '../../constants/deviceMeta';

const { Text } = Typography;

export function CriterionEditModal({ open, criterion, onCancel, onSuccess }) {
  const [form] = Form.useForm();
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState('');

  useEffect(() => {
    if (!open || !criterion) {
      return;
    }
    form.setFieldsValue({
      criteria_name: criterion.criteria_name || '',
      pass_standard: criterion.pass_standard || '',
      min_deduction: criterion.min_deduction ?? 0,
      max_deduction: criterion.max_deduction ?? 0,
      is_critical: Boolean(criterion.is_critical),
    });
  }, [open, criterion, form]);

  const handleClose = () => {
    if (submitting) {
      return;
    }
    setSubmitError('');
    onCancel?.();
  };

  const handleSubmit = async (values) => {
    if (!criterion) {
      return;
    }
    setSubmitting(true);
    setSubmitError('');
    try {
      const payload = {
        criteria_name: String(values.criteria_name || '').trim(),
        pass_standard: String(values.pass_standard || '').trim(),
        min_deduction: Number(values.min_deduction),
        max_deduction: Number(values.max_deduction),
        is_critical: Boolean(values.is_critical),
      };
      const res = await catalogAuditApi.updateCriterion(criterion.criteria_id, payload);
      onSuccess?.(res?.data);
    } catch (error) {
      const firstFieldError = error?.errors?.[0]?.message;
      const friendly = humanizeApiMessage(
        firstFieldError || error?.message || 'Không thể cập nhật tiêu chí kiểm định.',
      );
      setSubmitError(friendly);
    } finally {
      setSubmitting(false);
    }
  };

  const orderLabel = criterion ? `Mục #${String(criterion.display_order).padStart(2, '0')}` : '';

  return (
    <Modal
      open={open}
      onCancel={handleClose}
      title={
        criterion ? (
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
            <span>Chỉnh sửa tiêu chí kiểm định</span>
            <Tag color="cyan" style={{ margin: 0 }}>
              {orderLabel} · {criterion.group_name}
            </Tag>
          </div>
        ) : (
          'Chỉnh sửa tiêu chí kiểm định'
        )
      }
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
        <Form.Item
          name="criteria_name"
          label="Tên tiêu chí"
          rules={[
            { required: true, whitespace: true, message: 'Vui lòng nhập tên tiêu chí kiểm định.' },
            { max: 120, message: 'Tên tiêu chí tối đa 120 ký tự.' },
          ]}
        >
          <Input placeholder="Nhập tên hạng mục kiểm tra" maxLength={120} />
        </Form.Item>

        <Form.Item
          name="pass_standard"
          label="Tiêu chuẩn đạt"
          style={{ marginBottom: 24 }}
          rules={[
            { required: true, whitespace: true, message: 'Vui lòng mô tả tiêu chuẩn đạt.' },
            { max: 1000, message: 'Tiêu chuẩn đạt tối đa 1.000 ký tự.' },
          ]}
        >
          <Input.TextArea
            rows={3}
            showCount
            maxLength={1000}
            placeholder="Mô tả rõ điều kiện để kỹ thuật viên đánh giá hạng mục đạt chuẩn"
          />
        </Form.Item>

        <div className="catalog-form-grid-2">
          <Form.Item
            name="min_deduction"
            label="Điểm trừ tối thiểu"
            dependencies={['max_deduction']}
            rules={[
              {
                validator: (_, rawValue) => {
                  if (rawValue === undefined || rawValue === null || rawValue === '') {
                    return Promise.reject(new Error('Nhập điểm trừ tối thiểu.'));
                  }
                  const num = Number(rawValue);
                  if (!Number.isInteger(num)) {
                    return Promise.reject(new Error('Phải là số nguyên.'));
                  }
                  if (num < 0 || num > 100) {
                    return Promise.reject(new Error('Giá trị phải nằm trong khoảng 0 đến 100.'));
                  }
                  return Promise.resolve();
                },
              },
            ]}
          >
            <InputNumber
              style={{ width: '100%' }}
              precision={0}
              placeholder="Ví dụ: 4"
              suffix="điểm"
            />
          </Form.Item>

          <Form.Item
            name="max_deduction"
            label="Điểm trừ tối đa"
            dependencies={['min_deduction']}
            rules={[
              {
                validator: (_, rawValue) => {
                  if (rawValue === undefined || rawValue === null || rawValue === '') {
                    return Promise.reject(new Error('Nhập điểm trừ tối đa.'));
                  }
                  const num = Number(rawValue);
                  if (!Number.isInteger(num)) {
                    return Promise.reject(new Error('Phải là số nguyên.'));
                  }
                  if (num < 0 || num > 100) {
                    return Promise.reject(new Error('Giá trị phải nằm trong khoảng 0 đến 100.'));
                  }
                  const minVal = form.getFieldValue('min_deduction');
                  if (
                    minVal !== undefined &&
                    minVal !== null &&
                    minVal !== '' &&
                    Number.isFinite(Number(minVal)) &&
                    num < Number(minVal)
                  ) {
                    return Promise.reject(
                      new Error('Điểm trừ tối đa phải lớn hơn hoặc bằng điểm trừ tối thiểu.'),
                    );
                  }
                  return Promise.resolve();
                },
              },
            ]}
          >
            <InputNumber
              style={{ width: '100%' }}
              precision={0}
              placeholder="Ví dụ: 10"
              suffix="điểm"
            />
          </Form.Item>
        </div>

        <Form.Item
          name="is_critical"
          label="Mục điểm liệt"
          valuePropName="checked"
          extra={
            <Text type="secondary" style={{ fontSize: 12.5 }}>
              Khi bật, máy bị đánh giá cần thay linh kiện ở mục này sẽ không đạt chuẩn thu mua.
            </Text>
          }
        >
          <Switch checkedChildren="Điểm liệt" unCheckedChildren="Tiêu chuẩn" />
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
            Lưu cấu hình
          </Button>
        </div>
      </Form>
    </Modal>
  );
}
