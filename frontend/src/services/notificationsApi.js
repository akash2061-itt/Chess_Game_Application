import { apiRequest } from './api'
import { API_ENDPOINTS } from './endpoints'

export const notificationsApi = {
  fetchNotifications: () => apiRequest(API_ENDPOINTS.NOTIFICATIONS.LIST),
  markRead: (notificationId) =>
    apiRequest(API_ENDPOINTS.NOTIFICATIONS.READ(notificationId), { method: 'PATCH' }),
  markAllRead: () =>
    apiRequest(API_ENDPOINTS.NOTIFICATIONS.READ_ALL, { method: 'POST' }),
}
