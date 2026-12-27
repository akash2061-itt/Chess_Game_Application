import { apiRequest, getStoredToken } from './api'
import { API_ENDPOINTS } from './endpoints'

export const tournamentsApi = {
  fetchTournaments: (statusFilter = '') => {
    const query = statusFilter ? `?status=${encodeURIComponent(statusFilter)}` : ''
    return apiRequest(`${API_ENDPOINTS.TOURNAMENTS.LIST_CREATE}${query}`, {
      auth: Boolean(getStoredToken()),
    })
  },
  fetchTournament: (tournamentId) =>
    apiRequest(API_ENDPOINTS.TOURNAMENTS.DETAIL(tournamentId), {
      auth: Boolean(getStoredToken()),
    }),
  createTournament: (payload) =>
    apiRequest(API_ENDPOINTS.TOURNAMENTS.LIST_CREATE, {
      method: 'POST',
      body: payload,
    }),
  register: (tournamentId) =>
    apiRequest(API_ENDPOINTS.TOURNAMENTS.REGISTER(tournamentId), { method: 'POST' }),
  unregister: (tournamentId) =>
    apiRequest(API_ENDPOINTS.TOURNAMENTS.REGISTER(tournamentId), { method: 'DELETE' }),
  startTournament: (tournamentId) =>
    apiRequest(API_ENDPOINTS.TOURNAMENTS.START(tournamentId), { method: 'POST' }),
  recordResult: (tournamentId, pairingId, result) =>
    apiRequest(API_ENDPOINTS.TOURNAMENTS.PAIRING_RESULT(tournamentId, pairingId), {
      method: 'POST',
      body: { result },
    }),
  fetchMessages: (tournamentId) =>
    apiRequest(API_ENDPOINTS.TOURNAMENTS.MESSAGES(tournamentId), {
      auth: Boolean(getStoredToken()),
    }),
  postMessage: (tournamentId, content) =>
    apiRequest(API_ENDPOINTS.TOURNAMENTS.MESSAGES(tournamentId), {
      method: 'POST',
      body: { content },
    }),
}
