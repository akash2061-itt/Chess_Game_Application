import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { gameReplayPath, gameRoomPath, playerProfilePath, ROUTES } from '../app/routes'
import ChessBoard from '../components/ChessBoard'
import RatingChart, { SmoothSparkline } from '../components/RatingChart'
import TrophyShowcase from '../components/TrophyShowcase'
import { useAuth } from '../context/AuthContext'
import { useTheme } from '../context/ThemeContext'
import { APP_THEMES } from '../features/chess/appThemes'
import { BOARD_THEMES } from '../features/chess/boardThemes'
import { STARTING_FEN } from '../features/chess/fenUtils'
import { SEASON_MODES } from '../features/chess/seasonalThemes'
import { TIME_CONTROL_CATEGORIES } from '../features/chess/timeControlMeta'
import {
  formatRatingDelta,
  formatSignedDelta,
  formatTimeControl,
} from '../features/chess/gameFormatters'
import { createFriendChallenge } from '../features/social/challengeFriend'
import { authApi } from '../services/api'
import { gamesApi } from '../services/gamesApi'
import { ratingsApi } from '../services/ratingsApi'
import { socialApi } from '../services/socialApi'

const TAB_OVERVIEW = 'overview'
const TAB_GAMES = 'games'
const TAB_STATS = 'stats'
const TAB_FRIENDS = 'friends'
const TAB_AWARDS = 'awards'
const TAB_SETTINGS = 'settings'

const PROFILE_TABS = [
  { key: TAB_OVERVIEW, label: 'Overview' },
  { key: TAB_GAMES, label: 'Games' },
  { key: TAB_STATS, label: 'Stats' },
  { key: TAB_FRIENDS, label: 'Friends' },
  { key: TAB_AWARDS, label: 'Awards' },
  { key: TAB_SETTINGS, label: 'Settings' },
]

const STATS_FORMAT_OPTIONS = [
  { key: 'ALL', label: 'All Stats', icon: '📊', color: '#5ea8d8' },
  ...TIME_CONTROL_CATEGORIES,
]

const STATS_RANGE_OPTIONS = [
  { key: '7', label: '7 days', days: 7 },
  { key: '30', label: '30 days', days: 30 },
  { key: '90', label: '90 days', days: 90 },
  { key: '365', label: '1 year', days: 365 },
  { key: 'ALL', label: 'All Time', days: null },
]

const STATS_COLOR_OPTIONS = [
  { key: 'ALL', label: 'All Games' },
  { key: 'WHITE', label: 'White' },
  { key: 'BLACK', label: 'Black' },
]

const MS_PER_DAY = 86400000

function formatJoinedDate(isoString) {
  if (!isoString) {
    return '—'
  }
  return new Date(isoString).toLocaleDateString([], {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  })
}

function buildFormatSummaries(games) {
  const summaries = {}
  for (const card of TIME_CONTROL_CATEGORIES) {
    const formatGames = games.filter((game) => game.time_control_category === card.key)
    const wins = formatGames.filter((game) => game.personal_result === 'WIN').length
    const draws = formatGames.filter((game) => game.personal_result === 'DRAW').length
    const losses = formatGames.filter((game) => game.personal_result === 'LOSS').length
    const ratedHistory = formatGames.filter(
      (game) => game.new_rating !== null && game.new_rating !== undefined
    )
    const netDelta = ratedHistory.reduce((sum, game) => sum + (game.rating_delta || 0), 0)
    summaries[card.key] = {
      count: formatGames.length,
      wins,
      draws,
      losses,
      hasRatedGames: ratedHistory.length > 0,
      netDelta,
      history: ratedHistory,
    }
  }
  return summaries
}

function ProfileAvatar({ username, avatarUrl, size = 'lg' }) {
  const className = size === 'sm' ? 'prof-avatar-sm' : 'prof-avatar-lg'
  if (avatarUrl) {
    return <img src={avatarUrl} alt={username} className={className} />
  }
  return <div className={className}>{(username || '?').slice(0, 1).toUpperCase()}</div>
}

export default function ProfilePage() {
  const navigate = useNavigate()
  const { user, setUser } = useAuth()
  const {
    boardTheme,
    setBoardTheme,
    appTheme,
    setAppTheme,
    seasonMode,
    setSeasonMode,
    activeSeason,
    weatherTempC,
    weatherLoading,
    weatherError,
    syncLocalWeather,
    activeBoardThemeConfig,
    activeAppThemeConfig,
    activeSeasonConfig,
  } = useTheme()

  const [activeTab, setActiveTab] = useState(TAB_OVERVIEW)
  const [stats, setStats] = useState(null)
  const [games, setGames] = useState([])
  const [activeGames, setActiveGames] = useState([])
  const [friends, setFriends] = useState([])
  const [friendSearch, setFriendSearch] = useState('')
  const [statsFormat, setStatsFormat] = useState('ALL')
  const [statsRange, setStatsRange] = useState('90')
  const [statsColor, setStatsColor] = useState('ALL')
  const [errorMessage, setErrorMessage] = useState('')

  const [username, setUsername] = useState(user?.username || '')
  const [bio, setBio] = useState(user?.bio || '')
  const [country, setCountry] = useState(user?.country || '')
  const [avatarUrl, setAvatarUrl] = useState(user?.avatar_url || '')
  const [profileSuccessMessage, setProfileSuccessMessage] = useState('')
  const [profileErrorMessage, setProfileErrorMessage] = useState('')

  const [currentPassword, setCurrentPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [passwordSuccessMessage, setPasswordSuccessMessage] = useState('')
  const [passwordErrorMessage, setPasswordErrorMessage] = useState('')

  const loadProfileData = useCallback(async () => {
    try {
      const [statsData, myGames, liveGames, friendsPayload, freshUser] = await Promise.all([
        ratingsApi.fetchMyStatistics(),
        gamesApi.fetchMyGames(),
        gamesApi.fetchActiveGames(),
        socialApi.fetchFriends(),
        authApi.fetchCurrentUser(),
      ])
      setStats(statsData)
      setGames(myGames)
      setActiveGames(liveGames)
      setFriends(friendsPayload.friends || [])
      if (freshUser) {
        setUser(freshUser)
      }
    } catch (error) {
      setErrorMessage(error.message)
    }
  }, [setUser])

  useEffect(() => {
    loadProfileData()
  }, [loadProfileData])

  const filteredFriends = useMemo(() => {
    const query = friendSearch.trim().toLowerCase()
    if (!query) {
      return friends
    }
    return friends.filter((entry) => entry.player.username.toLowerCase().includes(query))
  }, [friends, friendSearch])

  const trophies = user?.trophies || []
  const formatSummaries = useMemo(() => buildFormatSummaries(games), [games])
  const achievements = stats?.achievements || []
  const lastRatingDelta = stats?.recent_history?.[0]?.rating_delta ?? null
  const activeThemePreview = activeBoardThemeConfig

  const selectedStatFormat = useMemo(
    () => STATS_FORMAT_OPTIONS.find((item) => item.key === statsFormat) || STATS_FORMAT_OPTIONS[0],
    [statsFormat]
  )

  const getFormatRating = useCallback(
    (category) =>
      user?.ratings?.[category] ??
      stats?.by_category?.[category]?.current_rating ??
      stats?.ratings?.[category] ??
      1200,
    [user, stats]
  )

  const friendsRankInfo = useMemo(() => {
    if (!user) {
      return { rank: 1, total: 1 }
    }
    const readScore = (player) => {
      if (statsFormat !== 'ALL') {
        return player.ratings?.[statsFormat] ?? 1200
      }
      return player.rating ?? 1200
    }
    const pool = [
      {
        id: user.id,
        rating:
          statsFormat !== 'ALL'
            ? getFormatRating(statsFormat)
            : stats?.current_rating ?? user.rating ?? 1200,
      },
      ...friends.map((entry) => ({
        id: entry.player.id,
        rating: readScore(entry.player),
      })),
    ].sort((a, b) => b.rating - a.rating)
    const rankIndex = pool.findIndex((entry) => entry.id === user.id)
    return {
      rank: rankIndex >= 0 ? rankIndex + 1 : 1,
      total: pool.length,
    }
  }, [user, friends, stats, statsFormat, getFormatRating])

  const filteredStatsData = useMemo(() => {
    const rangeOption = STATS_RANGE_OPTIONS.find((item) => item.key === statsRange)
    const cutoffMs = rangeOption?.days ? Date.now() - rangeOption.days * MS_PER_DAY : null

    const matchingGames = games.filter((game) => {
      if (statsFormat !== 'ALL' && game.time_control_category !== statsFormat) {
        return false
      }
      if (statsColor !== 'ALL' && game.player_color !== statsColor) {
        return false
      }
      if (cutoffMs !== null && game.ended_at) {
        const gameTimeMs = Date.parse(game.ended_at)
        if (!Number.isNaN(gameTimeMs) && gameTimeMs < cutoffMs) {
          return false
        }
      }
      return true
    })

    const wins = matchingGames.filter((game) => game.personal_result === 'WIN').length
    const draws = matchingGames.filter((game) => game.personal_result === 'DRAW').length
    const losses = matchingGames.filter((game) => game.personal_result === 'LOSS').length
    const total = matchingGames.length
    const winRate = total > 0 ? Math.round((wins / total) * 1000) / 10 : 0

    const ratedOrdered = [...matchingGames]
      .filter((game) => game.new_rating !== null && game.new_rating !== undefined)
      .reverse()

    const points = ratedOrdered.map((game) => ({
      id: game.game_id,
      timestampMs: game.ended_at ? Date.parse(game.ended_at) : Date.now(),
      rating: game.new_rating,
      delta: game.rating_delta,
      subtitle:
        statsFormat === 'ALL'
          ? `${game.time_control_category} · ${game.personal_result} vs ${game.opponent?.username || 'Opponent'}`
          : `${game.personal_result} vs ${game.opponent?.username || 'Opponent'}`,
    }))

    if (ratedOrdered.length > 0 && ratedOrdered[0].rating_delta !== null) {
      const firstRated = ratedOrdered[0]
      const firstTimeMs = firstRated.ended_at ? Date.parse(firstRated.ended_at) : Date.now()
      points.unshift({
        id: `start-${firstRated.game_id}`,
        timestampMs: firstTimeMs - 60000,
        rating: firstRated.new_rating - firstRated.rating_delta,
        delta: null,
        subtitle: 'Starting rating',
      })
    }

    const netDelta = ratedOrdered.reduce((sum, game) => sum + (game.rating_delta || 0), 0)
    const ratings = points.map((point) => point.rating)
    const categoryStats = statsFormat !== 'ALL' ? stats?.by_category?.[statsFormat] : null
    const latestRating =
      statsFormat !== 'ALL'
        ? getFormatRating(statsFormat)
        : points.length > 0
          ? points[points.length - 1].rating
          : stats?.current_rating ?? user?.rating ?? 1200
    const peakRating =
      ratings.length > 0
        ? Math.max(...ratings)
        : categoryStats?.peak_rating ?? stats?.peak_rating ?? latestRating
    const lowestRating =
      ratings.length > 0
        ? Math.min(...ratings)
        : categoryStats?.lowest_rating ?? stats?.lowest_rating ?? latestRating

    return {
      total,
      wins,
      draws,
      losses,
      winRate,
      netDelta,
      hasRated: ratedOrdered.length > 0,
      points,
      latestRating,
      peakRating,
      lowestRating,
    }
  }, [games, statsFormat, statsRange, statsColor, stats, user, getFormatRating])

  const handleProfileSave = async (event) => {
    event.preventDefault()
    setProfileSuccessMessage('')
    setProfileErrorMessage('')
    try {
      const updatedUser = await authApi.updateProfile({
        username,
        bio,
        country,
        avatar_url: avatarUrl,
      })
      setUser(updatedUser)
      setProfileSuccessMessage('Profile updated.')
    } catch (error) {
      setProfileErrorMessage(error.message)
    }
  }

  const handlePasswordSave = async (event) => {
    event.preventDefault()
    setPasswordSuccessMessage('')
    setPasswordErrorMessage('')
    try {
      await authApi.changePassword({
        current_password: currentPassword,
        new_password: newPassword,
      })
      setCurrentPassword('')
      setNewPassword('')
      setPasswordSuccessMessage('Password updated successfully.')
    } catch (error) {
      setPasswordErrorMessage(error.message)
    }
  }

  const handleChallenge = async (friendId) => {
    try {
      const game = await createFriendChallenge({ friendId })
      navigate(gameRoomPath(game.game_id))
    } catch (error) {
      setErrorMessage(error.message)
    }
  }

  const handleRemoveFriend = async (friendId) => {
    try {
      await socialApi.removeFriend(friendId)
      loadProfileData()
    } catch (error) {
      setErrorMessage(error.message)
    }
  }

  const renderGamesTable = (rows) => (
    <div style={{ overflowX: 'auto' }}>
      <table className="table">
        <thead>
          <tr>
            <th>Players</th>
            <th>Result</th>
            <th>Rating</th>
            <th>Format</th>
            <th />
          </tr>
        </thead>
        <tbody>
          {rows.map((game) => (
            <tr key={game.game_id}>
              <td>
                <strong>{user?.username}</strong> vs{' '}
                <span>{game.opponent?.username || 'Opponent'}</span>
              </td>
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
                </span>
              </td>
              <td className="muted">{formatRatingDelta(game.rating_delta)}</td>
              <td className="muted">
                {formatTimeControl(
                  game.time_control_category,
                  game.initial_seconds,
                  game.increment_seconds
                )}
              </td>
              <td>
                <div className="row-actions">
                  <Link
                    to={`${gameReplayPath(game.game_id)}?review=1`}
                    className="btn notification-small-btn"
                  >
                    Review
                  </Link>
                  <button
                    type="button"
                    className="btn btn-secondary notification-small-btn"
                    onClick={() => gamesApi.downloadGamePgn(game.game_id)}
                  >
                    PGN
                  </button>
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )

  return (
    <div className="prof-shell">
      <div className="prof-hero card">
        <div className="prof-hero-top">
          <ProfileAvatar username={user?.username} avatarUrl={user?.avatar_url} />
          <div className="prof-hero-info">
            <div className="prof-name-row">
              <h1 className="prof-username">{user?.username}</h1>
              {user?.country && <span className="badge">{user.country}</span>}
              <span className="badge badge-active">{user?.rating} Elo</span>
            </div>
            <p className="muted" style={{ margin: '0.2rem 0 0.5rem 0' }}>
              {user?.bio || 'Add a bio to share your favorite openings and chess goals.'}
            </p>
            <div className="prof-meta-row">
              <span>
                <strong>{formatJoinedDate(user?.date_joined)}</strong> Joined
              </span>
              <span>
                <strong>{friends.length}</strong> Friends
              </span>
              <span>
                <strong>{stats?.total_games ?? games.length}</strong> Games
              </span>
              <span>
                <strong>{trophies.length}</strong> Trophies
              </span>
              <span className="prof-online-dot">Online now</span>
            </div>
          </div>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => setActiveTab(TAB_SETTINGS)}
          >
            Edit Profile
          </button>
        </div>

        <div className="prof-tabs">
          {PROFILE_TABS.map((tab) => (
            <button
              key={tab.key}
              type="button"
              className={`tourn-tab-btn ${activeTab === tab.key ? 'tourn-tab-active' : ''}`}
              onClick={() => setActiveTab(tab.key)}
            >
              {tab.label}
            </button>
          ))}
        </div>
      </div>

      {errorMessage && <div className="alert-error">{errorMessage}</div>}

      {activeTab === TAB_OVERVIEW && (
        <div className="prof-layout">
          <div className="prof-main-col">
            <div className="prof-rating-grid">
              {TIME_CONTROL_CATEGORIES.map((card) => {
                const summary = formatSummaries[card.key]
                const formatRating = getFormatRating(card.key)
                return (
                  <div
                    key={card.key}
                    className="prof-rating-card"
                    style={{ cursor: 'pointer' }}
                    onClick={() => {
                      setStatsFormat(card.key)
                      setActiveTab(TAB_STATS)
                    }}
                  >
                    <div className="prof-rating-head">
                      <span style={{ color: card.color, fontSize: '1.25rem' }}>{card.icon}</span>
                      <div>
                        <div className="muted" style={{ fontSize: '0.76rem' }}>
                          {card.label}
                        </div>
                        <strong style={{ fontSize: '1.25rem' }}>{formatRating}</strong>
                      </div>
                      {summary.hasRatedGames && (
                        <span
                          className={
                            summary.netDelta > 0
                              ? 'gameover-delta-positive'
                              : summary.netDelta < 0
                                ? 'gameover-delta-negative'
                                : 'muted'
                          }
                          style={{ marginLeft: 'auto', fontSize: '0.8rem' }}
                        >
                          {formatSignedDelta(summary.netDelta)}
                        </span>
                      )}
                    </div>
                    <div className="muted" style={{ fontSize: '0.74rem' }}>
                      {summary.count} {summary.count === 1 ? 'game' : 'games'} · {summary.wins}W{' '}
                      {summary.draws}D {summary.losses}L
                    </div>
                    <SmoothSparkline history={summary.history} color={card.color} />
                  </div>
                )
              })}
            </div>

            <div className="card">
              <div className="section-header" style={{ marginBottom: '0.5rem' }}>
                <h3 style={{ margin: 0 }}>Active Games ({activeGames.length})</h3>
                <Link to={ROUTES.PLAY} className="btn notification-small-btn">
                  Play
                </Link>
              </div>
              {activeGames.length === 0 ? (
                <p className="muted" style={{ margin: 0 }}>
                  You don&apos;t have active games right now.
                </p>
              ) : (
                <div className="social-list">
                  {activeGames.map((game) => (
                    <div key={game.game_id} className="social-row">
                      <span>
                        <strong>{game.white_player?.username || 'White'}</strong> vs{' '}
                        <strong>
                          {game.black_player?.username ||
                            (game.mode === 'AI' ? 'Computer AI' : 'Waiting...')}
                        </strong>
                      </span>
                      <Link to={gameRoomPath(game.game_id)} className="btn notification-small-btn">
                        Open
                      </Link>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="card">
              <div className="section-header" style={{ marginBottom: '0.5rem' }}>
                <h3 style={{ margin: 0 }}>Game History ({games.length})</h3>
                {games.length > 0 && (
                  <button
                    type="button"
                    className="btn btn-secondary notification-small-btn"
                    onClick={() => setActiveTab(TAB_GAMES)}
                  >
                    View All
                  </button>
                )}
              </div>
              {games.length === 0 ? (
                <p className="muted" style={{ margin: 0 }}>
                  No completed games yet.
                </p>
              ) : (
                renderGamesTable(games.slice(0, 6))
              )}
            </div>
          </div>

          <div className="side-column">
            <div className="card prof-side-highlight">
              <div style={{ fontSize: '1.25rem' }}>🏆</div>
              <div>
                <strong>
                  {stats?.current_rating ?? user?.rating} Elo
                  {lastRatingDelta !== null && (
                    <span
                      className={
                        lastRatingDelta > 0
                          ? 'gameover-delta-positive'
                          : lastRatingDelta < 0
                            ? 'gameover-delta-negative'
                            : 'muted'
                      }
                      style={{ marginLeft: '0.4rem', fontSize: '0.82rem' }}
                    >
                      {formatSignedDelta(lastRatingDelta)}
                    </span>
                  )}
                </strong>
                <div className="muted" style={{ fontSize: '0.8rem' }}>
                  {trophies.length} {trophies.length === 1 ? 'Trophy' : 'Trophies'} ·{' '}
                  {stats?.wins || 0} Wins · {stats?.win_rate ?? 0}% Win Rate
                </div>
              </div>
            </div>

            <div className="card">
              <div className="section-header" style={{ marginBottom: '0.6rem' }}>
                <h4 style={{ margin: 0 }}>Your Theme</h4>
                <button
                  type="button"
                  className="notification-link-btn"
                  onClick={() => setActiveTab(TAB_SETTINGS)}
                >
                  Change
                </button>
              </div>
              <div className="prof-theme-preview">
                {[0, 1, 2, 3, 4, 5].map((index) => (
                  <span
                    key={index}
                    style={{
                      backgroundColor:
                        index % 2 === 0
                          ? activeThemePreview.lightSquare
                          : activeThemePreview.darkSquare,
                    }}
                  />
                ))}
              </div>
              <div className="muted" style={{ fontSize: '0.78rem', marginTop: '0.4rem' }}>
                Board: <strong>{activeThemePreview.label}</strong> · App:{' '}
                <strong>{activeAppThemeConfig.label}</strong> · Weather:{' '}
                <strong>
                  {activeSeasonConfig.icon} {activeSeasonConfig.label}
                  {weatherTempC !== null ? ` (${weatherTempC}°C)` : ''}
                </strong>
              </div>
            </div>

            <div className="card">
              <div className="section-header" style={{ marginBottom: '0.6rem' }}>
                <h4 style={{ margin: 0 }}>Friends ({friends.length})</h4>
                <button
                  type="button"
                  className="notification-link-btn"
                  onClick={() => setActiveTab(TAB_FRIENDS)}
                >
                  See All
                </button>
              </div>
              {friends.length === 0 ? (
                <p className="muted" style={{ margin: 0, fontSize: '0.84rem' }}>
                  No friends yet. <Link to={ROUTES.FRIENDS}>Find friends</Link>
                </p>
              ) : (
                <div className="prof-friends-grid">
                  {friends.slice(0, 8).map((entry) => (
                    <Link
                      key={entry.id}
                      to={playerProfilePath(entry.player.id)}
                      title={`${entry.player.username} (${entry.player.rating})`}
                    >
                      <ProfileAvatar
                        username={entry.player.username}
                        avatarUrl={entry.player.avatar_url}
                        size="sm"
                      />
                    </Link>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {activeTab === TAB_GAMES && (
        <div className="card">
          <h3 style={{ marginTop: 0 }}>All Completed Games ({games.length})</h3>
          {games.length === 0 ? (
            <p className="muted" style={{ margin: 0 }}>
              No completed games yet. <Link to={ROUTES.PLAY}>Play your first match</Link>.
            </p>
          ) : (
            renderGamesTable(games)
          )}
        </div>
      )}

      {activeTab === TAB_STATS && (
        <div className="prof-main-col">
          <div className="stats-toolbar card">
            <label className="stats-select-wrap">
              <span>{selectedStatFormat.icon}</span>
              <select
                value={statsFormat}
                onChange={(event) => setStatsFormat(event.target.value)}
                aria-label="Stats format"
              >
                {STATS_FORMAT_OPTIONS.map((option) => (
                  <option key={option.key} value={option.key}>
                    {option.label}
                  </option>
                ))}
              </select>
            </label>

            <label className="stats-select-wrap">
              <span>📅</span>
              <select
                value={statsRange}
                onChange={(event) => setStatsRange(event.target.value)}
                aria-label="Stats time range"
              >
                {STATS_RANGE_OPTIONS.map((option) => (
                  <option key={option.key} value={option.key}>
                    {option.label}
                  </option>
                ))}
              </select>
            </label>
          </div>

          <div className="card stats-chart-card">
            <div className="stats-chart-header">
              <div className="stats-chart-title">
                <span style={{ color: selectedStatFormat.color, fontSize: '1.5rem' }}>
                  {selectedStatFormat.icon}
                </span>
                <h2>{selectedStatFormat.label}</h2>
              </div>
              <div className="stats-chart-rating">
                <strong>{filteredStatsData.latestRating}</strong>
                {filteredStatsData.hasRated && (
                  <span
                    className={
                      filteredStatsData.netDelta > 0
                        ? 'gameover-delta-positive'
                        : filteredStatsData.netDelta < 0
                          ? 'gameover-delta-negative'
                          : 'muted'
                    }
                  >
                    {formatSignedDelta(filteredStatsData.netDelta)}
                  </span>
                )}
              </div>
            </div>

            <RatingChart
              points={filteredStatsData.points}
              color={selectedStatFormat.color}
            />

            <div className="stats-metrics-row">
              <div className="stats-metric-item">
                <span className="stats-metric-label">Friends Rank</span>
                <strong className="stats-metric-value">
                  #{friendsRankInfo.rank} / {friendsRankInfo.total}
                </strong>
              </div>
              <div className="stats-metric-item">
                <span className="stats-metric-label">Peak Rating</span>
                <strong className="stats-metric-value" style={{ color: '#81b64c' }}>
                  {filteredStatsData.peakRating}
                </strong>
              </div>
              <div className="stats-metric-item">
                <span className="stats-metric-label">Lowest Rating</span>
                <strong className="stats-metric-value">
                  {filteredStatsData.lowestRating}
                </strong>
              </div>
            </div>

            <div className="stats-color-pills">
              {STATS_COLOR_OPTIONS.map((option) => (
                <button
                  key={option.key}
                  type="button"
                  className={`stats-pill-btn ${statsColor === option.key ? 'stats-pill-active' : ''}`}
                  onClick={() => setStatsColor(option.key)}
                >
                  {option.label}
                </button>
              ))}
            </div>
          </div>

          <div className="card">
            <div className="section-header" style={{ marginBottom: '0.75rem' }}>
              <h3 style={{ margin: 0 }}>
                Game Breakdown ({filteredStatsData.total}{' '}
                {filteredStatsData.total === 1 ? 'game' : 'games'})
              </h3>
              <strong style={{ color: '#81b64c' }}>{filteredStatsData.winRate}% Win Rate</strong>
            </div>
            <div className="stats-wdl-bar">
              {filteredStatsData.total > 0 ? (
                <>
                  {filteredStatsData.wins > 0 && (
                    <span
                      className="stats-wdl-win"
                      style={{
                        width: `${(filteredStatsData.wins / filteredStatsData.total) * 100}%`,
                      }}
                    />
                  )}
                  {filteredStatsData.draws > 0 && (
                    <span
                      className="stats-wdl-draw"
                      style={{
                        width: `${(filteredStatsData.draws / filteredStatsData.total) * 100}%`,
                      }}
                    />
                  )}
                  {filteredStatsData.losses > 0 && (
                    <span
                      className="stats-wdl-loss"
                      style={{
                        width: `${(filteredStatsData.losses / filteredStatsData.total) * 100}%`,
                      }}
                    />
                  )}
                </>
              ) : (
                <span className="stats-wdl-draw" style={{ width: '100%' }} />
              )}
            </div>
            <div className="stats-wdl-legend">
              <span>
                <strong style={{ color: '#81b64c' }}>{filteredStatsData.wins}</strong> Won
              </span>
              <span>
                <strong>{filteredStatsData.draws}</strong> Drawn
              </span>
              <span>
                <strong style={{ color: '#fa412d' }}>{filteredStatsData.losses}</strong> Lost
              </span>
            </div>
          </div>
        </div>
      )}

      {activeTab === TAB_FRIENDS && (
        <div className="prof-layout">
          <div className="card">
            <div className="section-header" style={{ marginBottom: '0.75rem' }}>
              <h3 style={{ margin: 0 }}>Friends ({friends.length})</h3>
              <Link to={ROUTES.FRIENDS} className="btn notification-small-btn">
                Manage Requests
              </Link>
            </div>
            <input
              type="text"
              placeholder="Search friends by username..."
              value={friendSearch}
              onChange={(event) => setFriendSearch(event.target.value)}
              style={{ width: '100%', marginBottom: '0.85rem' }}
            />
            {filteredFriends.length === 0 ? (
              <p className="muted" style={{ margin: 0 }}>
                No matching friends found.
              </p>
            ) : (
              <div className="social-list">
                {filteredFriends.map((entry) => (
                  <div key={entry.id} className="social-row">
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem' }}>
                      <ProfileAvatar
                        username={entry.player.username}
                        avatarUrl={entry.player.avatar_url}
                        size="sm"
                      />
                      <div>
                        <Link to={playerProfilePath(entry.player.id)}>
                          <strong>{entry.player.username}</strong>
                        </Link>
                        <div className="muted" style={{ fontSize: '0.78rem' }}>
                          {entry.player.rating} Elo
                          {entry.player.country ? ` · ${entry.player.country}` : ''}
                        </div>
                      </div>
                    </div>
                    <div className="row-actions">
                      <button
                        type="button"
                        className="btn notification-small-btn"
                        onClick={() => handleChallenge(entry.player.id)}
                      >
                        Play
                      </button>
                      <button
                        type="button"
                        className="btn btn-secondary notification-small-btn"
                        onClick={() => handleRemoveFriend(entry.player.id)}
                      >
                        Remove
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="side-column">
            <div className="card">
              <div className="social-list">
                <Link to={ROUTES.FRIENDS} className="prof-quick-link">
                  <span>Find Friends</span>
                  <span>›</span>
                </Link>
                <Link to={ROUTES.PLAY} className="prof-quick-link">
                  <span>Challenge Link</span>
                  <span>›</span>
                </Link>
              </div>
            </div>

            <div className="card">
              <h4 style={{ marginTop: 0 }}>Top Friends</h4>
              {friends.length === 0 ? (
                <p className="muted" style={{ margin: 0, fontSize: '0.84rem' }}>
                  Add friends to see rankings.
                </p>
              ) : (
                TIME_CONTROL_CATEGORIES.slice(0, 3).map((card) => {
                  const ranked = [...friends]
                    .sort(
                      (a, b) =>
                        (b.player.ratings?.[card.key] ?? 1200) -
                        (a.player.ratings?.[card.key] ?? 1200)
                    )
                    .slice(0, 3)
                  return (
                    <div key={card.key} style={{ marginBottom: '0.85rem' }}>
                      <div
                        className="muted"
                        style={{ fontSize: '0.78rem', fontWeight: 700, marginBottom: '0.25rem' }}
                      >
                        <span style={{ color: card.color }}>{card.icon}</span> {card.label}
                      </div>
                      {ranked.map((entry, index) => (
                        <div key={`${card.key}-${entry.id}`} className="tourn-standing-row">
                          <div className="tourn-standing-left">
                            <span className="muted">#{index + 1}</span>
                            <strong>{entry.player.username}</strong>
                          </div>
                          <strong>{entry.player.ratings?.[card.key] ?? 1200}</strong>
                        </div>
                      ))}
                    </div>
                  )
                })
              )}
            </div>
          </div>
        </div>
      )}

      {activeTab === TAB_AWARDS && (
        <div className="prof-layout">
          <div className="prof-main-col">
            <div className="card">
              <h3 style={{ marginTop: 0 }}>
                Achievements ({achievements.filter((item) => item.unlocked).length}/
                {achievements.length})
              </h3>
              <div className="prof-achievements-grid">
                {achievements.map((item) => (
                  <div
                    key={item.key}
                    className={`prof-achievement-tile ${
                      item.unlocked ? '' : 'prof-achievement-locked'
                    }`}
                  >
                    <div
                      className="prof-achievement-icon"
                      style={{ backgroundColor: item.unlocked ? item.color : '#2e2c29' }}
                    >
                      {item.icon}
                    </div>
                    <strong style={{ fontSize: '0.86rem' }}>{item.title}</strong>
                    <span className="muted" style={{ fontSize: '0.74rem' }}>
                      {item.detail}
                    </span>
                  </div>
                ))}
              </div>
            </div>

            <TrophyShowcase trophies={trophies} />
          </div>

          <div className="side-column">
            <div className="card">
              <h4 style={{ marginTop: 0 }}>Awards Summary</h4>
              <div className="tourn-standing-row">
                <span>Achievements Unlocked</span>
                <strong>{achievements.filter((item) => item.unlocked).length}</strong>
              </div>
              <div className="tourn-standing-row">
                <span>Tournament E-Trophies</span>
                <strong>{trophies.length}</strong>
              </div>
              <div className="tourn-standing-row">
                <span>Total Wins</span>
                <strong>{stats?.wins || 0}</strong>
              </div>
            </div>
          </div>
        </div>
      )}

      {activeTab === TAB_SETTINGS && (
        <div>
          <div className="card">
            <div className="section-header" style={{ marginBottom: '0.75rem', flexWrap: 'wrap' }}>
              <div>
                <h2 style={{ margin: 0 }}>Theme &amp; Appearance</h2>
                <p className="muted" style={{ margin: '0.2rem 0 0', fontSize: '0.88rem' }}>
                  Changes save automatically and apply across every board, puzzle, replay, and page.
                </p>
              </div>
              <span className="badge badge-active">Auto-saved</span>
            </div>

            <div className="theme-settings-layout">
              <div className="theme-settings-controls">
                <div style={{ marginBottom: '1.25rem' }}>
                  <h4 style={{ margin: '0 0 0.6rem' }}>
                    App Theme ({Object.keys(APP_THEMES).length} styles)
                  </h4>
                  <div className="theme-swatch-grid">
                    {Object.entries(APP_THEMES).map(([themeKey, themeConfig]) => {
                      const isActive = appTheme === themeKey
                      return (
                        <button
                          key={themeKey}
                          type="button"
                          className={`theme-swatch-card ${isActive ? 'theme-swatch-active' : ''}`}
                          onClick={() => setAppTheme(themeKey)}
                        >
                          <div className="theme-ui-swatches">
                            <span style={{ backgroundColor: themeConfig.bg }} />
                            <span style={{ backgroundColor: themeConfig.surface }} />
                            <span style={{ backgroundColor: themeConfig.accent }} />
                          </div>
                          <span className="theme-swatch-label">{themeConfig.label}</span>
                        </button>
                      )
                    })}
                  </div>
                </div>

                <div>
                  <h4 style={{ margin: '0 0 0.6rem' }}>
                    Board Theme ({Object.keys(BOARD_THEMES).length} styles)
                  </h4>
                  <div className="theme-swatch-grid theme-board-grid">
                    {Object.entries(BOARD_THEMES).map(([themeKey, themeConfig]) => {
                      const isActive = boardTheme === themeKey
                      return (
                        <button
                          key={themeKey}
                          type="button"
                          className={`theme-swatch-card ${isActive ? 'theme-swatch-active' : ''}`}
                          onClick={() => setBoardTheme(themeKey)}
                        >
                          <div className="theme-mini-board">
                            <span style={{ backgroundColor: themeConfig.lightSquare }} />
                            <span style={{ backgroundColor: themeConfig.darkSquare }} />
                            <span style={{ backgroundColor: themeConfig.darkSquare }} />
                            <span style={{ backgroundColor: themeConfig.lightSquare }} />
                          </div>
                          <span className="theme-swatch-label">{themeConfig.label}</span>
                        </button>
                      )
                    })}
                  </div>
                </div>
                <div style={{ marginTop: '1.25rem' }}>
                  <div className="section-header" style={{ marginBottom: '0.6rem', flexWrap: 'wrap' }}>
                    <h4 style={{ margin: 0 }}>Weather &amp; Season Background</h4>
                    <button
                      type="button"
                      className="btn btn-secondary notification-small-btn"
                      disabled={weatherLoading}
                      onClick={syncLocalWeather}
                    >
                      {weatherLoading ? 'Detecting...' : 'Detect Local Weather'}
                    </button>
                  </div>
                  {weatherError && (
                    <div className="alert-error" style={{ marginBottom: '0.65rem' }}>
                      {weatherError}
                    </div>
                  )}
                  <div className="theme-swatch-grid theme-season-grid">
                    {Object.entries(SEASON_MODES).map(([modeKey, modeConfig]) => {
                      const isActive = seasonMode === modeKey
                      return (
                        <button
                          key={modeKey}
                          type="button"
                          className={`theme-swatch-card ${isActive ? 'theme-swatch-active' : ''}`}
                          onClick={() => setSeasonMode(modeKey)}
                        >
                          <span className="theme-season-icon" aria-hidden="true">
                            {modeConfig.icon}
                          </span>
                          <span className="theme-swatch-label">{modeConfig.label}</span>
                        </button>
                      )
                    })}
                  </div>
                </div>
              </div>

              <div className="theme-preview-column">
                <h4 style={{ margin: '0 0 0.6rem' }}>Live Preview</h4>
                <div className="dash-board-frame">
                  <ChessBoard
                    fen={STARTING_FEN}
                    legalMoves={[]}
                    interactive={false}
                    boardTheme={boardTheme}
                    onMoveAttempt={() => {}}
                  />
                </div>
                <div className="muted" style={{ fontSize: '0.82rem', marginTop: '0.5rem' }}>
                  {activeAppThemeConfig.label} · {activeBoardThemeConfig.label}
                </div>
              </div>
            </div>
          </div>

          <div className="grid">
            <div className="card">
              <h2 style={{ marginTop: 0 }}>Edit Profile</h2>
            <p className="muted">
              Email: {user?.email} · Rating: <strong>{user?.rating}</strong> Elo
            </p>
            {profileErrorMessage && <div className="alert-error">{profileErrorMessage}</div>}
            {profileSuccessMessage && <div className="alert-success">{profileSuccessMessage}</div>}

            <form onSubmit={handleProfileSave}>
              <div className="form-group">
                <label htmlFor="profile-username">Username</label>
                <input
                  id="profile-username"
                  value={username}
                  onChange={(event) => setUsername(event.target.value)}
                  required
                  minLength={3}
                />
              </div>
              <div className="form-group">
                <label htmlFor="profile-country">Country</label>
                <input
                  id="profile-country"
                  value={country}
                  onChange={(event) => setCountry(event.target.value)}
                  placeholder="e.g. India, US"
                />
              </div>
              <div className="form-group">
                <label htmlFor="profile-avatar">Avatar URL</label>
                <input
                  id="profile-avatar"
                  type="url"
                  value={avatarUrl}
                  onChange={(event) => setAvatarUrl(event.target.value)}
                  placeholder="https://..."
                />
              </div>
              <div className="form-group">
                <label htmlFor="profile-bio">Bio</label>
                <textarea
                  id="profile-bio"
                  rows={3}
                  value={bio}
                  onChange={(event) => setBio(event.target.value)}
                  placeholder="Favorite openings, chess goals..."
                />
              </div>
              <button type="submit" className="btn">
                Save Profile
              </button>
            </form>
          </div>

          <div className="card">
            <h2 style={{ marginTop: 0 }}>Change Password</h2>
            {passwordErrorMessage && <div className="alert-error">{passwordErrorMessage}</div>}
            {passwordSuccessMessage && <div className="alert-success">{passwordSuccessMessage}</div>}

            <form onSubmit={handlePasswordSave}>
              <div className="form-group">
                <label htmlFor="current-password">Current Password</label>
                <input
                  id="current-password"
                  type="password"
                  required
                  value={currentPassword}
                  onChange={(event) => setCurrentPassword(event.target.value)}
                />
              </div>
              <div className="form-group">
                <label htmlFor="new-password">New Password</label>
                <input
                  id="new-password"
                  type="password"
                  required
                  minLength={8}
                  value={newPassword}
                  onChange={(event) => setNewPassword(event.target.value)}
                />
              </div>
              <button type="submit" className="btn btn-secondary">
                Update Password
              </button>
            </form>
          </div>
          </div>
        </div>
      )}
    </div>
  )
}
