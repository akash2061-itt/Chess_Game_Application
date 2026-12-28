import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { gameReplayPath, gameRoomPath, ROUTES, tournamentDetailPath } from '../app/routes'
import ChessBoard from '../components/ChessBoard'
import { useAuth } from '../context/AuthContext'
import { useTheme } from '../context/ThemeContext'
import { STARTING_FEN } from '../features/chess/fenUtils'
import {
  formatRatingDelta,
  formatTimeControl,
} from '../features/chess/gameFormatters'
import { TIME_CONTROL_CATEGORIES } from '../features/chess/timeControlMeta'
import { gamesApi } from '../services/gamesApi'
import { puzzlesApi } from '../services/puzzlesApi'
import { tournamentsApi } from '../services/tournamentsApi'

function buildQuickActions(isRegistered) {
  return [
    {
      to: isRegistered ? ROUTES.PLAY : ROUTES.AUTH,
      title: isRegistered ? 'Play Online' : 'Sign In to Play',
      subtitle: isRegistered
        ? 'Rated matchmaking & private rooms'
        : 'Create an account for rated games',
      icon: '♟',
      primary: true,
    },
    {
      to: ROUTES.AI,
      title: 'Play vs Computer',
      subtitle: isRegistered
        ? 'Engine & Coach mode (800–2600)'
        : 'Guest friendly (800 & 1400 Elo)',
      icon: '🤖',
    },
    {
      to: ROUTES.PUZZLES,
      title: 'Puzzles',
      subtitle: 'Daily tactic, Rush & training',
      icon: '🧩',
    },
    {
      to: isRegistered ? ROUTES.FRIENDS : ROUTES.AUTH,
      title: 'Play a Friend',
      subtitle: isRegistered
        ? 'Challenge friends & room codes'
        : 'Sign up to invite friends',
      icon: '🤝',
    },
    {
      to: ROUTES.TOURNAMENTS,
      title: 'Tournaments',
      subtitle: 'Arena, Swiss, Knockout & RR',
      icon: '🏆',
    },
    {
      to: ROUTES.LOCAL,
      title: 'Local Two-Player',
      subtitle: 'Pass & play on one device',
      icon: '⊞',
    },
  ]
}

export default function DashboardPage() {
  const { user, isGuest } = useAuth()
  const { boardTheme, activeSeason, activeSeasonConfig, weatherTempC } = useTheme()
  const [dailyPuzzle, setDailyPuzzle] = useState(null)
  const [activeGames, setActiveGames] = useState([])
  const [recentGames, setRecentGames] = useState([])
  const [tournaments, setTournaments] = useState([])

  useEffect(() => {
    let active = true

    puzzlesApi
      .fetchDailyPuzzle()
      .then((puzzle) => {
        if (active && puzzle?.fen) {
          setDailyPuzzle(puzzle)
        }
      })
      .catch(() => {})

    tournamentsApi
      .fetchTournaments()
      .then((list) => {
        if (active && Array.isArray(list)) {
          setTournaments(list.slice(0, 4))
        }
      })
      .catch(() => {})

    if (user) {
      gamesApi
        .fetchActiveGames()
        .then((list) => {
          if (active && Array.isArray(list)) {
            setActiveGames(list.slice(0, 3))
          }
        })
        .catch(() => {})

      gamesApi
        .fetchMyGames()
        .then((list) => {
          if (active && Array.isArray(list)) {
            setRecentGames(list.slice(0, 5))
          }
        })
        .catch(() => {})
    } else {
      setActiveGames([])
      setRecentGames([])
    }

    return () => {
      active = false
    }
  }, [user])

  const quickActions = buildQuickActions(Boolean(user))
  const previewFen = dailyPuzzle?.fen || STARTING_FEN
  const isBlackToMove = dailyPuzzle?.turn === 'BLACK'

  return (
    <div>
      <section className="dash-hero-grid">
        <div className="card dash-board-card">
          <div className="dash-board-header">
            <strong style={{ fontSize: '1.05rem' }}>
              {dailyPuzzle ? 'Daily Puzzle' : 'Ready to Play'}
            </strong>
            {dailyPuzzle && (
              <span className="badge badge-active">{dailyPuzzle.difficulty}</span>
            )}
          </div>
          <div className="dash-board-frame">
            <ChessBoard
              fen={previewFen}
              legalMoves={[]}
              flipped={isBlackToMove}
              interactive={false}
              boardTheme={boardTheme}
              onMoveAttempt={() => {}}
            />
          </div>
          <div className="section-header" style={{ marginBottom: 0 }}>
            <span className="muted" style={{ fontSize: '0.88rem' }}>
              {dailyPuzzle
                ? `${dailyPuzzle.theme} · ${isBlackToMove ? 'Black' : 'White'} to move`
                : 'Sharpen your tactics every day'}
            </span>
            <Link to={ROUTES.PUZZLES} className="btn">
              Solve Puzzle
            </Link>
          </div>
        </div>

        <div className="dash-hero-right">
          <div className="card dash-welcome-card">
            <div className="section-header" style={{ marginBottom: '0.35rem', flexWrap: 'wrap' }}>
              <h1 style={{ margin: 0, fontSize: '1.85rem' }}>
                {user ? `Welcome back, ${user.username}` : 'Play Chess Online'}
              </h1>
              {user ? (
                <Link to={ROUTES.PROFILE} className="btn btn-secondary">
                  View Profile
                </Link>
              ) : (
                <Link to={ROUTES.AUTH} className="btn">
                  Sign Up / Log In
                </Link>
              )}
            </div>

            {user ? (
              <>
                <div className="row-actions" style={{ alignItems: 'center' }}>
                  <span className="badge badge-active">{user.status}</span>
                  <span className="badge">{user.role}</span>
                  {activeSeason !== 'off' && (
                    <span className="badge">
                      {activeSeasonConfig.icon} {activeSeasonConfig.label}
                      {weatherTempC !== null ? ` · ${weatherTempC}°C` : ''}
                    </span>
                  )}
                  <span className="muted" style={{ fontSize: '0.86rem' }}>
                    Overall: <strong>{user.rating} Elo</strong>
                  </span>
                </div>
                <div className="dash-rating-strip">
                  {TIME_CONTROL_CATEGORIES.map((category) => (
                    <div key={category.key} className="dash-rating-tile">
                      <span className="dash-rating-label">
                        <span style={{ color: category.color }}>{category.icon}</span>
                        {category.label}
                      </span>
                      <span className="dash-rating-value">
                        {user.ratings?.[category.key] ?? user.rating}
                      </span>
                    </div>
                  ))}
                </div>
              </>
            ) : (
              <p className="muted" style={{ marginBottom: 0 }}>
                {isGuest
                  ? 'You are exploring as a Guest. Sign in or register to unlock rated matchmaking, friends, match history, and tournaments.'
                  : 'Challenge friends, climb the rankings, review games with engine analysis, and compete in live tournaments.'}
              </p>
            )}
          </div>

          {activeGames.length > 0 && (
            <div className="dash-resume-banner">
              <div>
                <strong>
                  {activeGames.length === 1
                    ? 'You have an active game waiting'
                    : `You have ${activeGames.length} active or waiting games`}
                </strong>
                <div className="muted" style={{ fontSize: '0.85rem' }}>
                  {formatTimeControl(
                    activeGames[0].time_control_category,
                    activeGames[0].initial_seconds,
                    activeGames[0].increment_seconds
                  )}{' '}
                  · {activeGames[0].white_player?.username || 'White'} vs{' '}
                  {activeGames[0].black_player?.username ||
                    (activeGames[0].mode === 'AI' ? 'Computer AI' : 'Waiting...')}
                </div>
              </div>
              <Link to={gameRoomPath(activeGames[0].game_id)} className="btn">
                Resume Game
              </Link>
            </div>
          )}

          <div className="dash-actions-grid">
            {quickActions.map((action) => (
              <Link
                key={action.title}
                to={action.to}
                className={`dash-action-tile ${action.primary ? 'dash-action-primary' : ''}`}
              >
                <span className="dash-action-icon" aria-hidden="true">
                  {action.icon}
                </span>
                <span className="dash-action-text">
                  <span className="dash-action-title">{action.title}</span>
                  <span className="dash-action-sub">{action.subtitle}</span>
                </span>
              </Link>
            ))}
          </div>
        </div>
      </section>

      <section className="dash-lower-grid">
        <div className="card" style={{ marginBottom: 0 }}>
          <div className="section-header" style={{ marginBottom: '0.8rem' }}>
            <h3 style={{ margin: 0 }}>Recent Games</h3>
            {user && (
              <Link to={ROUTES.HISTORY} className="btn btn-secondary notification-small-btn">
                View All
              </Link>
            )}
          </div>
          {!user ? (
            <p className="muted" style={{ marginBottom: 0 }}>
              <Link to={ROUTES.AUTH}>Log in or register</Link> to save games, replay moves, bookmark favourites, and export PGNs.
            </p>
          ) : recentGames.length === 0 ? (
            <p className="muted" style={{ marginBottom: 0 }}>
              No completed games yet. Start your first match from Play Online or vs Computer.
            </p>
          ) : (
            <div className="dash-list">
              {recentGames.map((game) => (
                <div key={game.game_id} className="dash-list-row">
                  <div style={{ minWidth: 0 }}>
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
                    <strong>{game.opponent?.username || 'Opponent'}</strong>
                    <div className="muted" style={{ fontSize: '0.8rem', marginTop: '0.15rem' }}>
                      {formatTimeControl(
                        game.time_control_category,
                        game.initial_seconds,
                        game.increment_seconds
                      )}{' '}
                      · {Math.ceil(game.move_count / 2)} moves ·{' '}
                      {formatRatingDelta(game.rating_delta)}
                    </div>
                  </div>
                  <Link
                    to={gameReplayPath(game.game_id)}
                    className="btn btn-secondary notification-small-btn"
                  >
                    Replay
                  </Link>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="card" style={{ marginBottom: 0 }}>
          <div className="section-header" style={{ marginBottom: '0.8rem' }}>
            <h3 style={{ margin: 0 }}>Tournaments</h3>
            <Link to={ROUTES.TOURNAMENTS} className="btn btn-secondary notification-small-btn">
              Browse All
            </Link>
          </div>
          {tournaments.length === 0 ? (
            <p className="muted" style={{ marginBottom: 0 }}>
              No tournaments scheduled yet. Anyone can create a live event from the Tournaments page.
            </p>
          ) : (
            <div className="dash-list">
              {tournaments.map((tournament) => (
                <div key={tournament.id} className="dash-list-row">
                  <div style={{ minWidth: 0 }}>
                    <strong>{tournament.name}</strong>
                    <div className="muted" style={{ fontSize: '0.8rem', marginTop: '0.15rem' }}>
                      {tournament.format} · {tournament.time_control_category} ·{' '}
                      {tournament.participant_count}/{tournament.max_players} players
                    </div>
                  </div>
                  <Link
                    to={tournamentDetailPath(tournament.id)}
                    className="btn btn-secondary notification-small-btn"
                  >
                    Open
                  </Link>
                </div>
              ))}
            </div>
          )}
        </div>
      </section>
    </div>
  )
}
