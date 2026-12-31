import { apiRequest } from './api'
import { API_ENDPOINTS } from './endpoints'

function buildQueryString(params) {
  const search = new URLSearchParams()
  Object.entries(params).forEach(([key, value]) => {
    if (value) {
      search.set(key, value)
    }
  })
  const encoded = search.toString()
  return encoded ? `?${encoded}` : ''
}

export const ratingsApi = {
  fetchMyStatistics: (category = '') =>
    apiRequest(`${API_ENDPOINTS.USERS.MY_STATISTICS}${buildQueryString({ category })}`),
  fetchLeaderboard: (period = 'global', category = '') =>
    apiRequest(
      `${API_ENDPOINTS.RATINGS.LEADERBOARD}${buildQueryString({ period, category })}`,
      { auth: false }
    ),
  fetchPlayerRating: (playerId, category = '') =>
    apiRequest(
      `${API_ENDPOINTS.RATINGS.PLAYER_RATING(playerId)}${buildQueryString({ category })}`,
      { auth: false }
    ),
}
