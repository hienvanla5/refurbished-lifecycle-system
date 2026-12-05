import { apiClient } from './client';

export const inspectionsApi = {
  /**
   * Lấy chi tiết phiếu kiểm định BM-02, 25 tiêu chí đánh giá & linh kiện đề xuất.
   */
  getInspectionDetail(recordId, config = {}) {
    return apiClient.get(`/api/v1/inspections/${encodeURIComponent(recordId)}`, config);
  },

  /**
   * Ghi nhận thỏa thuận giá thu mua với người bán tại Cổng 2 (PATCH /seller-decision).
   * Tắt global toast mặc định để panel hiển thị lỗi xung đột trạng thái 409/422 tại chỗ.
   */
  submitSellerDecision(recordId, { sellerAgreed, note } = {}, config = {}) {
    return apiClient.patch(
      `/api/v1/inspections/${encodeURIComponent(recordId)}/seller-decision`,
      {
        seller_agreed: Boolean(sellerAgreed),
        note: note?.trim() ? note.trim() : null,
      },
      {
        skipGlobalErrorHandler: true,
        ...config,
      },
    );
  },

  /**
   * Duyệt xuất kho linh kiện nguyên tử tại Cổng 3 (POST /approve-parts).
   * Tắt global toast mặc định để UI hiển thị lỗi tồn kho 409 hoặc trạng thái tại chỗ.
   */
  approveParts(recordId, { items, note } = {}, config = {}) {
    const payload = {
      note: note?.trim() ? note.trim() : null,
    };
    if (Array.isArray(items) && items.length > 0) {
      payload.items = items;
    }
    return apiClient.post(
      `/api/v1/inspections/${encodeURIComponent(recordId)}/approve-parts`,
      payload,
      {
        skipGlobalErrorHandler: true,
        ...config,
      },
    );
  },

  /**
   * Admin chốt giá bán lẻ cuối cùng & khóa bất biến phiếu kiểm định (POST /lock, BR-04, BR-06).
   * Tắt global toast mặc định để Modal khóa hiển thị lỗi 409/422 tại chỗ và giữ nguyên giá trị nhập.
   */
  lockInspection(recordId, { finalRetailPrice, note } = {}, config = {}) {
    return apiClient.post(
      `/api/v1/inspections/${encodeURIComponent(recordId)}/lock`,
      {
        final_retail_price: Number(finalRetailPrice),
        note: note?.trim() ? note.trim() : null,
      },
      {
        skipGlobalErrorHandler: true,
        ...config,
      },
    );
  },
};
