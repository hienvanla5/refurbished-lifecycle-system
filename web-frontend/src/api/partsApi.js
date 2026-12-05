import { apiClient } from './client';

export const partsApi = {
  /**
   * Truy vấn danh sách linh kiện kho có phân trang & bộ lọc tồn kho / dòng máy.
   */
  listParts(
    {
      modelId,
      category,
      lowStockOnly,
      outOfStockOnly,
      inStockOnly,
      search,
      page = 1,
      pageSize = 20,
    } = {},
    config = {},
  ) {
    return apiClient.get('/api/v1/parts', {
      params: {
        model_id: modelId || undefined,
        category: category || undefined,
        low_stock_only: lowStockOnly || undefined,
        out_of_stock_only: outOfStockOnly || undefined,
        in_stock_only: inStockOnly || undefined,
        search: search?.trim() || undefined,
        page,
        page_size: pageSize,
      },
      ...config,
    });
  },

  /**
   * Lấy chi tiết một linh kiện và danh sách dòng máy tương thích.
   */
  getPartDetail(partId, config = {}) {
    return apiClient.get(`/api/v1/parts/${encodeURIComponent(partId)}`, config);
  },

  /**
   * Tạo mới linh kiện kho (POST /api/v1/parts).
   */
  createPart(payload, config = {}) {
    return apiClient.post('/api/v1/parts', payload, {
      skipGlobalErrorHandler: true,
      ...config,
    });
  },

  /**
   * Cập nhật thông tin, đơn giá hoặc điều chỉnh tồn kho (PATCH /api/v1/parts/{part_id}).
   */
  updatePart(partId, payload, config = {}) {
    return apiClient.patch(`/api/v1/parts/${encodeURIComponent(partId)}`, payload, {
      skipGlobalErrorHandler: true,
      ...config,
    });
  },

  /**
   * Lấy danh sách ánh xạ dòng máy tương thích của một linh kiện.
   */
  listCompatibilities(partId, config = {}) {
    return apiClient.get(`/api/v1/parts/${encodeURIComponent(partId)}/compatibilities`, config);
  },

  /**
   * Gán 1 hoặc nhiều dòng máy tương thích cho linh kiện (POST /api/v1/parts/{part_id}/compatibilities).
   */
  assignCompatibilities(partId, payload, config = {}) {
    return apiClient.post(
      `/api/v1/parts/${encodeURIComponent(partId)}/compatibilities`,
      payload,
      {
        skipGlobalErrorHandler: true,
        ...config,
      },
    );
  },

  /**
   * Gỡ ánh xạ tương thích linh kiện - dòng máy.
   */
  deleteCompatibility(partId, { compatibilityId, modelId } = {}, config = {}) {
    return apiClient.delete(`/api/v1/parts/${encodeURIComponent(partId)}/compatibilities`, {
      params: {
        compatibility_id: compatibilityId || undefined,
        model_id: modelId || undefined,
      },
      skipGlobalErrorHandler: true,
      ...config,
    });
  },

  /**
   * Tra cứu toàn bộ lịch sử xuất kho và thay thế linh kiện theo IMEI 15 số (không chứa PII).
   */
  getReplacementsByImei(imei, config = {}) {
    return apiClient.get(`/api/v1/devices/by-imei/${encodeURIComponent(imei)}/replacements`, {
      skipGlobalErrorHandler: true,
      ...config,
    });
  },
};
