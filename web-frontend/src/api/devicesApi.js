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
   * Truy vấn danh sách thiết bị phân trang (dùng cho bảng theo dõi & danh sách gần đây).
   */
  listDevices(
    { status, search, readyForInspectionQueue, page = 1, pageSize = 20 } = {},
    config = {},
  ) {
    return apiClient.get('/api/v1/devices', {
      params: {
        status: status || undefined,
        search: search?.trim() || undefined,
        ready_for_inspection_queue: readyForInspectionQueue || undefined,
        page,
        page_size: pageSize,
      },
      ...config,
    });
  },

  /**
   * Lấy chi tiết hồ sơ thiết bị, ảnh, PII đã masking và timeline vòng đời.
   */
  getDeviceDetail(deviceId, config = {}) {
    return apiClient.get(`/api/v1/devices/${encodeURIComponent(deviceId)}`, config);
  },
};
