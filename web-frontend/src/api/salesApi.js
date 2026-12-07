import { apiClient } from './client';

export const salesApi = {
  /**
   * Lập hóa đơn bán lẻ (READY_FOR_SALE -> SOLD) & kích hoạt bảo hành theo hạng (POST /api/v1/sales/invoices).
   */
  createInvoice(payload, config = {}) {
    return apiClient.post('/api/v1/sales/invoices', payload, {
      skipGlobalErrorHandler: true,
      ...config,
    });
  },

  /**
   * Lấy danh sách hóa đơn bán lẻ phân trang kèm tổng doanh thu.
   */
  listInvoices({ search, paymentMethod, page = 1, pageSize = 20 } = {}, config = {}) {
    return apiClient.get('/api/v1/sales/invoices', {
      params: {
        search: search?.trim() || undefined,
        payment_method: paymentMethod || undefined,
        page,
        page_size: pageSize,
      },
      ...config,
    });
  },

  /**
   * Lấy chi tiết một hóa đơn bán lẻ theo invoice_id.
   */
  getInvoiceDetail(invoiceId, config = {}) {
    return apiClient.get(`/api/v1/sales/invoices/${encodeURIComponent(invoiceId)}`, {
      skipGlobalErrorHandler: true,
      ...config,
    });
  },
};
