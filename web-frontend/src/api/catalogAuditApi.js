import { apiClient } from './client';

export const catalogAuditApi = {
  /**
   * Lấy danh sách dòng máy & giá tham chiếu thị trường (GET /api/v1/device-models).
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
   * Thêm mới một dòng máy (POST /api/v1/device-models — ADMIN).
   */
  createDeviceModel(payload, config = {}) {
    return apiClient.post('/api/v1/device-models', payload, {
      skipGlobalErrorHandler: true,
      ...config,
    });
  },

  /**
   * Cập nhật dòng máy hoặc giá tham chiếu thị trường (PATCH /api/v1/device-models/{model_id} — ADMIN).
   */
  updateDeviceModel(modelId, payload, config = {}) {
    return apiClient.patch(`/api/v1/device-models/${encodeURIComponent(modelId)}`, payload, {
      skipGlobalErrorHandler: true,
      ...config,
    });
  },

  /**
   * Lấy danh mục 25 tiêu chí kiểm định (GET /api/v1/criteria).
   */
  listCriteria({ groupName, isCritical } = {}, config = {}) {
    return apiClient.get('/api/v1/criteria', {
      params: {
        group_name: groupName || undefined,
        is_critical: typeof isCritical === 'boolean' ? isCritical : undefined,
      },
      ...config,
    });
  },

  /**
   * Cập nhật khung điểm hoặc tiêu chuẩn đạt cho 1 tiêu chí (PATCH /api/v1/criteria/{criteria_id} — ADMIN).
   */
  updateCriterion(criteriaId, payload, config = {}) {
    return apiClient.patch(`/api/v1/criteria/${encodeURIComponent(criteriaId)}`, payload, {
      skipGlobalErrorHandler: true,
      ...config,
    });
  },

  /**
   * Tra cứu nhật ký thao tác hệ thống phân trang & lọc đa tiêu chí (GET /api/v1/audit-logs — ADMIN).
   */
  listAuditLogs(
    { action, entityName, actorId, dateFrom, dateTo, search, page = 1, pageSize = 20 } = {},
    config = {},
  ) {
    return apiClient.get('/api/v1/audit-logs', {
      params: {
        action: action || undefined,
        entity_name: entityName || undefined,
        actor_id: actorId || undefined,
        date_from: dateFrom || undefined,
        date_to: dateTo || undefined,
        search: search?.trim() || undefined,
        page,
        page_size: pageSize,
      },
      ...config,
    });
  },
};
