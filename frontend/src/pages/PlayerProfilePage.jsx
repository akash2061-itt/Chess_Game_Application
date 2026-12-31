import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { RELATIONSHIP_STATUS } from '../app/constants'
import { gameReplayPath, gameRoomPath, playerProfilePath, ROUTES } from '../app/routes'
import RatingChart, { SmoothSparkline } from '../components/RatingChart'
import TrophyShowcase from '../components/TrophyShowcase'
import { useAuth } from '../context/AuthContext'
import {
  formatRatingDelta,
  formatSignedDelta,
  formatTimeControl,
} from '../features/chess/gameFormatters'
import { TIME_CONTROL_CATEGORIES } from '../features/chess/timeControlMeta'
import { createFriendChallenge } from '../features/social/challengeFriend'
import { gamesApi } from '../services/gamesApi'
import { socialApi } from '../services/socialApi'

const TAB_OVERVIEW = 'overview'
const TAB_GAMES = 'games'
const TAB_STATS = 'stats'
const TAB_FRIENDS = 'friends'
const TAB_AWARDS = 'awards'

const TABS = [
  { key: TAB_OVERVIEW, label: 'Overview' },
  { key: TAB_GAMES, label: 'Games' },
  { key: TAB_STATS, label: 'Stats' },
  { key: TAB_FRIENDS, label: 'Friends' },
  { key: TAB_AWARDS, label: 'Awards' },
]

function ProfileAvatar({ username, avatarUrl, size = 'lg' }) {
  const className = size === 'sm' ? 'prof-avatar-sm' : 'prof-avatar-lg'
  if (avatarUrl) {
    return <img src={avatarUrl} alt={username} className={className} />
  }
  return <div className={className}>{(username || '?').slice(0, 1).toUpperCase()}</div>
}

function formatJoinedDate(isoString) {
  if (!isoString) {
    return '—'
  }
  return new Date(isoString).toLocaleDateString(undefined, {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  })
}

export default function PlayerProfilePage() {
  const { playerId } = useParams()
  const navigate = useNavigate()
  const { user } = useAuth()
  const [profile, setProfile] = useState(null)
  const [activeTab, setActiveTab] = useState(TAB_OVERVIEW)
  const [statsFormat, setStatsFormat] = useState('ALL')
  const [showMoreMenu, setShowMoreMenu] = useState(false)
  const [errorMessage, setErrorMessage] = useState('')
  const [statusMessage, setStatusMessage] = useState('')

  const loadProfile = useCallback(async () => {
    setErrorMessage('')
    try {
      const data = await socialApi.fetchPlayerProfile(playerId)
      setProfile(data)
    } catch (error) {
      setErrorMessage(error.message)
    }
  }, [playerId])

  useEffect(() => {
    setActiveTab(TAB_OVERVIEW)
    setShowMoreMenu(false)
    loadProfile()
  }, [loadProfile])

  const handleAddFriend = async () => {
    setErrorMessage('')
    setStatusMessage('')
    try {
      await socialApi.sendFriendRequest(Number(playerId))
      setStatusMessage('Friend request sent.')
      await loadProfile()
    } catch (error) {
      setErrorMessage(error.message)
    }
  }

  const handleRemoveFriend = async () => {
    setErrorMessage('')
    setStatusMessage('')
    try {
      await socialApi.removeFriend(Number(playerId))
      setStatusMessage('Removed from friends.')
      await loadProfile()
    } catch (error) {
      setErrorMessage(error.message)
    }
  }

  const handleChallenge = async () => {
    setErrorMessage('')
    try {
      const createdGame = await createFriendChallenge({
        friendId: Number(playerId),
        isRated: false,
      })
      navigate(gameRoomPath(createdGame.game_id))
    } catch (error) {
      setErrorMessage(error.message)
    }
  }

  const handleBlock = async () => {
    setShowMoreMenu(false)
    setErrorMessage('')
    try {
      await socialApi.blockPlayer(Number(playerId))
      setStatusMessage('Player blocked.')
      await loadProfile()
    } catch (error) {
      setErrorMessage(error.message)
    }
  }

  const ratingCards = useMemo(() => {
    if (!profile) {
      return []
    }
    const history = profile.rating_history || []
    return TIME_CONTROL_CATEGORIES.map((category) => {
      const catHistory = history.filter((item) => item.time_control_category === category.key)
      const latestDelta = catHistory[0]?.rating_delta ?? null
      return {
        ...category,
        rating: profile.ratings?.[category.key] ?? profile.rating,
        delta: latestDelta,
        history: catHistory,
      }
    })
  }, [profile])

  const chartPoints = useMemo(() => {
    if (!profile) {
      return []
    }
    const history = (profile.rating_history || []).filter(
      (item) => statsFormat === 'ALL' || item.time_control_category === statsFormat
    )
    return [...history].reverse().map((entry) => ({
      timestampMs: new Date(entry.recorded_at).getTime(),
      rating: entry.new_rating,
      delta: entry.rating_delta,
    }))
  }, [profile, statsFormat])

  if (!profile) {
    return (
      <div className="card">
        {errorMessage ? (
          <div className="alert-error">{errorMessage}</div>
        ) : (
          <p className="muted" style={{ margin: 0 }}>
            Loading profile...
          </p>
        )}
      </div>
    )
  }

  const isOwnProfile = user && Number(user.id) === Number(profile.id)
  const isBlocked =
    profile.relationship_status === RELATIONSHIP_STATUS.BLOCKED ||
    profile.relationship_status === RELATIONSHIP_STATUS.BLOCKED_BY_ME
  const recentGames = profile.recent_games || []
  const friends = profile.friends || []
  const trophies = profile.trophies || []
  const achievements = profile.achievements || []
  const headToHead = profile.head_to_head
  const activeChartColor =
    TIME_CONTROL_CATEGORIES.find((item) => item.key === statsFormat)?.color || '#5ea8d8'

  const renderGamesTable = (rows) => (
    <div className="table-scroll">
      <table className="table">
        <thead>
          <tr>
            <th>Opponent</th>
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
                {game.opponent ? (
                  <Link to={playerProfilePath(game.opponent.id)}>
                    <strong>{game.opponent.username}</strong>
                  </Link>
                ) : (
                  <strong>Computer AI</strong>
                )}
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
                    to={gameReplayPath(game.game_id)}
                    className="btn notification-small-btn"
                  >
                    Replay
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
          <ProfileAvatar username={profile.username} avatarUrl={profile.avatar_url} />
          <div className="prof-hero-info">
            <div className="prof-name-row">
              <h1 className="prof-username">{profile.username}</h1>
              {profile.country && <span className="badge">{profile.country}</span>}
              <span className="badge badge-active">{profile.rating} Elo</span>
            </div>
            <p className="muted" style={{ margin: '0.2rem 0 0.5rem 0' }}>
              {profile.bio || 'No bio added yet.'}
            </p>
            <div className="prof-meta-row">
              <span>
                <strong>{formatJoinedDate(profile.date_joined)}</strong> Joined
              </span>
              <span>
                <strong>{profile.friends_count ?? friends.length}</strong>{' '}
                {(profile.friends_count ?? friends.length) === 1 ? 'Friend' : 'Friends'}
              </span>
              <span>
                <strong>{profile.games_played ?? 0}</strong>{' '}
                {(profile.games_played ?? 0) === 1 ? 'Game' : 'Games'}
              </span>
              <span>
                <strong>{trophies.length}</strong>{' '}
                {trophies.length === 1 ? 'Trophy' : 'Trophies'}
              </span>
            </div>
          </div>

          <div className="row-actions" style={{ alignItems: 'center', flexWrap: 'wrap' }}>
            {user && !isOwnProfile ? (
              <>
                {!isBlocked && (
                  <button type="button" className="btn" onClick={handleChallenge}>
                    ⚔ Challenge
                  </button>
                )}
                {profile.relationship_status === RELATIONSHIP_STATUS.NONE && (
                  <button
                    type="button"
                    className="btn btn-secondary"
                    onClick={handleAddFriend}
                  >
                    Add Friend
                  </button>
                )}
                {profile.relationship_status === RELATIONSHIP_STATUS.FRIEND && (
                  <button
                    type="button"
                    className="btn btn-secondary"
                    onClick={handleRemoveFriend}
                  >
                    Remove Friend
                  </button>
                )}
                {profile.relationship_status !== RELATIONSHIP_STATUS.NONE &&
                  profile.relationship_status !== RELATIONSHIP_STATUS.FRIEND && (
                    <span className="badge">
                      {profile.relationship_status.replaceAll('_', ' ')}
                    </span>
                  )}
                <div className="pprof-more-wrap">
                  <button
                    type="button"
                    className="btn btn-secondary"
                    aria-label="More actions"
                    onClick={() => setShowMoreMenu((open) => !open)}
                  >
                    ⋯
                  </button>
                  {showMoreMenu && (
                    <div className="pprof-more-menu">
                      <Link
                        to={ROUTES.MODERATION}
                        className="pprof-more-item"
                        onClick={() => setShowMoreMenu(false)}
                      >
                        Report Player
                      </Link>
                      {profile.relationship_status !== RELATIONSHIP_STATUS.BLOCKED_BY_ME && (
                        <button
                          type="button"
                          className="pprof-more-item pprof-more-danger"
                          onClick={handleBlock}
                        >
                          Block Player
                        </button>
                      )}
                    </div>
                  )}
                </div>
              </>
            ) : isOwnProfile ? (
              <Link to={ROUTES.PROFILE} className="btn btn-secondary">
                Edit My Profile
              </Link>
            ) : (
              <Link to={ROUTES.AUTH} className="btn">
                Sign In to Challenge
              </Link>
            )}
          </div>
        </div>

        <div className="prof-tabs">
          {TABS.map((tab) => (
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
      {statusMessage && <div className="alert-success">{statusMessage}</div>}

      {activeTab === TAB_OVERVIEW && (
        <div className="prof-layout">
          <div className="prof-main-col">
            <div className="prof-rating-grid">
              {ratingCards.map((card) => (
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
                      <strong style={{ fontSize: '1.25rem' }}>{card.rating}</strong>
                    </div>
                    {card.delta !== null && (
                      <span
                        className={
                          card.delta >= 0 ? 'gameover-delta-positive' : 'gameover-delta-negative'
                        }
                        style={{ marginLeft: 'auto', fontSize: '0.82rem', fontWeight: 800 }}
                      >
                        {formatSignedDelta(card.delta)}
                      </span>
                    )}
                  </div>
                  <SmoothSparkline history={card.history} color={card.color} />
                </div>
              ))}
            </div>

            <div className="card">
              <div className="section-header" style={{ marginBottom: '0.6rem' }}>
                <h3 style={{ margin: 0 }}>Game History ({recentGames.length})</h3>
                <button
                  type="button"
                  className="notification-link-btn"
                  onClick={() => setActiveTab(TAB_GAMES)}
                >
                  View All
                </button>
              </div>
              {recentGames.length === 0 ? (
                <p className="muted" style={{ margin: 0 }}>
                  No completed games yet.
                </p>
              ) : (
                renderGamesTable(recentGames.slice(0, 8))
              )}
            </div>
          </div>

          <div className="side-column">
            <div className="card">
              <div className="pprof-highlight-row">
                <span className="pprof-highlight-icon">🔥</span>
                <div>
                  <strong>{profile.puzzle_best_streak ?? 0} Best Puzzle Streak</strong>
                  <div className="muted" style={{ fontSize: '0.8rem' }}>
                    Current streak: {profile.puzzle_streak ?? 0}
                  </div>
                </div>
              </div>
              <div className="pprof-highlight-row">
                <span className="pprof-highlight-icon">🏆</span>
                <div>
                  <strong>{profile.peak_rating ?? profile.rating} Peak Rating</strong>
                  <div className="muted" style={{ fontSize: '0.8rem' }}>
                    {trophies.length} {trophies.length === 1 ? 'Trophy' : 'Trophies'} ·{' '}
                    {profile.win_rate ?? 0}% Win Rate
                  </div>
                </div>
              </div>
            </div>

            {headToHead && (
              <div className="card">
                <h4 style={{ marginTop: 0 }}>Your Games</h4>
                <div className="pprof-h2h-row">
                  <div className="pprof-h2h-player">
                    <ProfileAvatar username={user.username} avatarUrl={user.avatar_url} size="sm" />
                    <strong>{user.username}</strong>
                    <span className="pprof-h2h-score">{headToHead.your_wins}</span>
                  </div>
                  <span className="battle-vs-label">VS</span>
                  <div className="pprof-h2h-player">
                    <ProfileAvatar
                      username={profile.username}
                      avatarUrl={profile.avatar_url}
                      size="sm"
                    />
                    <strong>{profile.username}</strong>
                    <span className="pprof-h2h-score">{headToHead.opponent_wins}</span>
                  </div>
                </div>
                <div className="pprof-h2h-split">
                  <span style={{ color: '#81b64c' }}>{headToHead.your_wins}</span>
                  <span className="muted"> / {headToHead.draws} / </span>
                  <span style={{ color: '#e05a47' }}>{headToHead.opponent_wins}</span>
                </div>
                {headToHead.total === 0 && (
                  <p className="muted" style={{ textAlign: 'center', fontSize: '0.82rem', margin: 0 }}>
                    No completed matches between you yet.
                  </p>
                )}
              </div>
            )}

            <div className="card">
              <div className="section-header" style={{ marginBottom: '0.6rem' }}>
                <h4 style={{ margin: 0 }}>
                  Friends ({profile.friends_count ?? friends.length})
                </h4>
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
                  No public friends listed yet.
                </p>
              ) : (
                <div className="pprof-friends-grid">
                  {friends.slice(0, 8).map((friend) => (
                    <Link
                      key={friend.id}
                      to={playerProfilePath(friend.id)}
                      className="pprof-friend-tile"
                    >
                      <ProfileAvatar
                        username={friend.username}
                        avatarUrl={friend.avatar_url}
                        size="sm"
                      />
                      <span>{friend.username}</span>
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
          <h3 style={{ marginTop: 0 }}>Completed Games ({recentGames.length})</h3>
          {recentGames.length === 0 ? (
            <p className="muted" style={{ margin: 0 }}>
              No completed games recorded yet.
            </p>
          ) : (
            renderGamesTable(recentGames)
          )}
        </div>
      )}

      {activeTab === TAB_STATS && (
        <div className="card">
          <div className="section-header" style={{ marginBottom: '0.85rem', flexWrap: 'wrap' }}>
            <h3 style={{ margin: 0 }}>Rating History &amp; Performance</h3>
            <div className="row-actions" style={{ flexWrap: 'wrap' }}>
              {[{ key: 'ALL', label: 'All' }, ...TIME_CONTROL_CATEGORIES].map((item) => (
                <button
                  key={item.key}
                  type="button"
                  className={`btn notification-small-btn ${
                    statsFormat === item.key ? '' : 'btn-secondary'
                  }`}
                  onClick={() => setStatsFormat(item.key)}
                >
                  {item.label}
                </button>
              ))}
            </div>
          </div>

          <div className="stats-grid" style={{ marginBottom: '1rem' }}>
            <div className="stat-box">
              <div className="stat-value">{profile.rating}</div>
              <div className="muted">Current Elo</div>
            </div>
            <div className="stat-box">
              <div className="stat-value">{profile.peak_rating ?? profile.rating}</div>
              <div className="muted">Peak Elo</div>
            </div>
            <div className="stat-box">
              <div className="stat-value">{profile.games_played ?? 0}</div>
              <div className="muted">Games</div>
            </div>
            <div className="stat-box">
              <div className="stat-value">
                {profile.wins ?? 0} / {profile.draws ?? 0} / {profile.losses ?? 0}
              </div>
              <div className="muted">W / D / L</div>
            </div>
            <div className="stat-box">
              <div className="stat-value">{profile.win_rate ?? 0}%</div>
              <div className="muted">Win Rate</div>
            </div>
          </div>

          <RatingChart points={chartPoints} color={activeChartColor} />
        </div>
      )}

      {activeTab === TAB_FRIENDS && (
        <div className="card">
          <h3 style={{ marginTop: 0 }}>
            Friends ({profile.friends_count ?? friends.length})
          </h3>
          {friends.length === 0 ? (
            <p className="muted" style={{ margin: 0 }}>
              No friends listed yet.
            </p>
          ) : (
            <div className="social-list">
              {friends.map((friend) => (
                <div key={friend.id} className="social-row">
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem' }}>
                    <ProfileAvatar
                      username={friend.username}
                      avatarUrl={friend.avatar_url}
                      size="sm"
                    />
                    <div>
                      <Link to={playerProfilePath(friend.id)}>
                        <strong>{friend.username}</strong>
                      </Link>
                      <div className="muted" style={{ fontSize: '0.78rem' }}>
                        {friend.rating} Elo{friend.country ? ` · ${friend.country}` : ''}
                      </div>
                    </div>
                  </div>
                  <Link
                    to={playerProfilePath(friend.id)}
                    className="btn btn-secondary notification-small-btn"
                  >
                    View Profile
                  </Link>
                </div>
              ))}
            </div>
          )}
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
                <strong>{profile.wins ?? 0}</strong>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
