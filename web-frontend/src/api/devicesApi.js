import { apiClient } from './client';

export const devicesApi = {
  /**
   * Lấy danh mục dòng máy từ PostgreSQL phục vụ form tiếp nhận BM-01.
   */
  listDeviceModels({ deviceType, search } = {}, config = {}) {
    return apiClient.get('/api/v1/device-models', {
      params: {
        device_type: deviceType || undefined,
        search: search?.trim() || undefined,
      },
      ...config,
    });
  },

  /**
   * Tạo hồ sơ tiếp nhận thiết bị cũ BM-01 (POST /api/v1/devices/receive).
   * Tắt global toast mặc định để form hiển thị lỗi 409/422 ngay tại trường bị lỗi.
   */
  receiveDevice(payload, config = {}) {
    return apiClient.post('/api/v1/devices/receive', payload, {
      skipGlobalErrorHandler: true,
      ...config,
    });
  },

  /**
   * Truy vấn danh sách thiết bị phân trang (hỗ trợ lọc trạng thái/nhóm giai đoạn & sắp xếp).
   */
  listDevices(
    {
      status,
      statuses,
      search,
      readyForInspectionQueue,
      sortBy,
      sortDir,
      page = 1,
      pageSize = 25,
    } = {},
    config = {},
  ) {
    const params = new URLSearchParams();
    if (status) {
      params.append('status', status);
    }
    if (Array.isArray(statuses) && statuses.length > 0) {
      statuses.forEach((st) => {
        if (st) {
          params.append('statuses', st);
        }
      });
    }
    if (search?.trim()) {
      params.append('search', search.trim());
    }
    if (readyForInspectionQueue) {
      params.append('ready_for_inspection_queue', 'true');
    }
    if (sortBy) {
      params.append('sort_by', sortBy);
    }
    if (sortDir) {
      params.append('sort_dir', sortDir);
    }
    params.append('page', String(page));
    params.append('page_size', String(pageSize));

    return apiClient.get('/api/v1/devices', {
      params,
      ...config,
    });
  },

  /**
   * Lấy chi tiết hồ sơ thiết bị, ảnh, PII đã masking và timeline vòng đời.
   */
  getDeviceDetail(deviceId, config = {}) {
    return apiClient.get(`/api/v1/devices/${encodeURIComponent(deviceId)}`, config);
  },

  /**
   * Tải ảnh thiết bị qua multipart/form-data (POST /api/v1/devices/{id}/images).
   */
  uploadDeviceImage(deviceId, { imageType, file, confirmQueue = false }, config = {}) {
    const formData = new FormData();
    formData.append('image_type', imageType);
    formData.append('file', file);
    formData.append('confirm_queue', confirmQueue ? 'true' : 'false');
    return apiClient.post(
      `/api/v1/devices/${encodeURIComponent(deviceId)}/images`,
      formData,
      {
        skipGlobalErrorHandler: true,
        timeout: 30000,
        ...config,
      },
    );
  },

  /**
   * Lấy dữ liệu & ảnh tem QR PNG chỉ đọc từ Backend (GET /api/v1/devices/{id}/qr-label).
   */
  getQrLabel(deviceId, config = {}) {
    return apiClient.get(`/api/v1/devices/${encodeURIComponent(deviceId)}/qr-label`, {
      skipGlobalErrorHandler: true,
      ...config,
    });
  },

  /**
   * Xác nhận đã dán tem QR — chuyển LOCKED -> READY_FOR_SALE (POST /api/v1/devices/{id}/mark-ready).
   */
  markDeviceReady(deviceId, { note } = {}, config = {}) {
    const body = note && String(note).trim() ? { note: String(note).trim() } : {};
    return apiClient.post(
      `/api/v1/devices/${encodeURIComponent(deviceId)}/mark-ready`,
      body,
      {
        skipGlobalErrorHandler: true,
        ...config,
      },
    );
  },

  /**
   * Quản trị viên nhả khóa máy kẹt kiểm định về hàng đợi (POST /api/v1/devices/{id}/release-inspection).
   */
  releaseInspection(deviceId, { reason } = {}, config = {}) {
    const body = reason && String(reason).trim() ? { reason: String(reason).trim() } : {};
    return apiClient.post(
      `/api/v1/devices/${encodeURIComponent(deviceId)}/release-inspection`,
      body,
      {
        skipGlobalErrorHandler: true,
        ...config,
      },
    );
  },
};
