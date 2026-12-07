import { apiClient } from './client';

export const publicApi = {
  /**
   * Tra cứu Hộ chiếu Sản phẩm Số công khai không cần JWT (GET /api/v1/public/trace/{qr_code}).
   * Luôn tắt auth header, không tự chuyển về Login nếu localStorage còn token cũ.
   */
  getTracePassport(qrCode, config = {}) {
    return apiClient.get(`/api/v1/public/trace/${encodeURIComponent(qrCode)}`, {
      skipAuth: true,
      skipAuthRedirect: true,
      skipGlobalErrorHandler: true,
      ...config,
    });
  },
};
