import { Alert, App as AntApp, Button, Checkbox, Form, Input, Modal, Select, Switch } from 'antd';
import { KeyRound, ShieldAlert } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';

import { usersApi } from '../../api/usersApi';
import {
  formatDateTimeVi,
  humanizeApiMessage,
  mapApiErrorsToFormFields,
} from '../../constants/deviceMeta';
import { ROLE_META } from '../../constants/navigation';

const USERNAME_REGEX = /^[A-Za-z0-9._-]{3,50}$/;
const MIN_PASSWORD_LENGTH = 8;
const MAX_PASSWORD_BYTES = 72;

const ROLE_PLATFORM_HINTS = {
  ADMIN: 'Web quản trị — toàn quyền vận hành, kho và nhân sự',
  SALESPERSON: 'Web quản trị — tiếp nhận máy, bán lẻ và bảo hành',
  TECHNICIAN: 'Ứng dụng Android — kiểm định 25 hạng mục và sửa chữa',
};

function getUtf8ByteLength(value) {
  if (!value) {
    return 0;
  }
  return new TextEncoder().encode(String(value)).length;
}

export function UserFormModal({
  open,
  editingUser = null,
  currentUserId = null,
  canAssignAdminRole = false,
  devMode = 'live',
  onClose,
  onSaved,
}) {
  const { message } = AntApp.useApp();
  const [form] = Form.useForm();
  const watchedRole = Form.useWatch('role', form);

  const isEdit = Boolean(editingUser);
  const isEditingSelf = Boolean(isEdit && currentUserId && editingUser?.user_id === currentUserId);

  const [showPasswordReset, setShowPasswordReset] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState(null);

  const roleOptions = useMemo(() => {
    const allowedRoleKeys =
      canAssignAdminRole || (isEditingSelf && editingUser?.role === 'ADMIN')
        ? ['SALESPERSON', 'TECHNICIAN', 'ADMIN']
        : ['SALESPERSON', 'TECHNICIAN'];
    return allowedRoleKeys.map((roleKey) => ({
      value: roleKey,
      label: ROLE_META[roleKey]?.label || roleKey,
      hint: ROLE_PLATFORM_HINTS[roleKey] || '',
    }));
  }, [canAssignAdminRole, editingUser?.role, isEditingSelf]);

  const showAdminDelegationNotice = Boolean(
    canAssignAdminRole &&
      !isEditingSelf &&
      watchedRole === 'ADMIN' &&
      (!isEdit || editingUser?.role !== 'ADMIN'),
  );

  useEffect(() => {
    if (!open) {
      return undefined;
    }
    const timer = window.setTimeout(() => {
      setSubmitError(null);
      setShowPasswordReset(false);
      if (editingUser) {
        form.resetFields();
        form.setFieldsValue({
          full_name: editingUser.full_name,
          role: editingUser.role,
          new_password: '',
          confirm_password: '',
        });
      } else {
        form.resetFields();
        form.setFieldsValue({
          role: 'SALESPERSON',
          is_active: true,
        });
      }
    }, 0);
    return () => window.clearTimeout(timer);
  }, [editingUser, form, open]);

  const handleFinish = async (values) => {
    setSubmitting(true);
    setSubmitError(null);

    try {
      if (devMode !== 'live') {
        const simulated = isEdit
          ? {
              ...editingUser,
              full_name: String(values.full_name).trim(),
              role: isEditingSelf ? editingUser.role : values.role,
            }
          : {
              user_id: `usr-dev-${Date.now()}`,
              username: String(values.username).trim(),
              full_name: String(values.full_name).trim(),
              role: values.role,
              is_active: Boolean(values.is_active),
              is_root_admin: false,
              created_at: new Date().toISOString(),
            };
        message.success(
          isEdit
            ? 'Đã mô phỏng cập nhật tài khoản trong chế độ xem thử.'
            : 'Đã mô phỏng tạo tài khoản nhân sự mới.',
        );
        if (onSaved) {
          await onSaved(simulated);
        }
        onClose();
        return;
      }

      if (!isEdit) {
        const payload = {
          username: String(values.username).trim(),
          full_name: String(values.full_name).trim(),
          password: String(values.password),
          role: values.role,
          is_active: Boolean(values.is_active),
        };
        const res = await usersApi.createUser(payload);
        message.success(`Đã tạo tài khoản cho ${res.data.full_name}.`);
        if (onSaved) {
          await onSaved(res.data);
        }
        onClose();
        return;
      }

      const patchPayload = {};
      const nextFullName = String(values.full_name).trim();
      if (nextFullName !== editingUser.full_name) {
        patchPayload.full_name = nextFullName;
      }
      if (!isEditingSelf && values.role && values.role !== editingUser.role) {
        patchPayload.role = values.role;
      }
      if (showPasswordReset && values.new_password) {
        patchPayload.new_password = String(values.new_password);
      }

      if (Object.keys(patchPayload).length === 0) {
        setSubmitError('Chưa có thay đổi nào so với thông tin hiện tại.');
        setSubmitting(false);
        return;
      }

      const res = await usersApi.updateUser(editingUser.user_id, patchPayload);
      message.success(
        patchPayload.new_password
          ? `Đã cập nhật thông tin và đặt lại mật khẩu cho ${res.data.full_name}.`
          : `Đã lưu thay đổi tài khoản ${res.data.full_name}.`,
      );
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
          'Chưa thể lưu tài khoản nhân sự. Vui lòng kiểm tra lại thông tin đã nhập.',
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
      title={isEdit ? 'Chỉnh sửa tài khoản nhân sự' : 'Thêm tài khoản nhân sự mới'}
      footer={null}
      width={560}
      style={{ maxWidth: 'calc(100vw - 24px)' }}
      destroyOnHidden
    >
      <div style={{ display: 'flex', flexDirection: 'column', gap: 14, paddingTop: 4 }}>
        {isEdit && editingUser ? (
          <div
            style={{
              border: '1px solid var(--border-hairline)',
              backgroundColor: 'var(--surface-subtle)',
              borderRadius: 10,
              padding: '10px 14px',
              display: 'flex',
              flexWrap: 'wrap',
              alignItems: 'center',
              justifyContent: 'space-between',
              gap: 8,
            }}
          >
            <div style={{ minWidth: 0, flex: '1 1 200px' }}>
              <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>Tên đăng nhập</div>
              <div
                className="mono-code"
                style={{ fontWeight: 700, fontSize: 14, color: 'var(--text-primary)' }}
              >
                @{editingUser.username}
              </div>
            </div>
            <div style={{ textAlign: 'right' }}>
              <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>Ngày tạo</div>
              <div className="tabular-nums" style={{ fontSize: 13, color: 'var(--text-secondary)' }}>
                {formatDateTimeVi(editingUser.created_at)}
              </div>
            </div>
          </div>
        ) : null}

        {submitError ? <Alert type="error" showIcon title={submitError} /> : null}

        <Form
          form={form}
          layout="vertical"
          onFinish={handleFinish}
          validateTrigger={['onBlur', 'onSubmit']}
          requiredMark={true}
        >
          {!isEdit ? (
            <Form.Item
              name="username"
              label="Tên đăng nhập"
              rules={[
                { required: true, message: 'Vui lòng nhập tên đăng nhập' },
                {
                  validator: (_, value) => {
                    if (!value) {
                      return Promise.resolve();
                    }
                    const cleaned = String(value).trim();
                    if (!USERNAME_REGEX.test(cleaned)) {
                      return Promise.reject(
                        new Error(
                          'Dùng 3–50 ký tự gồm chữ không dấu, số, dấu chấm, gạch dưới hoặc gạch ngang',
                        ),
                      );
                    }
                    return Promise.resolve();
                  },
                },
              ]}
              extra="Dùng chữ không dấu, số và ký tự '.', '_', '-' (không có khoảng trắng)."
            >
              <Input
                maxLength={50}
                autoComplete="off"
                placeholder="Ví dụ: sales_linh"
                className="mono-code"
              />
            </Form.Item>
          ) : null}

          <Form.Item
            name="full_name"
            label="Họ và tên nhân sự"
            rules={[
              { required: true, message: 'Vui lòng nhập họ và tên nhân sự' },
              {
                validator: (_, value) => {
                  if (!value) {
                    return Promise.resolve();
                  }
                  const cleaned = String(value).trim();
                  if (cleaned.length < 2) {
                    return Promise.reject(new Error('Họ và tên cần tối thiểu 2 ký tự'));
                  }
                  return Promise.resolve();
                },
              },
            ]}
          >
            <Input
              maxLength={100}
              autoComplete="name"
              placeholder="Ví dụ: Nguyễn Thùy Linh"
            />
          </Form.Item>

          <Form.Item
            name="role"
            label="Vai trò làm việc"
            rules={[{ required: true, message: 'Vui lòng chọn vai trò cho nhân sự' }]}
            extra={
              isEditingSelf ? (
                <span
                  style={{
                    display: 'inline-flex',
                    alignItems: 'center',
                    gap: 6,
                    color: '#9A3412',
                  }}
                >
                  <ShieldAlert size={13} aria-hidden="true" />
                  Không thể tự đổi vai trò của tài khoản đang đăng nhập.
                </span>
              ) : !canAssignAdminRole ? (
                'Chỉ Quản trị gốc mới có quyền cấp hoặc điều chỉnh vai trò Quản trị viên.'
              ) : (
                'Kỹ thuật viên đăng nhập ứng dụng Android; hai vai trò còn lại thao tác trên Web.'
              )
            }
          >
            <Select
              disabled={isEditingSelf}
              placeholder="Chọn vai trò công việc"
              options={roleOptions}
              optionRender={(option) => (
                <div style={{ paddingBlock: 2 }}>
                  <div style={{ fontWeight: 600, color: 'var(--text-primary)' }}>
                    {option.data.label}
                  </div>
                  <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
                    {option.data.hint}
                  </div>
                </div>
              )}
            />
          </Form.Item>

          {showAdminDelegationNotice ? (
            <Alert
              type="warning"
              showIcon
              style={{ marginBottom: 16 }}
              title="Quản trị viên được ủy quyền sẽ quản lý được Kinh doanh và Kỹ thuật viên, nhưng không thể sửa hay khóa Quản trị viên khác."
            />
          ) : null}

          {!isEdit ? (
            <>
              <div className="intake-two-col">
                <Form.Item
                  name="password"
                  label="Mật khẩu khởi tạo"
                  validateTrigger={['onChange', 'onBlur', 'onSubmit']}
                  rules={[
                    { required: true, message: 'Vui lòng nhập mật khẩu khởi tạo' },
                    {
                      validator: (_, value) => {
                        if (!value) {
                          return Promise.resolve();
                        }
                        if (!String(value).trim()) {
                          return Promise.reject(
                            new Error('Mật khẩu không được chỉ gồm khoảng trắng'),
                          );
                        }
                        if (String(value).length < MIN_PASSWORD_LENGTH) {
                          return Promise.reject(
                            new Error(`Mật khẩu cần tối thiểu ${MIN_PASSWORD_LENGTH} ký tự`),
                          );
                        }
                        if (getUtf8ByteLength(value) > MAX_PASSWORD_BYTES) {
                          return Promise.reject(new Error('Mật khẩu tối đa 72 ký tự chuẩn'));
                        }
                        return Promise.resolve();
                      },
                    },
                  ]}
                  extra="Tối thiểu 8 ký tự."
                >
                  <Input.Password
                    maxLength={72}
                    autoComplete="new-password"
                    placeholder="Nhập mật khẩu từ 8 ký tự"
                  />
                </Form.Item>

                <Form.Item
                  name="confirm_password"
                  label="Nhập lại mật khẩu"
                  dependencies={['password']}
                  validateTrigger={['onChange', 'onBlur', 'onSubmit']}
                  rules={[
                    { required: true, message: 'Vui lòng nhập lại mật khẩu' },
                    ({ getFieldValue }) => ({
                      validator(_, value) {
                        if (!value || getFieldValue('password') === value) {
                          return Promise.resolve();
                        }
                        return Promise.reject(new Error('Mật khẩu nhập lại chưa khớp'));
                      },
                    }),
                  ]}
                >
                  <Input.Password
                    maxLength={72}
                    autoComplete="new-password"
                    placeholder="Nhập lại để xác nhận"
                  />
                </Form.Item>
              </div>

              <Form.Item
                name="is_active"
                label="Trạng thái kích hoạt"
                valuePropName="checked"
                style={{ marginBottom: 16 }}
              >
                <Switch checkedChildren="Đang hoạt động" unCheckedChildren="Tạm khóa" />
              </Form.Item>
            </>
          ) : (
            <div
              style={{
                border: '1px solid var(--border-hairline)',
                borderRadius: 10,
                padding: '12px 14px',
                backgroundColor: showPasswordReset ? '#FFFFFF' : 'var(--surface-subtle)',
                marginBottom: 16,
              }}
            >
              <Checkbox
                checked={showPasswordReset}
                onChange={(e) => {
                  const checked = e.target.checked;
                  setShowPasswordReset(checked);
                  if (!checked) {
                    form.setFieldsValue({ new_password: '', confirm_password: '' });
                  }
                }}
              >
                <span
                  style={{
                    display: 'inline-flex',
                    alignItems: 'center',
                    gap: 6,
                    fontWeight: 600,
                    color: 'var(--text-primary)',
                  }}
                >
                  <KeyRound size={14} aria-hidden="true" />
                  Đặt lại mật khẩu mới cho tài khoản này
                </span>
              </Checkbox>

              {showPasswordReset ? (
                <div className="intake-two-col" style={{ marginTop: 12 }}>
                  <Form.Item
                    name="new_password"
                    label="Mật khẩu mới"
                    validateTrigger={['onChange', 'onBlur', 'onSubmit']}
                    rules={[
                      { required: true, message: 'Vui lòng nhập mật khẩu mới' },
                      {
                        validator: (_, value) => {
                          if (!value) {
                            return Promise.resolve();
                          }
                          if (!String(value).trim()) {
                            return Promise.reject(
                              new Error('Mật khẩu không được chỉ gồm khoảng trắng'),
                            );
                          }
                          if (String(value).length < MIN_PASSWORD_LENGTH) {
                            return Promise.reject(
                              new Error(`Mật khẩu cần tối thiểu ${MIN_PASSWORD_LENGTH} ký tự`),
                            );
                          }
                          if (getUtf8ByteLength(value) > MAX_PASSWORD_BYTES) {
                            return Promise.reject(new Error('Mật khẩu tối đa 72 ký tự chuẩn'));
                          }
                          return Promise.resolve();
                        },
                      },
                    ]}
                    style={{ marginBottom: 0 }}
                  >
                    <Input.Password
                      maxLength={72}
                      autoComplete="new-password"
                      placeholder="Nhập mật khẩu mới (>= 8 ký tự)"
                    />
                  </Form.Item>

                  <Form.Item
                    name="confirm_password"
                    label="Xác nhận mật khẩu mới"
                    dependencies={['new_password']}
                    validateTrigger={['onChange', 'onBlur', 'onSubmit']}
                    rules={[
                      { required: true, message: 'Vui lòng xác nhận mật khẩu mới' },
                      ({ getFieldValue }) => ({
                        validator(_, value) {
                          if (!value || getFieldValue('new_password') === value) {
                            return Promise.resolve();
                          }
                          return Promise.reject(new Error('Mật khẩu nhập lại chưa khớp'));
                        },
                      }),
                    ]}
                    style={{ marginBottom: 0 }}
                  >
                    <Input.Password
                      maxLength={72}
                      autoComplete="new-password"
                      placeholder="Nhập lại mật khẩu mới"
                    />
                  </Form.Item>
                </div>
              ) : null}
            </div>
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
              {isEdit ? 'Lưu thay đổi' : 'Tạo tài khoản'}
            </Button>
          </div>
        </Form>
      </div>
    </Modal>
  );
}
