import {
  Alert,
  Button,
  Divider,
  Form,
  Input,
  InputNumber,
  Radio,
  Segmented,
  Select,
  Skeleton,
  Tag,
  Typography,
} from 'antd';
import {
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  RotateCcw,
  Save,
  ShieldAlert,
  ShieldCheck,
} from 'lucide-react';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';

import { devicesApi } from '../api/devicesApi';
import { IntakeConfirmationPanel } from '../components/intake/IntakeConfirmationPanel';
import { IntakeScannerFocusBar } from '../components/intake/IntakeScannerFocusBar';
import { RecentReceiptsPanel } from '../components/intake/RecentReceiptsPanel';
import {
  CCCD_REGEX,
  DEVICE_TYPE_META,
  IMEI_15_REGEX,
  PHONE_NUMBER_REGEX,
  formatDeviceModelName,
  formatVnd,
  getColorPresetsForModel,
  humanizeApiMessage,
  mapApiErrorsToFormFields,
  normalizeScannerValue,
} from '../constants/deviceMeta';
import { useDevFixtureModule } from '../hooks/useDevFixtureModule';

const loadIntakeDevFixtures = () =>
  import.meta.env.DEV ? import('../components/intake/intakeDevFixtures') : Promise.resolve(null);

const DEV_BREAKUI_OPTIONS = [
  { label: 'Dữ liệu thật', value: 'live' },
  { label: 'Dữ liệu biên dài', value: 'worst' },
  { label: 'Danh sách rỗng', value: 'empty' },
  { label: 'Một dòng', value: 'one' },
  { label: 'Biên phiếu xác nhận', value: 'receipt-worst' },
];

const DEVICE_TYPE_FILTER_PILLS = [
  { label: 'Tất cả', value: 'ALL' },
  { label: 'Điện thoại', value: 'SMARTPHONE' },
  { label: 'Máy tính bảng', value: 'TABLET_SIM' },
];

export function IntakePage() {
  const [form] = Form.useForm();
  const [searchParams, setSearchParams] = useSearchParams();
  const devDataMode = import.meta.env.DEV ? searchParams.get('data') || 'live' : 'live';
  const showDevSwitcher = import.meta.env.DEV && searchParams.get('dev') === '1';
  const intakeDevFixtures = useDevFixtureModule(
    devDataMode === 'worst' || devDataMode === 'receipt-worst',
    loadIntakeDevFixtures,
  );

  const imei1InputRef = useRef(null);
  const imei2InputRef = useRef(null);
  const serialInputRef = useRef(null);
  const modelSelectRef = useRef(null);
  const confirmationContainerRef = useRef(null);

  const [focusedField, setFocusedField] = useState('imei_1');
  const [lastScanNotice, setLastScanNotice] = useState(null);
  const [deviceTypeFilter, setDeviceTypeFilter] = useState('ALL');
  const [sellerMode, setSellerMode] = useState('new');
  const [reusedSellerPreview, setReusedSellerPreview] = useState(null);
  const [showHardwareSpecs, setShowHardwareSpecs] = useState(false);

  const [modelsState, setModelsState] = useState({
    loading: true,
    items: [],
    error: null,
  });
  const [recentState, setRecentState] = useState({
    loading: true,
    items: [],
    total: 0,
    error: null,
  });

  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState(null);
  const [createdReceipt, setCreatedReceipt] = useState(null);

  const watchedImei1 = Form.useWatch('imei_1', form);
  const watchedModelId = Form.useWatch('model_id', form);
  const watchedColor = Form.useWatch('color', form);
  const watchedSellerId = Form.useWatch('seller_id', form);
  const watchedSellerName = Form.useWatch(['seller', 'full_name'], form);
  const watchedSellerPhone = Form.useWatch(['seller', 'phone_number'], form);

  const cleanedImei1 = normalizeScannerValue(watchedImei1);
  const imei1DigitsCount = cleanedImei1.length;
  const isImei1Valid = IMEI_15_REGEX.test(cleanedImei1);

  const isSellerReady = useMemo(() => {
    if (sellerMode === 'existing') {
      return Boolean(watchedSellerId);
    }
    return Boolean(
      watchedSellerName?.trim() && PHONE_NUMBER_REGEX.test(watchedSellerPhone?.trim() || ''),
    );
  }, [sellerMode, watchedSellerId, watchedSellerName, watchedSellerPhone]);

  const completedRequiredCount =
    (isImei1Valid ? 1 : 0) + (watchedModelId ? 1 : 0) + (isSellerReady ? 1 : 0);

  const focusImei1Input = useCallback(() => {
    window.setTimeout(() => {
      imei1InputRef.current?.focus();
    }, 0);
  }, []);

  const fetchDeviceModels = useCallback(async () => {
    setModelsState((prev) => ({ ...prev, loading: true, error: null }));
    try {
      const res = await devicesApi.listDeviceModels({}, { skipGlobalErrorHandler: true });
      setModelsState({
        loading: false,
        items: Array.isArray(res.data?.items) ? res.data.items : [],
        error: null,
      });
    } catch (err) {
      setModelsState((prev) => ({
        loading: false,
        items: prev.items,
        error: humanizeApiMessage(err.message) || 'Chưa tải được danh mục dòng máy.',
      }));
    }
  }, []);

  const fetchRecentDevices = useCallback(async () => {
    setRecentState((prev) => ({ ...prev, loading: true, error: null }));
    try {
      const res = await devicesApi.listDevices(
        { page: 1, pageSize: 5 },
        { skipGlobalErrorHandler: true },
      );
      setRecentState({
        loading: false,
        items: Array.isArray(res.data?.items) ? res.data.items : [],
        total: Number(res.data?.all_total ?? res.data?.total ?? 0),
        error: null,
      });
    } catch (err) {
      setRecentState((prev) => ({
        loading: false,
        items: prev.items,
        total: prev.total,
        error: humanizeApiMessage(err.message) || 'Chưa tải được danh sách thiết bị gần đây.',
      }));
    }
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      fetchDeviceModels();
      fetchRecentDevices();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [fetchDeviceModels, fetchRecentDevices]);

  useEffect(() => {
    if (!createdReceipt && devDataMode !== 'receipt-worst') {
      focusImei1Input();
    }
  }, [createdReceipt, devDataMode, focusImei1Input]);

  useEffect(() => {
    const handleGlobalKeyDown = (event) => {
      if (event.key === 'F2') {
        event.preventDefault();
        if (!createdReceipt && devDataMode !== 'receipt-worst') {
          focusImei1Input();
        }
      }
    };
    window.addEventListener('keydown', handleGlobalKeyDown);
    return () => window.removeEventListener('keydown', handleGlobalKeyDown);
  }, [createdReceipt, devDataMode, focusImei1Input]);

  const effectiveModels = useMemo(() => {
    if (devDataMode === 'worst' || devDataMode === 'receipt-worst') {
      return intakeDevFixtures?.WORST_CASE_DEVICE_MODELS || [];
    }
    if (devDataMode === 'empty') {
      return [];
    }
    if (devDataMode === 'one') {
      return modelsState.items.slice(0, 1);
    }
    return modelsState.items;
  }, [devDataMode, intakeDevFixtures, modelsState.items]);

  const filteredModels = useMemo(() => {
    if (deviceTypeFilter === 'ALL') {
      return effectiveModels;
    }
    return effectiveModels.filter((item) => item.device_type === deviceTypeFilter);
  }, [effectiveModels, deviceTypeFilter]);

  const modelSelectOptions = useMemo(
    () =>
      filteredModels.map((model) => {
        const typeMeta = DEVICE_TYPE_META[model.device_type] || {
          label: 'Thiết bị',
          tagColor: 'default',
        };
        return {
          value: model.model_id,
          label: `${formatDeviceModelName(model.brand, model.model_name)} (${model.storage_capacity})`,
          searchText: `${model.brand} ${model.model_name} ${model.storage_capacity} ${typeMeta.label}`.toLowerCase(),
          model,
          typeMeta,
        };
      }),
    [filteredModels],
  );

  const selectedModel = useMemo(
    () => effectiveModels.find((item) => item.model_id === watchedModelId) || null,
    [effectiveModels, watchedModelId],
  );

  const contextualColorPresets = useMemo(
    () => getColorPresetsForModel(selectedModel),
    [selectedModel],
  );

  const effectiveRecentItems = useMemo(() => {
    if (devDataMode === 'worst' || devDataMode === 'receipt-worst') {
      return intakeDevFixtures?.WORST_CASE_RECENT_DEVICES || [];
    }
    if (devDataMode === 'empty') {
      return [];
    }
    if (devDataMode === 'one') {
      return recentState.items.slice(0, 1);
    }
    return recentState.items;
  }, [devDataMode, intakeDevFixtures, recentState.items]);

  const effectiveRecentTotal = useMemo(() => {
    if (devDataMode === 'worst' || devDataMode === 'receipt-worst') {
      return 1284;
    }
    if (devDataMode === 'empty') {
      return 0;
    }
    if (devDataMode === 'one') {
      return Math.min(1, recentState.items.length);
    }
    return recentState.total;
  }, [devDataMode, recentState.items.length, recentState.total]);

  const knownSellers = useMemo(() => {
    const map = new Map();
    if (reusedSellerPreview?.customer_id) {
      map.set(reusedSellerPreview.customer_id, reusedSellerPreview);
    }
    for (const item of effectiveRecentItems) {
      if (item.seller?.customer_id && !map.has(item.seller.customer_id)) {
        map.set(item.seller.customer_id, item.seller);
      }
    }
    return Array.from(map.values()).map((seller) => ({
      value: seller.customer_id,
      label: `${seller.full_name}${seller.masked_phone_number ? ` — ${seller.masked_phone_number}` : ''}`,
      searchText: `${seller.full_name} ${seller.masked_phone_number || ''}`.toLowerCase(),
      seller,
    }));
  }, [effectiveRecentItems, reusedSellerPreview]);

  const activeConfirmationReceipt =
    devDataMode === 'receipt-worst'
      ? intakeDevFixtures?.WORST_CASE_RECEIPT || null
      : createdReceipt;

  const handleImei1KeyDown = (event) => {
    if (event.key !== 'Enter') {
      return;
    }
    event.preventDefault();
    event.stopPropagation();

    const raw = event.currentTarget.value;
    const cleaned = normalizeScannerValue(raw);
    if (cleaned !== raw) {
      form.setFieldValue('imei_1', cleaned);
    }

    if (IMEI_15_REGEX.test(cleaned)) {
      form.validateFields(['imei_1']).catch(() => {});
      setLastScanNotice(
        `Đã nhận IMEI 1 (${cleaned}). Quét tiếp IMEI 2 hoặc nhấn Enter để sang Số Serial.`,
      );
      imei2InputRef.current?.focus();
    } else {
      setLastScanNotice(
        `IMEI 1 mới có ${cleaned.length}/15 chữ số. Hãy quét lại hoặc gõ đủ 15 số.`,
      );
      form.validateFields(['imei_1']).catch(() => {});
    }
  };

  const handleImei2KeyDown = (event) => {
    if (event.key !== 'Enter') {
      return;
    }
    event.preventDefault();
    event.stopPropagation();

    const raw = event.currentTarget.value;
    const cleaned = normalizeScannerValue(raw);
    if (cleaned !== raw) {
      form.setFieldValue('imei_2', cleaned);
    }

    const currentImei1 = normalizeScannerValue(form.getFieldValue('imei_1'));
    if (!cleaned || (IMEI_15_REGEX.test(cleaned) && cleaned !== currentImei1)) {
      form.validateFields(['imei_2']).catch(() => {});
      serialInputRef.current?.focus();
      return;
    }

    form.validateFields(['imei_2']).catch(() => {});
  };

  const handleSerialKeyDown = (event) => {
    if (event.key !== 'Enter') {
      return;
    }
    event.preventDefault();
    event.stopPropagation();

    const raw = event.currentTarget.value;
    const cleaned = normalizeScannerValue(raw);
    if (cleaned !== raw) {
      form.setFieldValue('serial_number', cleaned);
    }
    modelSelectRef.current?.focus();
  };

  const handleFormKeyDown = (event) => {
    if (event.key !== 'Enter') {
      return;
    }
    const target = event.target;
    if (!(target instanceof HTMLElement)) {
      return;
    }
    const tagName = target.tagName.toUpperCase();
    const isSelectCombobox =
      target.getAttribute('role') === 'combobox' ||
      target.closest('.ant-select') !== null;

    if (tagName === 'INPUT' && target.getAttribute('type') !== 'submit' && !isSelectCombobox) {
      event.preventDefault();
    }
  };

  const handleDeviceTypeFilterChange = (nextType) => {
    setDeviceTypeFilter(nextType);
    const currentModelId = form.getFieldValue('model_id');
    if (currentModelId && nextType !== 'ALL') {
      const currentModel = effectiveModels.find((m) => m.model_id === currentModelId);
      if (currentModel && currentModel.device_type !== nextType) {
        form.setFieldValue('model_id', undefined);
      }
    }
  };

  const handleSellerModeChange = (nextMode) => {
    setSellerMode(nextMode);
    setSubmitError(null);
    if (nextMode === 'new') {
      setReusedSellerPreview(null);
    }
  };

  const handleResetAll = () => {
    setCreatedReceipt(null);
    setSubmitError(null);
    setLastScanNotice(null);
    setReusedSellerPreview(null);
    setSellerMode('new');
    setShowHardwareSpecs(false);
    form.resetFields();
    if (devDataMode === 'receipt-worst') {
      setSearchParams({}, { replace: true });
    }
    focusImei1Input();
  };

  const handleReuseSeller = (seller) => {
    setCreatedReceipt(null);
    setSubmitError(null);
    setLastScanNotice(null);
    setSellerMode('existing');
    setReusedSellerPreview(seller || null);
    form.resetFields([
      'imei_1',
      'imei_2',
      'serial_number',
      'color',
      'accessories_note',
      'initial_condition_note',
      'ram',
      'battery_design_mah',
    ]);
    form.setFieldsValue({
      seller_id: seller?.customer_id || undefined,
    });
    if (devDataMode === 'receipt-worst') {
      setSearchParams({}, { replace: true });
    }
    focusImei1Input();
  };

  const handleImagesUpdated = useCallback(
    (uploadPayload) => {
      if (!uploadPayload) {
        return;
      }
      setCreatedReceipt((prev) =>
        prev && prev.device_id === uploadPayload.device_id
          ? {
              ...prev,
              status: uploadPayload.status || prev.status,
              has_required_images: Boolean(uploadPayload.has_required_images),
              ready_for_inspection_queue: Boolean(uploadPayload.ready_for_inspection_queue),
              uploaded_required_image_types: uploadPayload.uploaded_required_image_types || [],
              missing_image_types: uploadPayload.missing_image_types || [],
            }
          : prev,
      );
      fetchRecentDevices();
    },
    [fetchRecentDevices],
  );

  const handleSubmit = async (values) => {
    setSubmitting(true);
    setSubmitError(null);

    const cleanedImei1Value = normalizeScannerValue(values.imei_1);
    const cleanedImei2Value = normalizeScannerValue(values.imei_2);
    const cleanedSerial = normalizeScannerValue(values.serial_number);
    const cleanedColor = values.color?.trim() || '';
    const cleanedAccessories = values.accessories_note?.trim() || '';
    const cleanedCondition = values.initial_condition_note?.trim() || '';

    const payload = {
      model_id: values.model_id,
      imei_1: cleanedImei1Value,
      ...(cleanedImei2Value ? { imei_2: cleanedImei2Value } : {}),
      ...(cleanedSerial ? { serial_number: cleanedSerial } : {}),
      ...(cleanedColor ? { color: cleanedColor } : {}),
      ...(cleanedAccessories ? { accessories_note: cleanedAccessories } : {}),
      ...(cleanedCondition ? { initial_condition_note: cleanedCondition } : {}),
    };

    const specs = {};
    if (values.ram?.trim()) {
      specs.ram = values.ram.trim();
    }
    if (
      values.battery_design_mah !== null &&
      values.battery_design_mah !== undefined &&
      values.battery_design_mah !== ''
    ) {
      specs.battery_design_mah = Number(values.battery_design_mah);
    }
    if (Object.keys(specs).length > 0) {
      payload.specs_json = specs;
    }

    if (sellerMode === 'existing') {
      payload.seller_id = values.seller_id?.trim();
    } else {
      const cccdValue = values.seller?.cccd_number?.trim() || '';
      const addressValue = values.seller?.address?.trim() || '';
      payload.seller = {
        full_name: values.seller?.full_name?.trim(),
        phone_number: values.seller?.phone_number?.trim(),
        ...(cccdValue ? { cccd_number: cccdValue } : {}),
        ...(addressValue ? { address: addressValue } : {}),
      };
    }

    try {
      const res = await devicesApi.receiveDevice(payload);
      setCreatedReceipt(res.data);
      setLastScanNotice(null);
      fetchRecentDevices();
      window.setTimeout(() => {
        confirmationContainerRef.current?.scrollIntoView({
          behavior: 'smooth',
          block: 'start',
        });
      }, 40);
    } catch (err) {
      const mappedFields = mapApiErrorsToFormFields(err.errors);
      if (mappedFields.length > 0) {
        form.setFields(mappedFields);
      }
      setSubmitError({
        status: err.status,
        title:
          err.status === 409
            ? 'Thiết bị này đang trong quy trình xử lý'
            : err.status === 422
              ? 'Thông tin nhập chưa hợp lệ'
              : 'Chưa lưu được phiếu tiếp nhận',
        message: humanizeApiMessage(err.message),
      });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      style={{
        display: 'flex',
        flexDirection: 'column',
        gap: 20,
        maxWidth: 1320,
        width: '100%',
        marginInline: 'auto',
      }}
    >
      <div style={{ minWidth: 0 }}>
        <Typography.Title level={2} style={{ margin: '0 0 4px', fontSize: 22, lineHeight: 1.3 }}>
          Tiếp nhận thiết bị thu mua
        </Typography.Title>
        <Typography.Text style={{ color: 'var(--text-secondary)', fontSize: 14 }}>
          Quét IMEI, chọn dòng máy theo hãng và nhập thông tin người bán để lập phiếu.
        </Typography.Text>
      </div>

      <div className="intake-workspace-grid">
        <div style={{ minWidth: 0 }}>
          {activeConfirmationReceipt ? (
            <div ref={confirmationContainerRef}>
              <IntakeConfirmationPanel
                receipt={activeConfirmationReceipt}
                onResetForNewDevice={handleResetAll}
                onReuseSeller={handleReuseSeller}
                onImagesUpdated={handleImagesUpdated}
              />
            </div>
          ) : null}

          <section
            aria-label="Biểu mẫu tiếp nhận thiết bị"
            hidden={Boolean(activeConfirmationReceipt)}
            style={{
              backgroundColor: '#FFFFFF',
              border: '1px solid var(--border-hairline)',
              borderRadius: 12,
              boxShadow: '0 1px 2px rgba(15, 23, 42, 0.04)',
              padding: 20,
              display: activeConfirmationReceipt ? 'none' : 'flex',
              flexDirection: 'column',
              gap: 16,
            }}
          >
            <IntakeScannerFocusBar
              focusedField={focusedField}
              lastScanNotice={lastScanNotice}
              onFocusImei1={focusImei1Input}
            />

            {submitError ? (
              <Alert
                type="error"
                showIcon
                icon={<ShieldAlert size={16} />}
                role="alert"
                title={submitError.title}
                description={submitError.message}
                action={
                  submitError.status === 409 ? (
                    <Button size="small" onClick={focusImei1Input}>
                      Sửa IMEI 1
                    </Button>
                  ) : null
                }
              />
            ) : null}

            <Form
              form={form}
              layout="vertical"
              requiredMark="optional"
              onFinish={handleSubmit}
              onKeyDown={handleFormKeyDown}
              disabled={submitting}
            >
              {/* Khối 1: Định danh thiết bị (IMEI & Serial) */}
              <div style={{ fontWeight: 600, fontSize: 15, color: 'var(--text-primary)', marginBottom: 12 }}>
                Định danh thiết bị
              </div>

              <div className="intake-two-col">
                <Form.Item
                  label="IMEI 1"
                  name="imei_1"
                  validateTrigger={['onBlur', 'onSubmit']}
                  rules={[
                    {
                      required: true,
                      validateTrigger: 'onSubmit',
                      message: 'Nhập hoặc quét đủ 15 chữ số IMEI 1.',
                    },
                    {
                      validateTrigger: ['onBlur', 'onSubmit'],
                      validator: (_, value) => {
                        const cleaned = normalizeScannerValue(value);
                        if (!cleaned) {
                          return Promise.resolve();
                        }
                        if (!IMEI_15_REGEX.test(cleaned)) {
                          return Promise.reject(
                            new Error('IMEI 1 phải gồm đúng 15 chữ số.'),
                          );
                        }
                        return Promise.resolve();
                      },
                    },
                  ]}
                >
                  <Input
                    ref={imei1InputRef}
                    autoFocus
                    inputMode="numeric"
                    maxLength={24}
                    placeholder="Quét hoặc nhập 15 chữ số (VD: 353912345678901)"
                    className="mono-code"
                    onFocus={() => {
                      setFocusedField('imei_1');
                      if (!normalizeScannerValue(form.getFieldValue('imei_1'))) {
                        form.setFields([{ name: 'imei_1', errors: [] }]);
                      }
                    }}
                    onBlur={(event) => {
                      const cleaned = normalizeScannerValue(event.target.value);
                      if (cleaned !== event.target.value) {
                        form.setFieldValue('imei_1', cleaned);
                      }
                    }}
                    onKeyDown={handleImei1KeyDown}
                    suffix={
                      <span
                        className="tabular-nums"
                        style={{
                          fontSize: 12,
                          fontWeight: 600,
                          color: isImei1Valid ? '#16A34A' : '#64748B',
                        }}
                      >
                        {imei1DigitsCount}/15
                      </span>
                    }
                  />
                </Form.Item>

                <Form.Item
                  label="IMEI 2"
                  name="imei_2"
                  dependencies={['imei_1']}
                  validateTrigger={['onBlur', 'onSubmit']}
                  rules={[
                    {
                      validator: (_, value) => {
                        const cleaned = normalizeScannerValue(value);
                        if (!cleaned) {
                          return Promise.resolve();
                        }
                        if (!IMEI_15_REGEX.test(cleaned)) {
                          return Promise.reject(
                            new Error('IMEI 2 phải gồm đúng 15 chữ số.'),
                          );
                        }
                        const currentImei1 = normalizeScannerValue(form.getFieldValue('imei_1'));
                        if (currentImei1 && cleaned === currentImei1) {
                          return Promise.reject(
                            new Error('IMEI 2 không được trùng với IMEI 1.'),
                          );
                        }
                        return Promise.resolve();
                      },
                    },
                  ]}
                  extra="Nếu máy 1 SIM, nhấn Enter để chuyển qua Số Serial."
                >
                  <Input
                    ref={imei2InputRef}
                    inputMode="numeric"
                    maxLength={24}
                    placeholder="Bỏ trống nếu chỉ có 1 IMEI"
                    className="mono-code"
                    onFocus={() => setFocusedField('imei_2')}
                    onBlur={(event) => {
                      const cleaned = normalizeScannerValue(event.target.value);
                      if (cleaned !== event.target.value) {
                        form.setFieldValue('imei_2', cleaned);
                      }
                    }}
                    onKeyDown={handleImei2KeyDown}
                  />
                </Form.Item>
              </div>

              <div className="intake-two-col">
                <Form.Item
                  label="Số Serial"
                  name="serial_number"
                  rules={[{ max: 50, message: 'Số Serial tối đa 50 ký tự.' }]}
                  style={{ marginBottom: 4 }}
                >
                  <Input
                    ref={serialInputRef}
                    maxLength={50}
                    placeholder="Ví dụ: F2LX9876Q1MN"
                    className="mono-code"
                    onFocus={() => setFocusedField('serial_number')}
                    onBlur={(event) => {
                      const cleaned = normalizeScannerValue(event.target.value);
                      if (cleaned !== event.target.value) {
                        form.setFieldValue('serial_number', cleaned);
                      }
                    }}
                    onKeyDown={handleSerialKeyDown}
                  />
                </Form.Item>
                <div aria-hidden="true" />
              </div>

              <Divider style={{ marginBlock: 16 }} />

              {/* Khối 2: Dòng máy trước -> Màu sắc kèm chip màu theo hãng ngay dưới */}
              <div
                style={{
                  display: 'flex',
                  flexWrap: 'wrap',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  gap: 10,
                  marginBottom: 12,
                }}
              >
                <div style={{ fontWeight: 600, fontSize: 15, color: 'var(--text-primary)' }}>
                  Dòng máy &amp; Ngoại quan
                </div>
                <div
                  role="group"
                  aria-label="Lọc loại thiết bị"
                  style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}
                >
                  {DEVICE_TYPE_FILTER_PILLS.map((pill) => (
                    <button
                      key={pill.value}
                      type="button"
                      aria-pressed={deviceTypeFilter === pill.value}
                      className="device-filter-pill"
                      style={{ minHeight: 30, padding: '3px 11px', fontSize: 12.5 }}
                      onClick={() => handleDeviceTypeFilterChange(pill.value)}
                    >
                      {pill.label}
                    </button>
                  ))}
                </div>
              </div>

              {modelsState.error && effectiveModels.length === 0 ? (
                <Alert
                  type="warning"
                  showIcon
                  style={{ marginBottom: 14 }}
                  title="Chưa tải được danh mục dòng máy"
                  description={modelsState.error}
                  action={
                    <Button size="small" onClick={fetchDeviceModels}>
                      Tải lại
                    </Button>
                  }
                />
              ) : null}

              {modelsState.loading && effectiveModels.length === 0 ? (
                <Skeleton.Input active block style={{ height: 40, marginBottom: 14 }} />
              ) : (
                <Form.Item
                  label="Hãng, dòng máy và dung lượng"
                  name="model_id"
                  rules={[
                    {
                      required: true,
                      message: 'Chọn dòng máy và dung lượng trước khi lưu.',
                    },
                  ]}
                >
                  <Select
                    ref={modelSelectRef}
                    showSearch={{
                      filterOption: (input, option) =>
                        (option?.searchText || '').includes(input.trim().toLowerCase()),
                    }}
                    placeholder={
                      filteredModels.length === 0
                        ? 'Chưa có dòng máy trong danh mục'
                        : 'Tìm tên máy hoặc dung lượng (ví dụ: iPhone 15 Pro Max 256GB)'
                    }
                    loading={modelsState.loading}
                    options={modelSelectOptions}
                    optionRender={(option) => {
                      const model = option.data.model;
                      const typeMeta = option.data.typeMeta;
                      return (
                        <div
                          style={{
                            display: 'flex',
                            alignItems: 'center',
                            justifyContent: 'space-between',
                            gap: 10,
                            minWidth: 0,
                          }}
                        >
                          <div style={{ minWidth: 0, flex: 1 }}>
                            <div
                              style={{
                                fontWeight: 600,
                                color: 'var(--text-primary)',
                                overflowWrap: 'anywhere',
                                whiteSpace: 'normal',
                                lineHeight: 1.35,
                              }}
                            >
                              {formatDeviceModelName(model.brand, model.model_name)}
                            </div>
                            <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
                              {model.storage_capacity} · {typeMeta.label}
                            </div>
                          </div>
                          <span
                            className="tabular-nums"
                            style={{
                              fontWeight: 600,
                              fontSize: 12.5,
                              color: '#0F766E',
                              whiteSpace: 'nowrap',
                              flexShrink: 0,
                            }}
                          >
                            {formatVnd(model.base_market_price)}
                          </span>
                        </div>
                      );
                    }}
                    notFoundContent="Không tìm thấy dòng máy phù hợp."
                  />
                </Form.Item>
              )}

              {selectedModel ? (
                <div
                  style={{
                    marginTop: -6,
                    marginBottom: 16,
                    padding: '10px 14px',
                    borderRadius: 10,
                    border: '1px solid var(--border-hairline)',
                    backgroundColor: 'var(--surface-subtle)',
                    display: 'flex',
                    flexWrap: 'wrap',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    gap: 10,
                    fontSize: 13,
                  }}
                >
                  <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 8 }}>
                    <Tag
                      color={DEVICE_TYPE_META[selectedModel.device_type]?.tagColor || 'default'}
                      style={{ margin: 0 }}
                    >
                      {DEVICE_TYPE_META[selectedModel.device_type]?.label || 'Thiết bị'}
                    </Tag>
                    <span>
                      Dung lượng: <strong>{selectedModel.storage_capacity}</strong>
                    </span>
                  </div>
                  <div>
                    Giá thị trường tham khảo:{' '}
                    <strong className="tabular-nums" style={{ color: '#0F766E' }}>
                      {formatVnd(selectedModel.base_market_price)}
                    </strong>
                  </div>
                </div>
              ) : null}

              {/* Màu sắc & chip màu theo dòng máy gắn trực tiếp trong 1 khối */}
              <div
                style={{
                  padding: '12px 14px',
                  borderRadius: 10,
                  border: '1px solid var(--border-hairline)',
                  backgroundColor: '#F8FAFC',
                  marginBottom: 16,
                }}
              >
                <Form.Item
                  label="Màu sắc ngoại quan"
                  name="color"
                  rules={[{ max: 30, message: 'Màu sắc tối đa 30 ký tự.' }]}
                  style={{ marginBottom: 10 }}
                >
                  <Input
                    maxLength={30}
                    placeholder="Chọn nhanh bên dưới hoặc nhập tên màu"
                    onFocus={() => setFocusedField('color')}
                  />
                </Form.Item>

                <div style={{ fontSize: 12, color: 'var(--text-secondary)', marginBottom: 8 }}>
                  {selectedModel
                    ? `Gợi ý màu cho ${formatDeviceModelName(selectedModel.brand, selectedModel.model_name)}:`
                    : 'Chọn nhanh màu phổ biến (chọn dòng máy phía trên để lọc màu theo hãng):'}
                </div>
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 7 }}>
                  {contextualColorPresets.map((colorLabel) => {
                    const selected = (watchedColor || '').trim() === colorLabel;
                    return (
                      <button
                        key={colorLabel}
                        type="button"
                        aria-pressed={selected}
                        className="color-chip-btn"
                        style={{ minHeight: 32, padding: '4px 11px', fontSize: 12.5 }}
                        onClick={() => form.setFieldValue('color', selected ? '' : colorLabel)}
                      >
                        {colorLabel}
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="intake-two-col">
                <Form.Item label="Phụ kiện đi kèm" name="accessories_note">
                  <Input.TextArea
                    rows={2}
                    maxLength={500}
                    placeholder="Ví dụ: Máy trần, hộp gốc, cáp sạc"
                  />
                </Form.Item>

                <Form.Item label="Tình trạng ban đầu" name="initial_condition_note">
                  <Input.TextArea
                    rows={2}
                    maxLength={1000}
                    placeholder="Ví dụ: Trầy nhẹ góc dưới, màn hình sáng đẹp"
                  />
                </Form.Item>
              </div>

              <div style={{ marginBottom: 8 }}>
                <Button
                  type="text"
                  size="small"
                  className="wrap-text-btn"
                  onClick={() => setShowHardwareSpecs((prev) => !prev)}
                  icon={showHardwareSpecs ? <ChevronUp size={15} /> : <ChevronDown size={15} />}
                  style={{ paddingInline: 4, color: 'var(--text-secondary)', fontWeight: 500 }}
                >
                  {showHardwareSpecs
                    ? 'Ẩn thông số kỹ thuật thêm'
                    : 'Thông số kỹ thuật thêm (RAM, dung lượng pin)'}
                </Button>

                {showHardwareSpecs ? (
                  <div
                    className="intake-two-col"
                    style={{
                      marginTop: 8,
                      padding: 12,
                      borderRadius: 10,
                      border: '1px solid var(--border-hairline)',
                      backgroundColor: 'var(--surface-subtle)',
                    }}
                  >
                    <Form.Item label="Dung lượng RAM" name="ram" style={{ marginBottom: 0 }}>
                      <Input maxLength={30} placeholder="Ví dụ: 8GB" />
                    </Form.Item>

                    <Form.Item
                      label="Dung lượng pin thiết kế (mAh)"
                      name="battery_design_mah"
                      style={{ marginBottom: 0 }}
                    >
                      <InputNumber
                        min={500}
                        max={30000}
                        precision={0}
                        placeholder="Ví dụ: 3200"
                        style={{ width: '100%' }}
                      />
                    </Form.Item>
                  </div>
                ) : null}
              </div>

              <Divider style={{ marginBlock: 16 }} />

              {/* Khối 3: Thông tin người bán — chuyển chế độ bằng Radio button tương phản cao */}
              <div
                style={{
                  display: 'flex',
                  flexWrap: 'wrap',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  gap: 10,
                  marginBottom: 14,
                }}
              >
                <div style={{ fontWeight: 600, fontSize: 15, color: 'var(--text-primary)' }}>
                  Thông tin người bán
                </div>
                <Radio.Group
                  optionType="button"
                  buttonStyle="solid"
                  size="middle"
                  value={sellerMode}
                  onChange={(e) => handleSellerModeChange(e.target.value)}
                  options={[
                    { label: 'Khách mới', value: 'new' },
                    { label: 'Khách từng bán', value: 'existing' },
                  ]}
                />
              </div>

              {sellerMode === 'existing' ? (
                <div style={{ display: 'flex', flexDirection: 'column', gap: 10, marginBottom: 14 }}>
                  {reusedSellerPreview ? (
                    <Alert
                      type="info"
                      showIcon
                      title={`Đang chọn khách: ${reusedSellerPreview.full_name}`}
                      description={`SĐT: ${reusedSellerPreview.masked_phone_number}${
                        reusedSellerPreview.masked_cccd_number
                          ? ` · CCCD: ${reusedSellerPreview.masked_cccd_number}`
                          : ''
                      }`}
                    />
                  ) : null}
                  <Form.Item
                    label="Chọn khách hàng đã có hồ sơ"
                    name="seller_id"
                    rules={[
                      {
                        required: true,
                        message: 'Chọn khách hàng có sẵn hoặc chuyển sang Khách mới.',
                      },
                    ]}
                  >
                    <Select
                      showSearch={{
                        filterOption: (input, option) =>
                          (option?.searchText || '').includes(input.trim().toLowerCase()),
                      }}
                      placeholder={
                        knownSellers.length === 0
                          ? 'Chưa có khách gần đây — hãy nhập ở mục Khách mới'
                          : 'Tìm theo tên hoặc 4 số cuối SĐT'
                      }
                      options={knownSellers}
                      onChange={(value) => {
                        const matched = knownSellers.find((item) => item.value === value);
                        setReusedSellerPreview(matched?.seller || null);
                      }}
                      notFoundContent="Chưa có hồ sơ khách phù hợp."
                    />
                  </Form.Item>
                </div>
              ) : (
                <>
                  <div className="intake-two-col">
                    <Form.Item
                      label="Họ và tên"
                      name={['seller', 'full_name']}
                      rules={[
                        {
                          required: true,
                          whitespace: true,
                          message: 'Nhập họ tên người bán.',
                        },
                        { max: 100, message: 'Họ tên tối đa 100 ký tự.' },
                      ]}
                    >
                      <Input maxLength={100} placeholder="Ví dụ: Nguyễn Văn An" />
                    </Form.Item>

                    <Form.Item
                      label="Số điện thoại"
                      name={['seller', 'phone_number']}
                      rules={[
                        {
                          required: true,
                          whitespace: true,
                          message: 'Nhập số điện thoại liên hệ.',
                        },
                        {
                          validator: (_, value) => {
                            const cleaned = value?.trim() || '';
                            if (!cleaned) {
                              return Promise.resolve();
                            }
                            if (!PHONE_NUMBER_REGEX.test(cleaned)) {
                              return Promise.reject(
                                new Error('Số điện thoại phải gồm 8–15 chữ số hợp lệ.'),
                              );
                            }
                            return Promise.resolve();
                          },
                        },
                      ]}
                    >
                      <Input
                        inputMode="tel"
                        maxLength={15}
                        placeholder="Ví dụ: 0909123456"
                        className="mono-code"
                      />
                    </Form.Item>
                  </div>

                  <div className="intake-two-col">
                    <Form.Item
                      label="Số CCCD / Giấy tờ định danh"
                      name={['seller', 'cccd_number']}
                      rules={[
                        {
                          validator: (_, value) => {
                            const cleaned = value?.trim() || '';
                            if (!cleaned) {
                              return Promise.resolve();
                            }
                            if (!CCCD_REGEX.test(cleaned)) {
                              return Promise.reject(
                                new Error('Số CCCD phải gồm 6–20 ký tự chữ hoặc số.'),
                              );
                            }
                            return Promise.resolve();
                          },
                        },
                      ]}
                    >
                      <Input maxLength={20} placeholder="Ví dụ: 001099000123" className="mono-code" />
                    </Form.Item>

                    <Form.Item
                      label="Địa chỉ liên hệ"
                      name={['seller', 'address']}
                      rules={[{ max: 500, message: 'Địa chỉ tối đa 500 ký tự.' }]}
                    >
                      <Input maxLength={500} placeholder="Ví dụ: 123 Nguyễn Trãi, Thanh Xuân, Hà Nội" />
                    </Form.Item>
                  </div>
                </>
              )}

              <div
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: 8,
                  fontSize: 12.5,
                  color: 'var(--text-secondary)',
                  marginBottom: 8,
                }}
              >
                <ShieldCheck size={15} color="#0F766E" style={{ flexShrink: 0 }} aria-hidden="true" />
                <span>SĐT và CCCD được tự động ẩn bớt sau khi lưu để bảo mật thông tin khách hàng.</span>
              </div>

              {/* Thanh hành động sticky luôn giữ nút Lưu trong tầm mắt */}
              <div className="intake-sticky-footer">
                <div
                  style={{
                    display: 'inline-flex',
                    alignItems: 'center',
                    gap: 8,
                    fontSize: 13,
                    color: completedRequiredCount === 3 ? '#15803D' : 'var(--text-secondary)',
                    fontWeight: completedRequiredCount === 3 ? 600 : 500,
                  }}
                >
                  {completedRequiredCount === 3 ? (
                    <>
                      <CheckCircle2 size={16} color="#16A34A" aria-hidden="true" />
                      <span>Đủ thông tin bắt buộc — sẵn sàng lưu phiếu</span>
                    </>
                  ) : (
                    <span>
                      Đã điền{' '}
                      <strong className="tabular-nums" style={{ color: 'var(--text-primary)' }}>
                        {completedRequiredCount}/3
                      </strong>{' '}
                      mục bắt buộc (IMEI 1, Dòng máy, Người bán)
                    </span>
                  )}
                </div>

                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
                  <Button
                    icon={<RotateCcw size={15} />}
                    onClick={handleResetAll}
                    className="app-touch-target"
                  >
                    Nhập lại
                  </Button>
                  <Button
                    type="primary"
                    htmlType="submit"
                    loading={submitting}
                    icon={<Save size={15} />}
                    className="app-touch-target"
                  >
                    Lưu phiếu tiếp nhận
                  </Button>
                </div>
              </div>
            </Form>
          </section>
        </div>

        <div style={{ minWidth: 0 }}>
          <RecentReceiptsPanel
            items={effectiveRecentItems}
            totalCount={effectiveRecentTotal}
            loading={recentState.loading}
            error={devDataMode === 'live' ? recentState.error : null}
            onReload={fetchRecentDevices}
          />
        </div>
      </div>

      {showDevSwitcher ? (
        <div
          style={{
            marginInline: 'auto',
            maxWidth: '100%',
            backgroundColor: '#FFFFFF',
            border: '1px solid var(--border-strong)',
            borderRadius: 12,
            padding: '6px 10px',
            display: 'flex',
            flexWrap: 'wrap',
            alignItems: 'center',
            justifyContent: 'center',
            gap: 8,
          }}
        >
          <span
            style={{
              fontSize: 11.5,
              fontWeight: 600,
              color: 'var(--text-secondary)',
              whiteSpace: 'nowrap',
            }}
          >
            Kiểm thử dữ liệu biên:
          </span>
          <div className="intake-segmented-wrap">
            <Segmented
              size="small"
              value={devDataMode}
              onChange={(next) => {
                if (next === 'live') {
                  setSearchParams({ dev: '1' }, { replace: true });
                } else {
                  setSearchParams({ dev: '1', data: next }, { replace: true });
                }
              }}
              options={DEV_BREAKUI_OPTIONS}
            />
          </div>
        </div>
      ) : null}
    </div>
  );
}
