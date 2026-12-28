import { DEFAULT_INCREMENT_SECONDS, DEFAULT_INITIAL_SECONDS } from '../../app/constants'
import { gamesApi } from '../../services/gamesApi'
import { socialApi } from '../../services/socialApi'

export async function createFriendChallenge({
  friendId,
  initialSeconds = DEFAULT_INITIAL_SECONDS,
  incrementSeconds = DEFAULT_INCREMENT_SECONDS,
  isRated = false,
}) {
  const createdGame = await gamesApi.createGame({
    game_mode: 'PRIVATE',
    is_rated: Boolean(isRated),
    time_control: {
      initial_seconds: Number(initialSeconds),
      increment_seconds: Number(incrementSeconds),
    },
  })
  await socialApi.sendGameInvitation(createdGame.game_id, friendId)
  return createdGame
}
