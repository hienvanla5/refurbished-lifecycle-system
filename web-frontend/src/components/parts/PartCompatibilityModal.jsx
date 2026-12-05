import { Alert, App as AntApp, Button, Empty, Input, Modal, Select, Skeleton, Tag } from 'antd';
import { Link2, Plus, Smartphone, Trash2 } from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';

import { partsApi } from '../../api/partsApi';
import { DEVICE_TYPE_META, humanizeApiMessage } from '../../constants/deviceMeta';

export function PartCompatibilityModal({
  open,
  part = null,
  deviceModels = [],
  devMode = 'live',
  onClose,
  onChanged,
}) {
  const { message } = AntApp.useApp();

  const [loadingList, setLoadingList] = useState(false);
  const [assignedItems, setAssignedItems] = useState([]);
  const [listError, setListError] = useState(null);

  const [selectedModelIds, setSelectedModelIds] = useState([]);
  const [technicalNote, setTechnicalNote] = useState('');
  const [assigning, setAssigning] = useState(false);
  const [actionError, setActionError] = useState(null);
  const [confirmRemoveId, setConfirmRemoveId] = useState(null);
  const [removingId, setRemovingId] = useState(null);

  const partId = part?.part_id;

  const loadCompatibilities = useCallback(async () => {
    if (!partId || devMode !== 'live') {
      return;
    }
    setLoadingList(true);
    setListError(null);
    try {
      const res = await partsApi.listCompatibilities(partId, {
        skipGlobalErrorHandler: true,
      });
      setAssignedItems(Array.isArray(res.data?.items) ? res.data.items : []);
    } catch (err) {
      setListError(
        humanizeApiMessage(err.message) || 'Chưa tải được danh sách dòng máy tương thích.',
      );
    } finally {
      setLoadingList(false);
    }
  }, [devMode, partId]);

  useEffect(() => {
    if (!open || !part) {
      return;
    }
    const timer = window.setTimeout(() => {
      setSelectedModelIds([]);
      setTechnicalNote('');
      setActionError(null);
      setConfirmRemoveId(null);
      setAssignedItems(Array.isArray(part.compatibilities) ? part.compatibilities : []);
      if (devMode === 'live') {
        loadCompatibilities();
      }
    }, 0);
    return () => window.clearTimeout(timer);
  }, [devMode, loadCompatibilities, open, part]);

  const assignedModelIdSet = useMemo(
    () => new Set(assignedItems.map((item) => item.model_id)),
    [assignedItems],
  );

  const availableModelOptions = useMemo(
    () =>
      deviceModels
        .filter((model) => !assignedModelIdSet.has(model.model_id))
        .map((model) => {
          const typeLabel = DEVICE_TYPE_META[model.device_type]?.label || 'Thiết bị';
          return {
            value: model.model_id,
            label: `${model.brand} ${model.model_name} (${model.storage_capacity}) — ${typeLabel}`,
          };
        }),
    [assignedModelIdSet, deviceModels],
  );

  const handleAssignModels = async () => {
    if (selectedModelIds.length === 0 || !part) {
      return;
    }
    setAssigning(true);
    setActionError(null);

    const trimmedNote = technicalNote.trim() || null;

    if (devMode !== 'live') {
      const modelMap = new Map(deviceModels.map((m) => [m.model_id, m]));
      const added = selectedModelIds
        .filter((id) => !assignedModelIdSet.has(id) && modelMap.has(id))
        .map((id) => ({
          compatibility_id: `compat-dev-${part.part_id}-${id}`,
          part_id: part.part_id,
          model_id: id,
          technical_note: trimmedNote,
          device_model: modelMap.get(id),
        }));
      const nextItems = [...assignedItems, ...added];
      setAssignedItems(nextItems);
      setSelectedModelIds([]);
      setTechnicalNote('');
      setAssigning(false);
      message.success(`Đã mô phỏng gán thêm ${added.length} dòng máy tương thích.`);
      if (onChanged) {
        await onChanged(part.part_id, nextItems);
      }
      return;
    }

    try {
      const res = await partsApi.assignCompatibilities(part.part_id, {
        items: selectedModelIds.map((id) => ({
          model_id: id,
          technical_note: trimmedNote,
        })),
      });
      const updatedItems = Array.isArray(res.data?.items) ? res.data.items : assignedItems;
      setAssignedItems(updatedItems);
      setSelectedModelIds([]);
      setTechnicalNote('');
      message.success(`Đã gán thêm ${res.data?.created_count || selectedModelIds.length} dòng máy tương thích.`);
      if (onChanged) {
        await onChanged(part.part_id, updatedItems);
      }
    } catch (err) {
      setActionError(
        humanizeApiMessage(err.message) || 'Không thể gán dòng máy tương thích lúc này.',
      );
    } finally {
      setAssigning(false);
    }
  };

  const handleRemoveCompatibility = async (compat) => {
    if (!part) {
      return;
    }
    setRemovingId(compat.compatibility_id);
    setActionError(null);

    if (devMode !== 'live') {
      const nextItems = assignedItems.filter(
        (item) => item.compatibility_id !== compat.compatibility_id,
      );
      setAssignedItems(nextItems);
      setConfirmRemoveId(null);
      setRemovingId(null);
      message.success('Đã mô phỏng gỡ dòng máy tương thích.');
      if (onChanged) {
        await onChanged(part.part_id, nextItems);
      }
      return;
    }

    try {
      await partsApi.deleteCompatibility(part.part_id, {
        compatibilityId: compat.compatibility_id,
      });
      const nextItems = assignedItems.filter(
        (item) => item.compatibility_id !== compat.compatibility_id,
      );
      setAssignedItems(nextItems);
      setConfirmRemoveId(null);
      message.success('Đã gỡ dòng máy khỏi danh sách tương thích.');
      if (onChanged) {
        await onChanged(part.part_id, nextItems);
      }
    } catch (err) {
      setActionError(humanizeApiMessage(err.message) || 'Chưa thể gỡ liên kết tương thích.');
    } finally {
      setRemovingId(null);
    }
  };

  return (
    <Modal
      open={open}
      onCancel={() => {
        if (!assigning && !removingId) {
          onClose();
        }
      }}
      title={part ? `Gán dòng máy tương thích — ${part.part_code}` : 'Gán dòng máy tương thích'}
      footer={
        <Button onClick={onClose} disabled={assigning || Boolean(removingId)} className="app-touch-target">
          Đóng
        </Button>
      }
      width={660}
      style={{ maxWidth: 'calc(100vw - 24px)' }}
      destroyOnHidden
    >
      {part ? (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 16, paddingTop: 4 }}>
          <div
            style={{
              border: '1px solid var(--border-hairline)',
              backgroundColor: '#F8FAFC',
              borderRadius: 10,
              padding: '10px 14px',
              display: 'flex',
              flexWrap: 'wrap',
              alignItems: 'center',
              justifyContent: 'space-between',
              gap: 8,
            }}
          >
            <div style={{ minWidth: 0, flex: '1 1 220px' }}>
              <div style={{ fontWeight: 600, fontSize: 14, overflowWrap: 'anywhere' }}>
                {part.part_name}
              </div>
              <div className="mono-code" style={{ fontSize: 12, color: 'var(--text-muted)' }}>
                Mã kho: {part.part_code}
              </div>
            </div>
            <Tag color="cyan" style={{ margin: 0, whiteSpace: 'nowrap' }}>
              <span className="tabular-nums">Đang gán {assignedItems.length} dòng máy</span>
            </Tag>
          </div>

          {actionError ? <Alert type="error" showIcon title={actionError} /> : null}
          {listError ? <Alert type="warning" showIcon title={listError} /> : null}

          <div
            style={{
              border: '1px solid var(--border-strong)',
              borderRadius: 10,
              padding: 14,
              backgroundColor: '#FFFFFF',
              display: 'flex',
              flexDirection: 'column',
              gap: 12,
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <Link2 size={16} color="#0F766E" aria-hidden="true" />
              <span style={{ fontWeight: 600, fontSize: 14 }}>
                Thêm một hoặc nhiều dòng máy tương thích
              </span>
            </div>

            {availableModelOptions.length === 0 ? (
              <div style={{ fontSize: 13.5, color: '#15803D', fontWeight: 500 }}>
                Linh kiện này đã được gán toàn bộ các dòng máy hiện có trong danh mục.
              </div>
            ) : (
              <>
                <div>
                  <label
                    htmlFor="compat-model-select"
                    style={{
                      display: 'block',
                      fontSize: 13,
                      fontWeight: 500,
                      marginBottom: 6,
                    }}
                  >
                    Chọn dòng máy áp dụng
                  </label>
                  <Select
                    id="compat-model-select"
                    mode="multiple"
                    style={{ width: '100%' }}
                    value={selectedModelIds}
                    onChange={setSelectedModelIds}
                    disabled={assigning}
                    showSearch
                    optionFilterProp="label"
                    maxTagCount="responsive"
                    options={availableModelOptions}
                    placeholder="Chọn nhiều dòng máy (ví dụ: iPhone 14 Pro, iPhone 15 Pro Max)..."
                  />
                </div>

                <div style={{ marginBottom: 20 }}>
                  <label
                    htmlFor="compat-technical-note"
                    style={{
                      display: 'block',
                      fontSize: 13,
                      fontWeight: 500,
                      marginBottom: 6,
                    }}
                  >
                    Ghi chú đo kiểm kỹ thuật (không bắt buộc)
                  </label>
                  <Input.TextArea
                    id="compat-technical-note"
                    value={technicalNote}
                    onChange={(e) => setTechnicalNote(e.target.value)}
                    disabled={assigning}
                    maxLength={2000}
                    showCount
                    rows={2}
                    placeholder="Ví dụ: Đo cell pin đạt chuẩn trước khi sang cáp kết nối."
                  />
                </div>

                <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
                  <Button
                    type="primary"
                    icon={<Plus size={15} />}
                    loading={assigning}
                    disabled={selectedModelIds.length === 0}
                    onClick={handleAssignModels}
                    className="app-touch-target wrap-text-btn"
                    style={{ fontWeight: 600 }}
                  >
                    {selectedModelIds.length > 0
                      ? `Gán ${selectedModelIds.length} dòng máy đã chọn`
                      : 'Gán dòng máy đã chọn'}
                  </Button>
                </div>
              </>
            )}
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            <div style={{ fontWeight: 600, fontSize: 14 }}>
              Danh sách dòng máy đang tương thích ({assignedItems.length})
            </div>

            {loadingList ? (
              <Skeleton active paragraph={{ rows: 3 }} />
            ) : assignedItems.length === 0 ? (
              <Empty
                image={Empty.PRESENTED_IMAGE_SIMPLE}
                description="Chưa có dòng máy nào được gán tương thích với linh kiện này."
              />
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                {assignedItems.map((compat) => {
                  const model = compat.device_model;
                  const typeLabel =
                    DEVICE_TYPE_META[model?.device_type]?.label || 'Thiết bị';
                  return (
                    <div
                      key={compat.compatibility_id || compat.model_id}
                      style={{
                        border: '1px solid var(--border-hairline)',
                        borderRadius: 10,
                        padding: '10px 12px',
                        display: 'flex',
                        flexWrap: 'wrap',
                        alignItems: 'flex-start',
                        justifyContent: 'space-between',
                        gap: 10,
                      }}
                    >
                      <div style={{ display: 'flex', alignItems: 'flex-start', gap: 8, minWidth: 0, flex: '1 1 240px' }}>
                        <Smartphone
                          size={16}
                          color="#0F766E"
                          style={{ marginTop: 3, flexShrink: 0 }}
                          aria-hidden="true"
                        />
                        <div style={{ minWidth: 0 }}>
                          <div style={{ fontWeight: 600, fontSize: 13.5, overflowWrap: 'anywhere' }}>
                            {model
                              ? `${model.brand} ${model.model_name} (${model.storage_capacity})`
                              : compat.model_id}
                          </div>
                          <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>
                            {typeLabel}
                          </div>
                          {compat.technical_note ? (
                            <div
                              style={{
                                marginTop: 4,
                                fontSize: 12.5,
                                color: 'var(--text-secondary)',
                                lineHeight: 1.45,
                                overflowWrap: 'anywhere',
                              }}
                            >
                              Lưu ý kỹ thuật: {compat.technical_note}
                            </div>
                          ) : null}
                        </div>
                      </div>

                      {confirmRemoveId === compat.compatibility_id ? (
                        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, flexShrink: 0 }}>
                          <Button
                            size="small"
                            type="primary"
                            danger
                            loading={removingId === compat.compatibility_id}
                            onClick={() => handleRemoveCompatibility(compat)}
                            className="app-touch-target"
                          >
                            Xác nhận gỡ
                          </Button>
                          <Button
                            size="small"
                            disabled={removingId === compat.compatibility_id}
                            onClick={() => setConfirmRemoveId(null)}
                            className="app-touch-target"
                          >
                            Giữ lại
                          </Button>
                        </div>
                      ) : (
                        <Button
                          size="small"
                          danger
                          icon={<Trash2 size={13} />}
                          disabled={Boolean(removingId)}
                          onClick={() => setConfirmRemoveId(compat.compatibility_id)}
                          className="app-touch-target"
                        >
                          Gỡ liên kết
                        </Button>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </div>
      ) : null}
    </Modal>
  );
}
