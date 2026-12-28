import { apiRequest } from './api'
import { API_ENDPOINTS } from './endpoints'

export const chatApi = {
  fetchMessages: (gameId) => apiRequest(API_ENDPOINTS.CHAT.GAME_MESSAGES(gameId)),
  sendMessage: (gameId, content, messageType = 'TEXT') =>
    apiRequest(API_ENDPOINTS.CHAT.GAME_MESSAGES(gameId), {
      method: 'POST',
      body: { content, message_type: messageType },
    }),
}
