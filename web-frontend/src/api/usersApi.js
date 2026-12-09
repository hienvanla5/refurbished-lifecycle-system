import { apiClient } from './client';

export const usersApi = {
  /**
   * Lấy danh sách tài khoản nhân sự có phân trang & bộ lọc vai trò/trạng thái (ADMIN).
   */
  listUsers({ role, isActive, search, page = 1, pageSize = 20 } = {}, config = {}) {
    return apiClient.get('/api/v1/users', {
      params: {
        role: role || undefined,
        is_active: typeof isActive === 'boolean' ? isActive : undefined,
        search: search?.trim() || undefined,
        page,
        page_size: pageSize,
      },
      ...config,
    });
  },

  /**
   * Lấy chi tiết một tài khoản nhân sự theo mã định danh (ADMIN).
   */
  getUserDetail(userId, config = {}) {
    return apiClient.get(`/api/v1/users/${encodeURIComponent(userId)}`, config);
  },

  /**
   * Tạo tài khoản nhân sự mới (POST /api/v1/users — ADMIN).
   */
  createUser(payload, config = {}) {
    return apiClient.post('/api/v1/users', payload, {
      skipGlobalErrorHandler: true,
      ...config,
    });
  },

  /**
   * Cập nhật họ tên, vai trò, khóa/mở khóa hoặc đặt lại mật khẩu nhân sự (PATCH /api/v1/users/{id}).
   */
  updateUser(userId, payload, config = {}) {
    return apiClient.patch(`/api/v1/users/${encodeURIComponent(userId)}`, payload, {
      skipGlobalErrorHandler: true,
      ...config,
    });
  },
};
