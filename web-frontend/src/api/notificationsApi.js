import { apiClient } from './client';

export const notificationsApi = {
  async listNotifications(
    { unreadOnly = false, notificationType, limit = 30 } = {},
    config = {},
  ) {
    const params = { limit };
    if (unreadOnly) {
      params.unread_only = true;
    }
    if (notificationType) {
      params.notification_type = notificationType;
    }
    return apiClient.get('/api/v1/notifications', {
      params,
      skipGlobalErrorHandler: true,
      ...config,
    });
  },

  async markNotificationRead(notificationId, config = {}) {
    return apiClient.patch(
      '/api/v1/notifications',
      {
        notification_id: notificationId,
        mark_all: false,
      },
      {
        skipGlobalErrorHandler: true,
        ...config,
      },
    );
  },

  async markAllNotificationsRead(config = {}) {
    return apiClient.patch(
      '/api/v1/notifications',
      {
        mark_all: true,
      },
      {
        skipGlobalErrorHandler: true,
        ...config,
      },
    );
  },
};
