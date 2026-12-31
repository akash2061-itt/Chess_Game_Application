import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { gameReplayPath, ROUTES } from '../app/routes'
import {
  formatDuration,
  formatRatingDelta,
  formatTermination,
  formatTimeControl,
} from '../features/chess/gameFormatters'
import { gamesApi } from '../services/gamesApi'

const TAB_ALL = 'all'
const TAB_FAVORITES = 'favorites'

export default function MatchHistoryPage() {
  const [games, setGames] = useState([])
  const [favoriteGames, setFavoriteGames] = useState([])
  const [activeTab, setActiveTab] = useState(TAB_ALL)
  const [errorMessage, setErrorMessage] = useState('')
  const [isLoading, setIsLoading] = useState(true)

  const loadHistory = useCallback(async () => {
    setIsLoading(true)
    setErrorMessage('')
    try {
      const [historyList, savedList] = await Promise.all([
        gamesApi.fetchMyGames(),
        gamesApi.fetchMyFavoriteGames(),
      ])
      setGames(historyList)
      setFavoriteGames(savedList)
    } catch (error) {
      setErrorMessage(error.message)
    } finally {
      setIsLoading(false)
    }
  }, [])

  useEffect(() => {
    loadHistory()
  }, [loadHistory])

  const handleDownloadPgn = async (gameId) => {
    try {
      await gamesApi.downloadGamePgn(gameId)
    } catch (error) {
      setErrorMessage(error.message)
    }
  }

  const handleToggleFavorite = async (game) => {
    setErrorMessage('')
    try {
      if (game.is_favorite) {
        await gamesApi.removeFavoriteGame(game.game_id)
      } else {
        await gamesApi.saveFavoriteGame(game.game_id)
      }
      await loadHistory()
    } catch (error) {
      setErrorMessage(error.message)
    }
  }

  const displayedGames = activeTab === TAB_FAVORITES ? favoriteGames : games

  return (
    <div>
      <div className="page-banner">
        <div className="page-banner-title">
          <span className="page-banner-icon" aria-hidden="true">📜</span>
          <div>
            <h2>Match History</h2>
            <p className="muted">Replay completed matches, bookmark favourites, and export PGNs.</p>
          </div>
        </div>
        <button type="button" className="btn btn-secondary" onClick={loadHistory}>
          Refresh
        </button>
      </div>

      <div className="card">
        <div className="section-header">
          <div className="row-actions" style={{ alignItems: 'center' }}>
            <button
              type="button"
              className={`btn ${activeTab === TAB_ALL ? '' : 'btn-secondary'}`}
              onClick={() => setActiveTab(TAB_ALL)}
            >
              All Games ({games.length})
            </button>
            <button
              type="button"
              className={`btn ${activeTab === TAB_FAVORITES ? '' : 'btn-secondary'}`}
              onClick={() => setActiveTab(TAB_FAVORITES)}
            >
              ★ Favourites ({favoriteGames.length})
            </button>
          </div>
        </div>

        {errorMessage && <div className="alert-error">{errorMessage}</div>}

        {isLoading ? (
          <p className="muted">Loading match history...</p>
        ) : displayedGames.length === 0 ? (
          activeTab === TAB_FAVORITES ? (
            <p className="muted">
              No favourite matches saved yet. Click Save on any completed game to bookmark it here.
            </p>
          ) : (
            <p className="muted">
              No completed games yet. <Link to={ROUTES.PLAY}>Play a game</Link> to build your history.
            </p>
          )
        ) : (
          <div className="table-scroll">
            <table className="table">
              <thead>
                <tr>
                  <th>Result</th>
                  <th>Players</th>
                  <th>Time Control</th>
                  <th>Rating Change</th>
                  <th>Moves</th>
                  <th>Duration</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {displayedGames.map((game) => (
                  <tr key={game.game_id}>
                    <td>
                      <span
                        className={`badge ${
                          game.personal_result === 'WIN'
                            ? 'badge-active'
                            : game.personal_result === 'LOSS'
                              ? 'badge-suspended'
                              : ''
                        }`}
                      >
                        {game.personal_result}
                      </span>{' '}
                      <span className="muted" style={{ fontSize: '0.8rem' }}>
                        ({formatTermination(game.termination)})
                      </span>
                    </td>
                    <td>
                      {game.player_color ? (
                        <>
                          {game.opponent?.username || 'Opponent'}{' '}
                          <span className="muted">({game.player_color})</span>
                        </>
                      ) : (
                        <>
                          {game.white_player?.username || 'White'} vs{' '}
                          {game.black_player?.username || 'Black'}
                        </>
                      )}
                    </td>
                    <td>
                      {formatTimeControl(
                        game.time_control_category,
                        game.initial_seconds,
                        game.increment_seconds
                      )}
                    </td>
                    <td>{formatRatingDelta(game.rating_delta)}</td>
                    <td>{Math.ceil(game.move_count / 2)}</td>
                    <td>{formatDuration(game.duration_seconds)}</td>
                    <td className="row-actions">
                      <button
                        type="button"
                        className={`btn ${game.is_favorite ? '' : 'btn-secondary'}`}
                        onClick={() => handleToggleFavorite(game)}
                      >
                        {game.is_favorite ? '★ Saved' : '☆ Save'}
                      </button>
                      <Link to={gameReplayPath(game.game_id)} className="btn btn-secondary">
                        Replay
                      </Link>
                      <button
                        type="button"
                        className="btn btn-secondary"
                        onClick={() => handleDownloadPgn(game.game_id)}
                      >
                        PGN
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  )
}
