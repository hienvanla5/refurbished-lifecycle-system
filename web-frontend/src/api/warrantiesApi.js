import { apiClient } from './client';

export const warrantiesApi = {
  /**
   * Lấy danh sách kỹ thuật viên hoạt động kèm số phiếu bảo hành đang phụ trách.
   */
  listTechnicians(config = {}) {
    return apiClient.get('/api/v1/warranties/technicians', {
      skipGlobalErrorHandler: true,
      ...config,
    });
  },

  /**
   * Tra cứu hóa đơn & hạn bảo hành theo IMEI, mã QR, URL /trace/... hoặc mã hóa đơn.
   */
  lookupWarranty(query, config = {}) {
    return apiClient.get('/api/v1/warranties/lookup', {
      params: {
        query: String(query || '').trim(),
      },
      skipGlobalErrorHandler: true,
      ...config,
    });
  },

  /**
   * Lấy danh sách phiếu bảo hành phân trang kèm bộ đếm 5 trạng thái.
   */
  listTickets(
    {
      ticketStatus,
      openOnly = false,
      technicianId,
      unassignedOnly = false,
      deviceId,
      search,
      page = 1,
      pageSize = 20,
    } = {},
    config = {},
  ) {
    return apiClient.get('/api/v1/warranties/tickets', {
      params: {
        ticket_status: ticketStatus || undefined,
        open_only: openOnly ? true : undefined,
        technician_id: technicianId || undefined,
        unassigned_only: unassignedOnly ? true : undefined,
        device_id: deviceId || undefined,
        search: search?.trim() || undefined,
        page,
        page_size: pageSize,
      },
      ...config,
    });
  },

  /**
   * Tạo phiếu tiếp nhận bảo hành (SOLD -> IN_WARRANTY) và tùy chọn gán kỹ thuật viên.
   */
  createTicket(payload, config = {}) {
    return apiClient.post('/api/v1/warranties/tickets', payload, {
      skipGlobalErrorHandler: true,
      ...config,
    });
  },

  /**
   * Cập nhật tiến độ xử lý hoặc đóng phiếu bảo hành (trả máy về SOLD khi đóng).
   */
  updateTicketStatus(ticketId, payload, config = {}) {
    return apiClient.patch(
      `/api/v1/warranties/tickets/${encodeURIComponent(ticketId)}/status`,
      payload,
      {
        skipGlobalErrorHandler: true,
        ...config,
      },
    );
  },
};
