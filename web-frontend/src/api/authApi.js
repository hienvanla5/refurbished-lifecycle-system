import { apiClient } from './client';

export const authApi = {
  /**
   * Đăng nhập Web Dashboard (ADMIN / SALESPERSON).
   * Gửi kèm client_platform='WEB' để Backend chặn TECHNICIAN đăng nhập nhầm nền tảng.
   */
  login({ username, password }) {
    return apiClient.post(
      '/api/v1/auth/login',
      {
        username,
        password,
        client_platform: 'WEB',
      },
      {
        skipAuth: true,
        skipAuthRedirect: true,
        skipGlobalErrorHandler: true,
      },
    );
  },

  /**
   * Xác thực token hiện tại và lấy thông tin nhân sự đang đăng nhập.
   */
  getCurrentUser() {
    return apiClient.get('/api/v1/auth/me', {
      skipGlobalErrorHandler: true,
    });
  },

  /**
   * Kiểm tra nhanh sức khỏe hệ thống (tùy chọn kiểm tra PostgreSQL).
   */
  getHealth(checkDb = false) {
    return apiClient.get('/api/v1/health', {
      params: checkDb ? { check_db: true } : undefined,
      skipAuth: true,
      skipAuthRedirect: true,
      skipGlobalErrorHandler: true,
    });
  },
};
