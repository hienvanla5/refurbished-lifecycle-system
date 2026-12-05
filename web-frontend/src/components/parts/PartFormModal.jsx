import {
  Alert,
  App as AntApp,
  Button,
  Form,
  Input,
  InputNumber,
  Modal,
  Segmented,
  Select,
  Tag,
} from 'antd';
import { useEffect, useMemo, useState } from 'react';

import { partsApi } from '../../api/partsApi';
import {
  PART_CATEGORY_META,
  PART_CATEGORY_ORDER,
  formatVnd,
  humanizeApiMessage,
  mapApiErrorsToFormFields,
} from '../../constants/deviceMeta';

const EDIT_MODE_OPTIONS = [
  { label: 'Nhập / Xuất điều chỉnh kho (+/-)', value: 'delta' },
  { label: 'Sửa thông tin & đơn giá', value: 'info' },
];

const STOCK_DELTA_PRESETS = [5, 10, 20, -1];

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

export function PartFormModal({
  open,
  editingPart = null,
  deviceModels = [],
  devMode = 'live',
  onClose,
  onSaved,
}) {
  const { message } = AntApp.useApp();
  const [form] = Form.useForm();

  const isEdit = Boolean(editingPart);
  const [editTab, setEditTab] = useState('delta');
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState(null);
  const [watchedDelta, setWatchedDelta] = useState(0);

  const modelOptions = useMemo(
    () =>
      deviceModels.map((model) => ({
        value: model.model_id,
        label: `${model.brand} ${model.model_name} (${model.storage_capacity})`,
      })),
    [deviceModels],
  );

  const categoryOptions = useMemo(
    () =>
      PART_CATEGORY_ORDER.map((catCode) => ({
        value: catCode,
        label: PART_CATEGORY_META[catCode]?.label || catCode,
      })),
    [],
  );

  useEffect(() => {
    if (!open) {
      return;
    }
    const timer = window.setTimeout(() => {
      setSubmitError(null);
      if (editingPart) {
        setEditTab('delta');
        setWatchedDelta(5);
        form.setFieldsValue({
          part_code: editingPart.part_code,
          part_name: editingPart.part_name,
          category: editingPart.category,
          unit_price: Number(editingPart.unit_price),
          stock_quantity: editingPart.stock_quantity,
          min_stock_threshold: editingPart.min_stock_threshold,
          stock_delta: 5,
          compatible_model_ids: [],
        });
      } else {
        setWatchedDelta(0);
        form.resetFields();
        form.setFieldsValue({
          category: 'PIN',
          stock_quantity: 5,
          min_stock_threshold: 5,
          compatible_model_ids: [],
        });
      }
    }, 0);
    return () => window.clearTimeout(timer);
  }, [editingPart, form, open]);

  const currentStock = Number(editingPart?.stock_quantity ?? 0);
  const projectedStock = currentStock + Number(watchedDelta || 0);

  const handleApplyPreset = (delta) => {
    setWatchedDelta(delta);
    form.setFieldValue('stock_delta', delta);
  };

  const handleFinish = async (values) => {
    setSubmitting(true);
    setSubmitError(null);

    try {
      if (devMode !== 'live') {
        const simulated = isEdit
          ? {
              ...editingPart,
              ...(editTab === 'delta'
                ? {
                    stock_quantity: Math.max(0, currentStock + Number(values.stock_delta || 0)),
                  }
                : {
                    part_code: String(values.part_code).trim().toUpperCase(),
                    part_name: String(values.part_name).trim(),
                    category: String(values.category).trim().toUpperCase(),
                    unit_price: String(Number(values.unit_price || 0).toFixed(2)),
                    min_stock_threshold: Number(values.min_stock_threshold ?? 5),
                    stock_quantity: Number(values.stock_quantity ?? currentStock),
                  }),
            }
          : {
              part_id: `part-dev-${Date.now()}`,
              part_code: String(values.part_code).trim().toUpperCase(),
              part_name: String(values.part_name).trim(),
              category: String(values.category).trim().toUpperCase(),
              unit_price: String(Number(values.unit_price || 0).toFixed(2)),
              stock_quantity: Number(values.stock_quantity ?? 0),
              min_stock_threshold: Number(values.min_stock_threshold ?? 5),
              compatibilities: [],
            };
        message.success(
          isEdit ? 'Đã mô phỏng cập nhật linh kiện trong chế độ xem thử.' : 'Đã mô phỏng thêm linh kiện mới.',
        );
        if (onSaved) {
          await onSaved(simulated);
        }
        onClose();
        return;
      }

      if (!isEdit) {
        const compatIds = Array.isArray(values.compatible_model_ids)
          ? values.compatible_model_ids
          : [];
        const payload = {
          part_code: String(values.part_code).trim().toUpperCase(),
          part_name: String(values.part_name).trim(),
          category: String(values.category).trim().toUpperCase(),
          unit_price: Number(values.unit_price),
          stock_quantity: Number(values.stock_quantity ?? 0),
          min_stock_threshold: Number(values.min_stock_threshold ?? 5),
          ...(compatIds.length > 0
            ? { compatibilities: compatIds.map((id) => ({ model_id: id })) }
            : {}),
        };
        const res = await partsApi.createPart(payload);
        message.success('Đã thêm linh kiện mới vào kho.');
        if (onSaved) {
          await onSaved(res.data);
        }
        onClose();
        return;
      }

      let patchPayload = {};
      if (editTab === 'delta') {
        const delta = Number(values.stock_delta);
        if (!Number.isInteger(delta) || delta === 0) {
          setSubmitError('Vui lòng nhập số lượng tăng hoặc giảm khác 0.');
          setSubmitting(false);
          return;
        }
        patchPayload = { stock_delta: delta };
      } else {
        const nextCode = String(values.part_code).trim().toUpperCase();
        const nextName = String(values.part_name).trim();
        const nextCategory = String(values.category).trim().toUpperCase();
        const nextPrice = Number(values.unit_price);
        const nextThreshold = Number(values.min_stock_threshold);
        const nextStock = Number(values.stock_quantity);

        if (nextCode !== editingPart.part_code) patchPayload.part_code = nextCode;
        if (nextName !== editingPart.part_name) patchPayload.part_name = nextName;
        if (nextCategory !== editingPart.category) patchPayload.category = nextCategory;
        if (nextPrice !== Number(editingPart.unit_price)) patchPayload.unit_price = nextPrice;
        if (nextThreshold !== editingPart.min_stock_threshold) {
          patchPayload.min_stock_threshold = nextThreshold;
        }
        if (nextStock !== editingPart.stock_quantity) {
          patchPayload.stock_quantity = nextStock;
        }

        if (Object.keys(patchPayload).length === 0) {
          setSubmitError('Chưa có thay đổi nào so với thông tin hiện tại.');
          setSubmitting(false);
          return;
        }
      }

      const res = await partsApi.updatePart(editingPart.part_id, patchPayload);
      message.success('Đã cập nhật thông tin linh kiện thành công.');
      if (onSaved) {
        await onSaved(res.data);
      }
      onClose();
    } catch (err) {
      const mapped = mapApiErrorsToFormFields(err.errors);
      if (mapped.length > 0) {
        form.setFields(mapped);
      }
      setSubmitError(
        humanizeApiMessage(err.message) ||
          'Chưa thể lưu thông tin linh kiện. Vui lòng kiểm tra lại dữ liệu.',
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Modal
      open={open}
      onCancel={() => {
        if (!submitting) {
          onClose();
        }
      }}
      title={
        isEdit
          ? `Cập nhật linh kiện — ${editingPart.part_code}`
          : 'Thêm linh kiện mới vào kho'
      }
      footer={null}
      width={620}
      style={{ maxWidth: 'calc(100vw - 24px)' }}
      destroyOnHidden
    >
      <div style={{ display: 'flex', flexDirection: 'column', gap: 14, paddingTop: 4 }}>
        {isEdit ? (
          <div className="intake-segmented-wrap">
            <Segmented
              block
              value={editTab}
              onChange={(next) => {
                setSubmitError(null);
                setEditTab(next);
              }}
              options={EDIT_MODE_OPTIONS}
            />
          </div>
        ) : null}

        {submitError ? (
          <Alert type="error" showIcon title={submitError} />
        ) : null}

        <Form
          form={form}
          layout="vertical"
          onFinish={handleFinish}
          requiredMark={true}
        >
          {isEdit && editTab === 'delta' ? (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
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
                  gap: 8,
                }}
              >
                <div style={{ minWidth: 0, flex: '1 1 200px' }}>
                  <div style={{ fontWeight: 600, fontSize: 14, overflowWrap: 'anywhere' }}>
                    {editingPart.part_name}
                  </div>
                  <div style={{ fontSize: 12.5, color: 'var(--text-secondary)', marginTop: 2 }}>
                    Đơn giá hiện tại:{' '}
                    <strong className="tabular-nums">{formatVnd(editingPart.unit_price)}</strong>
                  </div>
                </div>
                <Tag color="cyan" style={{ margin: 0, whiteSpace: 'nowrap' }}>
                  <span className="tabular-nums">Tồn hiện tại: {currentStock}</span>
                </Tag>
              </div>

              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, alignItems: 'center' }}>
                <span style={{ fontSize: 13, color: 'var(--text-secondary)' }}>Chọn nhanh:</span>
                {STOCK_DELTA_PRESETS.map((delta) => (
                  <Button
                    key={delta}
                    size="small"
                    type={watchedDelta === delta ? 'primary' : 'default'}
                    onClick={() => handleApplyPreset(delta)}
                    className="tabular-nums"
                  >
                    {delta > 0 ? `+${delta}` : delta}
                  </Button>
                ))}
              </div>

              <Form.Item
                name="stock_delta"
                label="Số lượng điều chỉnh (+ nhập thêm / - giảm bớt)"
                rules={[
                  { required: true, message: 'Vui lòng nhập số lượng cần điều chỉnh' },
                  {
                    validator: (_, val) => {
                      if (val === undefined || val === null || val === '') {
                        return Promise.resolve();
                      }
                      const num = Number(val);
                      if (!Number.isInteger(num) || num === 0) {
                        return Promise.reject(new Error('Vui lòng nhập số nguyên khác 0'));
                      }
                      if (currentStock + num < 0) {
                        return Promise.reject(
                          new Error(`Số lượng sau điều chỉnh không được âm (hiện còn ${currentStock})`),
                        );
                      }
                      return Promise.resolve();
                    },
                  },
                ]}
                extra={
                  <span className="tabular-nums">
                    Dự kiến sau lưu:{' '}
                    <strong
                      style={{ color: projectedStock < 0 ? '#DC2626' : '#0F766E' }}
                    >
                      {currentStock} → {projectedStock}
                    </strong>{' '}
                    (ngưỡng cảnh báo: {editingPart.min_stock_threshold})
                  </span>
                }
              >
                <InputNumber
                  style={{ width: '100%' }}
                  step={1}
                  precision={0}
                  onChange={(val) => setWatchedDelta(Number(val || 0))}
                  placeholder="Ví dụ: 10 để nhập thêm 10 chiếc"
                />
              </Form.Item>
            </div>
          ) : (
            <>
              <div className="intake-two-col">
                <Form.Item
                  name="part_code"
                  label="Mã linh kiện"
                  rules={[
                    { required: true, message: 'Vui lòng nhập mã linh kiện' },
                    { max: 40, message: 'Mã linh kiện tối đa 40 ký tự' },
                  ]}
                  extra="Hệ thống tự chuyển chữ in hoa khi lưu."
                >
                  <Input
                    maxLength={40}
                    placeholder="Ví dụ: BAT-IP14P-OEM-02"
                    className="mono-code"
                  />
                </Form.Item>

                <Form.Item
                  name="category"
                  label="Nhóm linh kiện"
                  rules={[{ required: true, message: 'Vui lòng chọn nhóm linh kiện' }]}
                >
                  <Select
                    options={categoryOptions}
                    placeholder="Chọn nhóm linh kiện"
                  />
                </Form.Item>
              </div>

              <Form.Item
                name="part_name"
                label="Tên linh kiện"
                rules={[
                  { required: true, message: 'Vui lòng nhập tên linh kiện' },
                  { max: 150, message: 'Tên linh kiện tối đa 150 ký tự' },
                ]}
              >
                <Input
                  maxLength={150}
                  placeholder="Ví dụ: Pin iPhone 14 Pro Chính hãng (3200mAh)"
                />
              </Form.Item>

              <div className="parts-three-col">
                <Form.Item
                  name="unit_price"
                  label="Đơn giá (VNĐ)"
                  rules={[
                    { required: true, message: 'Vui lòng nhập đơn giá' },
                    {
                      validator: (_, val) => {
                        if (val === undefined || val === null || val === '') {
                          return Promise.resolve();
                        }
                        if (Number(val) < 0) {
                          return Promise.reject(new Error('Đơn giá không được nhỏ hơn 0'));
                        }
                        return Promise.resolve();
                      },
                    },
                  ]}
                >
                  <InputNumber
                    style={{ width: '100%' }}
                    step={50000}
                    formatter={formatVndInput}
                    parser={parseVndInput}
                    placeholder="1.250.000"
                  />
                </Form.Item>

                <Form.Item
                  name="stock_quantity"
                  label="Số lượng tồn"
                  rules={[
                    { required: true, message: 'Vui lòng nhập số lượng tồn' },
                    {
                      validator: (_, val) => {
                        if (val !== undefined && val !== null && Number(val) < 0) {
                          return Promise.reject(new Error('Tồn kho phải từ 0 trở lên'));
                        }
                        return Promise.resolve();
                      },
                    },
                  ]}
                >
                  <InputNumber style={{ width: '100%' }} min={0} precision={0} step={1} />
                </Form.Item>

                <Form.Item
                  name="min_stock_threshold"
                  label="Ngưỡng cảnh báo"
                  rules={[
                    { required: true, message: 'Vui lòng nhập ngưỡng cảnh báo' },
                    {
                      validator: (_, val) => {
                        if (val !== undefined && val !== null && Number(val) < 0) {
                          return Promise.reject(new Error('Ngưỡng phải từ 0 trở lên'));
                        }
                        return Promise.resolve();
                      },
                    },
                  ]}
                >
                  <InputNumber style={{ width: '100%' }} min={0} precision={0} step={1} />
                </Form.Item>
              </div>

              {!isEdit ? (
                <Form.Item
                  name="compatible_model_ids"
                  label="Gán dòng máy tương thích ban đầu (không bắt buộc)"
                  extra="Có thể chọn nhiều dòng máy ngay lúc tạo hoặc bổ sung sau ở nút Gán máy."
                >
                  <Select
                    mode="multiple"
                    allowClear
                    showSearch
                    optionFilterProp="label"
                    maxTagCount="responsive"
                    options={modelOptions}
                    placeholder="Chọn một hoặc nhiều dòng máy tương thích..."
                  />
                </Form.Item>
              ) : null}
            </>
          )}

          <div
            style={{
              display: 'flex',
              flexWrap: 'wrap',
              justifyContent: 'flex-end',
              gap: 10,
              marginTop: 8,
            }}
          >
            <Button disabled={submitting} onClick={onClose} className="app-touch-target">
              Hủy
            </Button>
            <Button
              type="primary"
              htmlType="submit"
              loading={submitting}
              className="app-touch-target"
              style={{ fontWeight: 600 }}
            >
              {isEdit
                ? editTab === 'delta'
                  ? 'Xác nhận điều chỉnh tồn'
                  : 'Lưu thông tin linh kiện'
                : 'Tạo linh kiện mới'}
            </Button>
          </div>
        </Form>
      </div>
    </Modal>
  );
}
