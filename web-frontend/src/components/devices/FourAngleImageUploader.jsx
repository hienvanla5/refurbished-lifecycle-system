import { Alert, App, Button, Image, Progress, Tag, Typography } from 'antd';
import {
  Camera,
  CheckCircle2,
  ImagePlus,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  Upload,
} from 'lucide-react';
import { useEffect, useMemo, useRef, useState } from 'react';

import { resolveMediaUrl } from '../../api/client';
import { devicesApi } from '../../api/devicesApi';
import {
  REQUIRED_ANGLE_SLOTS,
  REQUIRED_IMAGE_ANGLE_META,
  humanizeApiMessage,
} from '../../constants/deviceMeta';
import { useAuth } from '../../context/authContextStore';

const MAX_FILE_BYTES = 10 * 1024 * 1024;
const ALLOWED_MIME_TYPES = new Set(['image/jpeg', 'image/png', 'image/webp']);
const ALLOWED_EXT_RE = /\.(jpe?g|png|webp)$/i;

function buildInitialServerSlots(initialImages = [], initialUploadedAngles = []) {
  const slots = {};
  for (const angle of REQUIRED_ANGLE_SLOTS) {
    slots[angle.key] = null;
  }

  if (Array.isArray(initialImages)) {
    const sorted = [...initialImages].sort((a, b) =>
      String(a.created_at || '').localeCompare(String(b.created_at || '')),
    );
    for (const img of sorted) {
      if (img?.image_type && img.image_type in slots) {
        slots[img.image_type] = {
          imageUrl: resolveMediaUrl(img.image_url),
          createdAt: img.created_at || null,
          imageId: img.image_id || null,
        };
      }
    }
  }

  if (Array.isArray(initialUploadedAngles)) {
    for (const angleType of initialUploadedAngles) {
      if (angleType in slots && !slots[angleType]) {
        slots[angleType] = {
          imageUrl: '',
          createdAt: null,
          imageId: null,
        };
      }
    }
  }
  return slots;
}

export function FourAngleImageUploader({
  deviceId,
  deviceStatus = 'PENDING_INSPECTION',
  initialImages = [],
  initialUploadedAngles = [],
  onStatusChange,
}) {
  const { message } = App.useApp();
  const { user } = useAuth();
  const canUploadByRole = user?.role === 'SALESPERSON';
  const canUploadStatus = deviceStatus === 'PENDING_INSPECTION';
  const isInteractive = Boolean(deviceId) && canUploadByRole && canUploadStatus;

  const fileInputRefs = useRef({});
  const objectUrlsRef = useRef({});

  const [uploadedOverrides, setUploadedOverrides] = useState({});
  const [localPreviews, setLocalPreviews] = useState({});
  const [uploadingAngles, setUploadingAngles] = useState({});
  const [slotErrors, setSlotErrors] = useState({});
  const [draggingAngle, setDraggingAngle] = useState(null);
  const [brokenImages, setBrokenImages] = useState({});
  const [confirmAttemptError, setConfirmAttemptError] = useState(null);
  const [readyOverride, setReadyOverride] = useState(null);

  const serverSlots = useMemo(() => {
    const baseSlots = buildInitialServerSlots(initialImages, initialUploadedAngles);
    const deviceOverrides = uploadedOverrides[deviceId] || {};
    return { ...baseSlots, ...deviceOverrides };
  }, [deviceId, initialImages, initialUploadedAngles, uploadedOverrides]);

  useEffect(() => {
    const urlsMap = objectUrlsRef.current;
    return () => {
      Object.values(urlsMap).forEach((blobUrl) => {
        if (blobUrl) {
          URL.revokeObjectURL(blobUrl);
        }
      });
    };
  }, []);

  const uploadedAngleKeys = useMemo(
    () => REQUIRED_ANGLE_SLOTS.filter((slot) => Boolean(serverSlots[slot.key])).map((slot) => slot.key),
    [serverSlots],
  );

  const missingAngleKeys = useMemo(
    () => REQUIRED_ANGLE_SLOTS.filter((slot) => !serverSlots[slot.key]).map((slot) => slot.key),
    [serverSlots],
  );

  const uploadedCount = uploadedAngleKeys.length;
  const allUploaded = missingAngleKeys.length === 0;
  const completionPercent = Math.round((uploadedCount / REQUIRED_ANGLE_SLOTS.length) * 100);
  const readyForQueue =
    readyOverride && readyOverride.deviceId === deviceId
      ? readyOverride.value
      : deviceStatus === 'PENDING_INSPECTION' && allUploaded;

  const setBlobPreview = (angleKey, file) => {
    const previousUrl = objectUrlsRef.current[angleKey];
    if (previousUrl) {
      URL.revokeObjectURL(previousUrl);
    }
    const nextUrl = URL.createObjectURL(file);
    objectUrlsRef.current[angleKey] = nextUrl;
    setLocalPreviews((prev) => ({ ...prev, [angleKey]: nextUrl }));
  };

  const handleFileUpload = async (angleKey, file) => {
    if (!file || !isInteractive) {
      return;
    }

    const validMime = ALLOWED_MIME_TYPES.has(file.type);
    const validExt = ALLOWED_EXT_RE.test(file.name || '');
    if (!validMime && !validExt) {
      setSlotErrors((prev) => ({
        ...prev,
        [angleKey]: 'Chỉ hỗ trợ tệp ảnh JPG, PNG hoặc WEBP.',
      }));
      return;
    }

    if (file.size <= 0) {
      setSlotErrors((prev) => ({
        ...prev,
        [angleKey]: 'Tệp ảnh đang rỗng. Hãy chọn tệp khác.',
      }));
      return;
    }

    if (file.size > MAX_FILE_BYTES) {
      setSlotErrors((prev) => ({
        ...prev,
        [angleKey]: 'Dung lượng ảnh tối đa 10 MB. Hãy chọn ảnh nhẹ hơn.',
      }));
      return;
    }

    setConfirmAttemptError(null);
    setSlotErrors((prev) => ({ ...prev, [angleKey]: null }));
    setBrokenImages((prev) => ({ ...prev, [angleKey]: false }));
    setBlobPreview(angleKey, file);
    setUploadingAngles((prev) => ({ ...prev, [angleKey]: true }));

    const wouldCompleteAll =
      missingAngleKeys.length === 1 && missingAngleKeys[0] === angleKey;
    const alreadyComplete = missingAngleKeys.length === 0;

    try {
      const res = await devicesApi.uploadDeviceImage(deviceId, {
        imageType: angleKey,
        file,
        confirmQueue: wouldCompleteAll || alreadyComplete,
      });

      const payload = res.data || {};
      const savedImage = payload.image || {};
      const resolvedUrl = resolveMediaUrl(savedImage.image_url);

      setUploadedOverrides((prev) => ({
        ...prev,
        [deviceId]: {
          ...(prev[deviceId] || {}),
          [angleKey]: {
            imageUrl: resolvedUrl,
            createdAt: savedImage.created_at || new Date().toISOString(),
            imageId: savedImage.image_id || null,
          },
        },
      }));

      if (resolvedUrl) {
        setLocalPreviews((prev) => ({ ...prev, [angleKey]: null }));
      }

      const nextReady = Boolean(payload.ready_for_inspection_queue);
      setReadyOverride({ deviceId, value: nextReady });

      const angleLabel = REQUIRED_IMAGE_ANGLE_META[angleKey] || 'góc máy';
      if (payload.has_required_images) {
        message.success('Đã lưu đủ 4 ảnh góc — Thiết bị sẵn sàng vào hàng đợi kiểm định.');
      } else {
        message.success(`Đã lưu ảnh ${angleLabel.toLowerCase()}.`);
      }

      if (typeof onStatusChange === 'function') {
        onStatusChange(payload);
      }
    } catch (err) {
      const friendlyError =
        humanizeApiMessage(err.message) || 'Chưa tải được ảnh lên máy chủ. Hãy thử lại.';
      setSlotErrors((prev) => ({ ...prev, [angleKey]: friendlyError }));
    } finally {
      setUploadingAngles((prev) => ({ ...prev, [angleKey]: false }));
    }
  };

  const handleConfirmQueueClick = () => {
    if (!allUploaded) {
      const missingLabels = missingAngleKeys
        .map((key) => REQUIRED_IMAGE_ANGLE_META[key] || key)
        .join(', ');
      setConfirmAttemptError(
        `Chưa thể xác nhận vào hàng đợi kiểm định vì còn thiếu: ${missingLabels}.`,
      );
      return;
    }
    setConfirmAttemptError(null);
    setReadyOverride({ deviceId, value: true });
    message.success('Thiết bị đã đủ 4 ảnh góc và sẵn sàng cho Kỹ thuật viên nhận kiểm định.');
  };

  return (
    <section
      aria-label="Tải lên và xem trước 4 ảnh góc thiết bị"
      style={{
        display: 'flex',
        flexDirection: 'column',
        gap: 14,
      }}
    >
      <div
        style={{
          display: 'flex',
          flexWrap: 'wrap',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 10,
        }}
      >
        <div style={{ minWidth: 0 }}>
          <Typography.Title level={5} style={{ margin: 0, fontSize: 15, fontWeight: 600 }}>
            Ảnh hiện trạng 4 góc thiết bị
          </Typography.Title>
          <Typography.Text style={{ fontSize: 13, color: 'var(--text-secondary)' }}>
            Chọn hoặc kéo thả ảnh JPG, PNG, WEBP (tối đa 10 MB) đủ 4 góc để chuyển kiểm định.
          </Typography.Text>
        </div>

        <Tag
          color={allUploaded ? 'success' : 'orange'}
          style={{ margin: 0, fontWeight: 600, flexShrink: 0 }}
        >
          <span className="tabular-nums">{uploadedCount}/4 ảnh góc</span>
        </Tag>
      </div>

      <Progress
        percent={completionPercent}
        showInfo={false}
        size="small"
        strokeColor={allUploaded ? '#15803D' : '#0F766E'}
        railColor="#E2E8F0"
        aria-label={`Tiến độ tải ảnh 4 góc: ${uploadedCount} trên 4`}
      />

      <Alert
        type="info"
        showIcon
        icon={<ShieldCheck size={16} />}
        title="Lưu ý che thông tin cá nhân trước khi chụp"
        description="Không để lộ giấy tờ tùy thân, số điện thoại khách hàng hoặc mật khẩu màn hình trong khung ảnh."
      />

      {!canUploadByRole && canUploadStatus ? (
        <Alert
          type="warning"
          showIcon
          title="Tài khoản hiện tại chỉ xem ảnh hiện trạng"
          description="Vui lòng đăng nhập bằng tài khoản Nhân viên kinh doanh để tải lên hoặc bổ sung 4 ảnh góc."
        />
      ) : null}

      {!canUploadStatus ? (
        <Alert
          type="info"
          showIcon
          title="Hồ sơ đã chuyển sang giai đoạn sau tiếp nhận"
          description="Bộ ảnh góc ban đầu được giữ cố định để đối chiếu trong quá trình kiểm định."
        />
      ) : null}

      {confirmAttemptError ? (
        <Alert
          type="error"
          showIcon
          icon={<ShieldAlert size={16} />}
          role="alert"
          title="Chưa đủ điều kiện vào hàng đợi kiểm định"
          description={confirmAttemptError}
        />
      ) : null}

      {allUploaded && readyForQueue ? (
        <Alert
          type="success"
          showIcon
          icon={<CheckCircle2 size={16} />}
          title="Đã đủ 4 ảnh góc — Máy sẵn sàng kiểm định"
          description="Thiết bị đã xuất hiện trong hàng đợi kiểm định của Kỹ thuật viên."
        />
      ) : null}

      <div className="four-angle-grid">
        {REQUIRED_ANGLE_SLOTS.map((slot) => {
          const savedData = serverSlots[slot.key];
          const previewSrc = localPreviews[slot.key] || savedData?.imageUrl || '';
          const isUploading = Boolean(uploadingAngles[slot.key]);
          const isSavedOnServer = Boolean(savedData);
          const errorMsg = slotErrors[slot.key];
          const isBroken = Boolean(brokenImages[slot.key]);
          const isMissingHighlight = Boolean(confirmAttemptError && !isSavedOnServer);

          return (
            <div
              key={slot.key}
              className={`angle-slot-card${draggingAngle === slot.key ? ' is-dragging' : ''}`}
              style={{
                borderColor: errorMsg || isMissingHighlight ? '#DC2626' : undefined,
              }}
              onDragOver={(event) => {
                if (!isInteractive) {
                  return;
                }
                event.preventDefault();
                if (draggingAngle !== slot.key) {
                  setDraggingAngle(slot.key);
                }
              }}
              onDragLeave={() => {
                if (draggingAngle === slot.key) {
                  setDraggingAngle(null);
                }
              }}
              onDrop={(event) => {
                if (!isInteractive) {
                  return;
                }
                event.preventDefault();
                setDraggingAngle(null);
                const droppedFile = event.dataTransfer?.files?.[0];
                if (droppedFile) {
                  handleFileUpload(slot.key, droppedFile);
                }
              }}
            >
              <div
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  gap: 8,
                  minWidth: 0,
                }}
              >
                <span style={{ fontWeight: 600, fontSize: 14, color: 'var(--text-primary)' }}>
                  {slot.label}
                </span>
                {isUploading ? (
                  <Tag color="processing" style={{ margin: 0, flexShrink: 0 }}>
                    Đang tải lên...
                  </Tag>
                ) : errorMsg ? (
                  <Tag color="error" style={{ margin: 0, flexShrink: 0 }}>
                    Tải thất bại
                  </Tag>
                ) : isSavedOnServer ? (
                  <Tag color="success" style={{ margin: 0, flexShrink: 0 }}>
                    Đã lưu
                  </Tag>
                ) : (
                  <Tag color={isMissingHighlight ? 'error' : 'default'} style={{ margin: 0, flexShrink: 0 }}>
                    Chưa có ảnh
                  </Tag>
                )}
              </div>

              <div className={`angle-preview-frame${previewSrc && !isBroken ? ' has-image' : ''}`}>
                {previewSrc && !isBroken ? (
                  <Image
                    src={previewSrc}
                    alt={`Ảnh ${slot.label.toLowerCase()} của thiết bị`}
                    style={{
                      width: '100%',
                      height: '100%',
                      objectFit: 'cover',
                      display: 'block',
                    }}
                    styles={{
                      root: { width: '100%', height: '100%' },
                    }}
                    preview={{
                      cover: 'Xem lớn',
                    }}
                    onError={() => {
                      setBrokenImages((prev) => ({ ...prev, [slot.key]: true }));
                    }}
                  />
                ) : (
                  <div
                    style={{
                      padding: 14,
                      textAlign: 'center',
                      display: 'flex',
                      flexDirection: 'column',
                      alignItems: 'center',
                      gap: 6,
                      color: 'var(--text-secondary)',
                    }}
                  >
                    {isBroken ? (
                      <>
                        <ShieldAlert size={22} color="#B45309" aria-hidden="true" />
                        <span style={{ fontSize: 12.5 }}>
                          Ảnh đã lưu nhưng chưa tải được bản xem trước.
                        </span>
                      </>
                    ) : (
                      <>
                        <Camera size={22} color="#64748B" aria-hidden="true" />
                        <span style={{ fontSize: 12.5, lineHeight: 1.4 }}>{slot.hint}</span>
                      </>
                    )}
                  </div>
                )}
              </div>

              {errorMsg ? (
                <div
                  role="alert"
                  style={{ fontSize: 12.5, color: '#DC2626', lineHeight: 1.4, overflowWrap: 'anywhere' }}
                >
                  {errorMsg}
                </div>
              ) : null}

              <input
                ref={(el) => {
                  fileInputRefs.current[slot.key] = el;
                }}
                type="file"
                accept="image/jpeg,image/png,image/webp,.jpg,.jpeg,.png,.webp"
                aria-label={`Chọn tệp ảnh ${slot.label}`}
                style={{ display: 'none' }}
                onChange={(event) => {
                  const chosen = event.target.files?.[0];
                  event.target.value = '';
                  if (chosen) {
                    handleFileUpload(slot.key, chosen);
                  }
                }}
              />

              {isInteractive ? (
                <Button
                  type={isSavedOnServer ? 'default' : 'primary'}
                  ghost={!isSavedOnServer}
                  loading={isUploading}
                  icon={
                    isSavedOnServer ? <RefreshCw size={14} /> : <ImagePlus size={14} />
                  }
                  onClick={() => fileInputRefs.current[slot.key]?.click()}
                  className="app-touch-target wrap-text-btn"
                  block
                >
                  {isSavedOnServer ? `Thay ảnh ${slot.label.toLowerCase()}` : `Chọn ảnh ${slot.label.toLowerCase()}`}
                </Button>
              ) : null}
            </div>
          );
        })}
      </div>

      {isInteractive ? (
        <div
          style={{
            display: 'flex',
            flexWrap: 'wrap',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: 10,
            paddingTop: 4,
          }}
        >
          <span style={{ fontSize: 13, color: 'var(--text-secondary)' }}>
            {allUploaded
              ? 'Cả 4 góc đã được lưu an toàn trên hệ thống.'
              : `Còn thiếu ${missingAngleKeys.length} ảnh góc bắt buộc trước khi kiểm định.`}
          </span>
          <Button
            type="primary"
            icon={allUploaded ? <CheckCircle2 size={15} /> : <Upload size={15} />}
            onClick={handleConfirmQueueClick}
            className="app-touch-target"
          >
            {allUploaded ? 'Đã xác nhận vào hàng đợi' : 'Xác nhận vào hàng đợi kiểm định'}
          </Button>
        </div>
      ) : null}
    </section>
  );
}
