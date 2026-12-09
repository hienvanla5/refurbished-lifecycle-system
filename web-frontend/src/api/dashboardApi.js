import { apiClient } from './client';

export const dashboardApi = {
  /**
   * Tổng hợp KPI vận hành, tỷ lệ lỗi các nhóm kiểm định, doanh thu & tồn kho thấp (ADMIN).
   */
  getStats({ dateFrom, dateTo, lowStockLimit = 20 } = {}, config = {}) {
    return apiClient.get('/api/v1/dashboard/stats', {
      params: {
        date_from: dateFrom || undefined,
        date_to: dateTo || undefined,
        low_stock_limit: lowStockLimit,
      },
      ...config,
    });
  },
};
