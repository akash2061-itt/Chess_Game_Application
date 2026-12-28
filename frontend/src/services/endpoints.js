export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api'

export const API_ENDPOINTS = {
  AUTH: {
    REGISTER: '/auth/register',
    LOGIN: '/auth/login',
    LOGOUT: '/auth/logout',
    CHANGE_PASSWORD: '/auth/change-password',
  },
  USERS: {
    ME: '/users/me',
  },
  REPORTS: {
    CREATE: '/reports',
    MINE: '/reports/mine',
  },
  ADMIN: {
    REPORTS: '/admin/reports',
    REPORT_DETAIL: (reportId) => `/admin/reports/${reportId}`,
    USERS: '/admin/users',
    SUSPEND_USER: (userId) => `/admin/users/${userId}/suspend`,
    RESTORE_USER: (userId) => `/admin/users/${userId}/restore`,
  },
}
