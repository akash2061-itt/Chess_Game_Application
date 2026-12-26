import { apiRequest, getStoredToken } from './api'
import { API_ENDPOINTS } from './endpoints'

export const socialApi = {
  searchPlayers: (query = '') => {
    const encoded = query.trim() ? `?query=${encodeURIComponent(query.trim())}` : ''
    return apiRequest(`${API_ENDPOINTS.SOCIAL.PLAYERS}${encoded}`, {
      auth: Boolean(getStoredToken()),
    })
  },
  fetchPlayerProfile: (playerId) =>
    apiRequest(API_ENDPOINTS.SOCIAL.PLAYER_PROFILE(playerId), {
      auth: Boolean(getStoredToken()),
    }),
  fetchFriends: () => apiRequest(API_ENDPOINTS.SOCIAL.FRIENDS),
  sendFriendRequest: (addresseeId) =>
    apiRequest(API_ENDPOINTS.SOCIAL.FRIEND_REQUESTS, {
      method: 'POST',
      body: { addressee_id: addresseeId },
    }),
  respondFriendRequest: (requestId, action) =>
    apiRequest(API_ENDPOINTS.SOCIAL.FRIEND_REQUEST_DETAIL(requestId), {
      method: 'PATCH',
      body: { action },
    }),
  removeFriend: (friendId) =>
    apiRequest(API_ENDPOINTS.SOCIAL.REMOVE_FRIEND(friendId), { method: 'DELETE' }),
  blockPlayer: (playerId) =>
    apiRequest(API_ENDPOINTS.SOCIAL.BLOCK_PLAYER(playerId), { method: 'POST' }),
  fetchInvitations: () => apiRequest(API_ENDPOINTS.SOCIAL.INVITATIONS),
  sendGameInvitation: (gameId, recipientId) =>
    apiRequest(API_ENDPOINTS.SOCIAL.CREATE_GAME_INVITATION(gameId), {
      method: 'POST',
      body: { recipient_id: recipientId },
    }),
  respondGameInvitation: (invitationId, action) =>
    apiRequest(API_ENDPOINTS.SOCIAL.INVITATION_DETAIL(invitationId), {
      method: 'PATCH',
      body: { action },
    }),
}
