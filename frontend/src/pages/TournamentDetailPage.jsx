import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { CLIPBOARD_FEEDBACK_MS } from '../app/constants'
import { ADMIN_ROLE, gameReplayPath, gameRoomPath, ROUTES } from '../app/routes'
import ChessBoard from '../components/ChessBoard'
import { useAuth } from '../context/AuthContext'
import { useTheme } from '../context/ThemeContext'
import { STARTING_FEN } from '../features/chess/fenUtils'
import { getTimeControlMeta } from '../features/chess/timeControlMeta'
import {
  formatDateTimeLabel,
  formatGameTime,
  resolveTournamentEndIso,
} from '../features/tournaments/tournamentFormatters'
import { tournamentsApi } from '../services/tournamentsApi'

const TAB_STANDINGS = 'standings'
const TAB_GAMES = 'games'
const TAB_CHAT = 'chat'

function formatClockBox(seconds) {
  const safeSeconds = Math.max(0, seconds || 0)
  const hours = Math.floor(safeSeconds / 3600)
  const minutes = Math.floor((safeSeconds % 3600) / 60)
  const remaining = safeSeconds % 60
  if (hours > 0) {
    return `${String(hours).padStart(2, '0')}:${String(minutes).padStart(2, '0')}:${String(remaining).padStart(2, '0')}`
  }
  return `${String(minutes).padStart(2, '0')}:${String(remaining).padStart(2, '0')}`
}

function getCategoryRating(player, category) {
  if (!player) {
    return null
  }
  return player.ratings?.[category] ?? player.rating ?? null
}

function getPlayerOutcome(pairing, playerId) {
  if (!playerId) {
    return null
  }
  if (pairing.result === 'PENDING') {
    return 'PENDING'
  }
  if (pairing.result === 'DRAW') {
    return 'DRAW'
  }
  if (pairing.result === 'BYE') {
    return Number(pairing.white_player?.id) === Number(playerId) ? 'BYE' : null
  }
  if (Number(pairing.winner_player_id) === Number(playerId)) {
    return 'WIN'
  }
  if (Number(pairing.loser_player_id) === Number(playerId)) {
    return 'LOSS'
  }
  return null
}

function outcomeScoreText(outcome) {
  if (outcome === 'WIN' || outcome === 'BYE') {
    return '1'
  }
  if (outcome === 'LOSS') {
    return '0'
  }
  if (outcome === 'DRAW') {
    return '½'
  }
  return '–'
}

function getRoundHeading(tournament, roundNumber) {
  if (
    tournament.format === 'KNOCKOUT' &&
    roundNumber === tournament.total_rounds
  ) {
    return 'Final'
  }
  if (
    tournament.format === 'KNOCKOUT' &&
    roundNumber === tournament.total_rounds - 1 &&
    tournament.total_rounds >= 2
  ) {
    return 'Semifinals'
  }
  return `Round ${roundNumber}`
}

function MatchPlayerSlot({ player, colorSquare, rating, outcome, isByeSlot = false }) {
  const slotClass =
    outcome === 'WIN' || outcome === 'BYE'
      ? 'tourn-match-slot tourn-match-winner'
      : outcome === 'LOSS'
        ? 'tourn-match-slot tourn-match-loser'
        : outcome === 'DRAW'
          ? 'tourn-match-slot tourn-match-draw'
          : 'tourn-match-slot'

  if (isByeSlot) {
    return (
      <div className="tourn-match-slot tourn-match-loser">
        <span className="muted" style={{ fontStyle: 'italic' }}>
          BYE (Auto-Advance)
        </span>
        <span className="tourn-match-score">–</span>
      </div>
    )
  }

  return (
    <div className={slotClass}>
      <div className="tourn-match-player">
        <span className={`tourn-color-pip ${colorSquare}`} />
        <strong>{player?.username || 'TBD'}</strong>
        {rating !== null && <span className="muted">({rating})</span>}
        {outcome === 'WIN' && <span className="tourn-outcome-tag tourn-tag-win">WON</span>}
        {outcome === 'LOSS' && <span className="tourn-outcome-tag tourn-tag-loss">LOST</span>}
        {outcome === 'DRAW' && <span className="tourn-outcome-tag tourn-tag-draw">DRAW</span>}
        {outcome === 'BYE' && <span className="tourn-outcome-tag tourn-tag-win">BYE</span>}
      </div>
      <span className="tourn-match-score">{outcomeScoreText(outcome)}</span>
    </div>
  )
}

export default function TournamentDetailPage() {
  const { tournamentId } = useParams()
  const { user } = useAuth()
  const { boardTheme } = useTheme()
  const isAdmin = user?.role === ADMIN_ROLE
  const autoSwitchedTabRef = useRef(false)

  const [tournament, setTournament] = useState(null)
  const [activeTab, setActiveTab] = useState(TAB_STANDINGS)
  const [countdownSeconds, setCountdownSeconds] = useState(0)
  const [messages, setMessages] = useState([])
  const [chatDraft, setChatDraft] = useState('')
  const [copiedLink, setCopiedLink] = useState(false)
  const [showOverModal, setShowOverModal] = useState(false)
  const [upcomingTournaments, setUpcomingTournaments] = useState([])
  const [errorMessage, setErrorMessage] = useState('')
  const [busy, setBusy] = useState(false)
  const shownOverModalRef = useRef(false)

  const loadTournament = useCallback(async () => {
    try {
      const data = await tournamentsApi.fetchTournament(tournamentId)
      setTournament(data)
      setCountdownSeconds(
        data.status === 'ACTIVE' ? data.seconds_remaining || 0 : data.seconds_until_start || 0
      )
      if (!autoSwitchedTabRef.current && data.status !== 'REGISTRATION') {
        autoSwitchedTabRef.current = true
        setActiveTab(TAB_GAMES)
      }
      if (data.status === 'COMPLETED' && !shownOverModalRef.current) {
        shownOverModalRef.current = true
        setShowOverModal(true)
        tournamentsApi
          .fetchTournaments()
          .then((list) =>
            setUpcomingTournaments(
              list
                .filter(
                  (item) =>
                    Number(item.id) !== Number(tournamentId) &&
                    (item.status === 'ACTIVE' || item.status === 'REGISTRATION')
                )
                .slice(0, 3)
            )
          )
          .catch(() => {})
      }
    } catch (error) {
      setErrorMessage(error.message)
    }
  }, [tournamentId])

  const loadMessages = useCallback(async () => {
    try {
      const data = await tournamentsApi.fetchMessages(tournamentId)
      setMessages(data)
    } catch {
      return
    }
  }, [tournamentId])

  useEffect(() => {
    autoSwitchedTabRef.current = false
    shownOverModalRef.current = false
    setShowOverModal(false)
    loadTournament()
    loadMessages()
  }, [loadTournament, loadMessages])

  useEffect(() => {
    if (
      !tournament ||
      tournament.status === 'COMPLETED' ||
      tournament.status === 'CANCELLED'
    ) {
      return undefined
    }
    if (countdownSeconds <= 0) {
      return undefined
    }
    const intervalId = window.setInterval(() => {
      setCountdownSeconds((previous) => {
        if (previous <= 1) {
          window.setTimeout(() => loadTournament(), 200)
          return 0
        }
        return previous - 1
      })
    }, 1000)
    return () => window.clearInterval(intervalId)
  }, [tournament, countdownSeconds, loadTournament])

  const rounds = useMemo(() => {
    if (!tournament) {
      return []
    }
    if (Array.isArray(tournament.rounds) && tournament.rounds.length > 0) {
      return tournament.rounds
    }
    if (tournament.current_pairings?.length > 0) {
      return [
        {
          round_number: tournament.current_round || 1,
          pairings: tournament.current_pairings,
        },
      ]
    }
    return []
  }, [tournament])

  const allPairings = useMemo(
    () => tournament?.all_pairings || tournament?.current_pairings || [],
    [tournament]
  )

  const myActivePairing = useMemo(() => {
    if (!user || !tournament || tournament.status !== 'ACTIVE') {
      return null
    }
    return (
      allPairings.find(
        (pairing) =>
          pairing.result === 'PENDING' &&
          pairing.game_id &&
          (Number(pairing.white_player?.id) === Number(user.id) ||
            Number(pairing.black_player?.id) === Number(user.id))
      ) || null
    )
  }, [user, tournament, allPairings])

  const runAction = async (actionFn) => {
    setErrorMessage('')
    setBusy(true)
    try {
      const updated = await actionFn()
      setTournament(updated)
      setCountdownSeconds(
        updated.status === 'ACTIVE'
          ? updated.seconds_remaining || 0
          : updated.seconds_until_start || 0
      )
      if (updated.status === 'ACTIVE' && activeTab === TAB_STANDINGS) {
        setActiveTab(TAB_GAMES)
      }
    } catch (error) {
      setErrorMessage(error.message)
    } finally {
      setBusy(false)
    }
  }

  const handleSendChat = async (event) => {
    event.preventDefault()
    const trimmed = chatDraft.trim()
    if (!trimmed) {
      return
    }
    setErrorMessage('')
    try {
      const created = await tournamentsApi.postMessage(tournamentId, trimmed)
      setMessages((previous) => [...previous, created])
      setChatDraft('')
    } catch (error) {
      setErrorMessage(error.message)
    }
  }

  const handleCopyShareLink = async () => {
    try {
      await navigator.clipboard.writeText(window.location.href)
      setCopiedLink(true)
      window.setTimeout(() => setCopiedLink(false), CLIPBOARD_FEEDBACK_MS)
    } catch {
      setErrorMessage('Could not copy tournament link.')
    }
  }

  if (!tournament) {
    return (
      <div className="card">
        {errorMessage ? (
          <div className="alert-error">{errorMessage}</div>
        ) : (
          <p className="muted">Loading tournament...</p>
        )}
        <Link to={ROUTES.TOURNAMENTS} className="btn btn-secondary">
          Back to Tournaments
        </Link>
      </div>
    )
  }

  const speedMeta = getTimeControlMeta(tournament.time_control_category)
  const clockPreviewLabel = formatClockBox(tournament.initial_seconds)
  const gameTimeLabel = formatGameTime(tournament.initial_seconds, tournament.increment_seconds)
  const canManage =
    isAdmin || (user && Number(user.id) === Number(tournament.created_by_id))
  const startTimeReached =
    countdownSeconds <= 0 || Date.now() >= Date.parse(tournament.starts_at)
  const endTimeReached = Date.now() >= Date.parse(resolveTournamentEndIso(tournament))
  const isJoinClosed =
    tournament.status !== 'REGISTRATION' || startTimeReached || endTimeReached
  const showMatchMap = tournament.status !== 'REGISTRATION' && rounds.length > 0

  return (
    <div className="game-layout">
      <div className="board-column">
        {showMatchMap ? (
          <div className="card tourn-map-card">
            <div className="section-header" style={{ marginBottom: '0.85rem' }}>
              <div>
                <h2 style={{ margin: 0 }}>
                  {tournament.format === 'KNOCKOUT' ? 'Tournament Bracket' : 'Match Map'}
                </h2>
                <span className="muted" style={{ fontSize: '0.82rem' }}>
                  {rounds.length} {rounds.length === 1 ? 'round' : 'rounds'} · {allPairings.length}{' '}
                  {allPairings.length === 1 ? 'match' : 'matches'} · Green highlights winners
                </span>
              </div>
              {tournament.winner && (
                <span className="badge badge-active">
                  {tournament.trophy_icon || '🏆'} {tournament.winner.username}
                </span>
              )}
            </div>

            <div className="tourn-bracket-scroll">
              {rounds.map((round) => (
                <div key={round.round_number} className="tourn-bracket-col">
                  <div className="tourn-bracket-round-title">
                    {getRoundHeading(tournament, round.round_number)}
                  </div>
                  <div className="tourn-bracket-matches">
                    {round.pairings.map((pairing) => {
                      const whiteOutcome = getPlayerOutcome(pairing, pairing.white_player?.id)
                      const blackOutcome = getPlayerOutcome(pairing, pairing.black_player?.id)
                      const matchLink =
                        pairing.game_id && pairing.result === 'PENDING' && tournament.status === 'ACTIVE'
                          ? gameRoomPath(pairing.game_id)
                          : pairing.game_id && pairing.result !== 'PENDING'
                            ? gameReplayPath(pairing.game_id)
                            : null
                      return (
                        <div key={pairing.id} className="tourn-match-card">
                          <div className="tourn-match-head">
                            <span>Board {pairing.board_number}</span>
                            <span>
                              {pairing.result === 'PENDING' && tournament.status === 'ACTIVE'
                                ? 'In Progress'
                                : pairing.result === 'PENDING'
                                  ? 'Cancelled'
                                  : pairing.result.replaceAll('_', ' ')}
                            </span>
                          </div>
                          <MatchPlayerSlot
                            player={pairing.white_player}
                            colorSquare="tourn-pip-white"
                            rating={getCategoryRating(
                              pairing.white_player,
                              tournament.time_control_category
                            )}
                            outcome={whiteOutcome}
                          />
                          <MatchPlayerSlot
                            player={pairing.black_player}
                            colorSquare="tourn-pip-black"
                            rating={getCategoryRating(
                              pairing.black_player,
                              tournament.time_control_category
                            )}
                            outcome={blackOutcome}
                            isByeSlot={pairing.is_bye}
                          />
                          {matchLink && (
                            <Link
                              to={matchLink}
                              className="btn btn-secondary notification-small-btn"
                              style={{ marginTop: '0.4rem', width: '100%' }}
                            >
                              {pairing.result === 'PENDING' ? 'Open Match' : 'View Replay'}
                            </Link>
                          )}
                        </div>
                      )
                    })}
                  </div>
                </div>
              ))}
            </div>
          </div>
        ) : (
          <>
            <div className="player-bar">
              <strong>Opponent</strong>
              <span className="badge">{clockPreviewLabel}</span>
            </div>
            <ChessBoard
              fen={STARTING_FEN}
              legalMoves={[]}
              interactive={false}
              boardTheme={boardTheme}
              onMoveAttempt={() => {}}
            />
            <div className="player-bar">
              <strong>
                {user
                  ? `${user.username} (${getCategoryRating(user, tournament.time_control_category) ?? user.rating})`
                  : 'Guest'}
              </strong>
              <span className="badge">{clockPreviewLabel}</span>
            </div>
          </>
        )}
      </div>

      <div className="side-column">
        <div className="card tourn-lobby-card">
          <div className="tourn-lobby-header">
            <span
              className={`tourn-speed-icon ${speedMeta.speedClass}`}
              style={{ width: '40px', height: '40px', fontSize: '1.35rem' }}
            >
              {speedMeta.icon}
            </span>
            <div style={{ minWidth: 0 }}>
              <strong style={{ fontSize: '1.05rem', display: 'block' }}>{tournament.name}</strong>
              <span className="muted" style={{ fontSize: '0.78rem' }}>
                Standard · {tournament.participant_count} players · {gameTimeLabel} ·{' '}
                {tournament.is_rated ? 'Rated' : 'Casual'}
              </span>
              <div className="muted" style={{ fontSize: '0.75rem' }}>
                Pairing: {tournament.pairing_logic === 'RANDOM' ? 'Random' : 'Rating-based'} ·{' '}
                {tournament.format.replaceAll('_', ' ')}
              </div>
              <div className="muted" style={{ fontSize: '0.73rem' }}>
                {formatDateTimeLabel(tournament.starts_at)} →{' '}
                {formatDateTimeLabel(resolveTournamentEndIso(tournament))}
              </div>
            </div>
            <div className="tourn-lobby-clock">{formatClockBox(countdownSeconds)}</div>
          </div>

          <div className="row-actions" style={{ justifyContent: 'space-between', alignItems: 'center' }}>
            <span
              className={`badge ${
                tournament.status === 'ACTIVE'
                  ? 'badge-active'
                  : tournament.status === 'CANCELLED'
                    ? 'badge-suspended'
                    : ''
              }`}
            >
              {tournament.status} · R{tournament.current_round}/{tournament.total_rounds}
            </span>
            <div className="row-actions">
              <button
                type="button"
                className="btn btn-secondary notification-small-btn"
                onClick={handleCopyShareLink}
              >
                {copiedLink ? 'Copied!' : 'Share'}
              </button>
              <button
                type="button"
                className="btn btn-secondary notification-small-btn"
                onClick={() => {
                  loadTournament()
                  loadMessages()
                }}
              >
                Refresh
              </button>
            </div>
          </div>

          {errorMessage && <div className="alert-error">{errorMessage}</div>}

          {myActivePairing && (
            <div className="tourn-your-match">
              <div>
                <div className="muted" style={{ fontSize: '0.72rem', fontWeight: 700, textTransform: 'uppercase' }}>
                  Your Match · Round {myActivePairing.round_number} Board {myActivePairing.board_number}
                </div>
                <strong>
                  {myActivePairing.white_player?.username} vs {myActivePairing.black_player?.username}
                </strong>
              </div>
              <Link to={gameRoomPath(myActivePairing.game_id)} className="btn">
                Play Now
              </Link>
            </div>
          )}

          <div className="trophy-prize-box">
            <span className="trophy-icon">{tournament.trophy_icon || '🏆'}</span>
            <div>
              <strong style={{ fontSize: '0.88rem' }}>{tournament.trophy_name}</strong>
              <div className="muted" style={{ fontSize: '0.75rem' }}>
                Winner e-trophy awarded to champion&apos;s profile
              </div>
            </div>
          </div>
          {tournament.rules && (
            <div className="tourn-rules-box">
              <strong>Rules:</strong> {tournament.rules}
            </div>
          )}
          {tournament.winner && (
            <div className="alert-success">
              <strong>Champion:</strong> {tournament.winner.username} (
              {getCategoryRating(tournament.winner, tournament.time_control_category)}) · Awarded{' '}
              {tournament.trophy_icon || '🏆'} {tournament.trophy_name}
            </div>
          )}
          {tournament.status === 'CANCELLED' && (
            <div className="alert-error">
              <strong>Tournament Cancelled:</strong> Fewer than 2 players participated or no games were completed before the event ended. No e-trophy was awarded.
            </div>
          )}

          <div className="tourn-lobby-tabs">
            {[
              { key: TAB_STANDINGS, label: 'Standings' },
              {
                key: TAB_GAMES,
                label: 'Games',
                count: allPairings.length,
              },
              { key: TAB_CHAT, label: 'Chat' },
            ].map((tab) => (
              <button
                key={tab.key}
                type="button"
                className={`tourn-lobby-tab ${
                  activeTab === tab.key ? 'tourn-lobby-tab-active' : ''
                }`}
                onClick={() => setActiveTab(tab.key)}
              >
                {tab.label}
                {typeof tab.count === 'number' && tab.count > 0 && (
                  <span className="tourn-tab-count">{tab.count}</span>
                )}
              </button>
            ))}
          </div>

          {activeTab === TAB_STANDINGS && (
            <div style={{ maxHeight: '360px', overflowY: 'auto' }}>
              {tournament.standings.length === 0 ? (
                <p className="muted" style={{ textAlign: 'center', margin: '1rem 0' }}>
                  No players registered yet.
                </p>
              ) : (
                tournament.standings.map((entry) => {
                  const medal =
                    tournament.status === 'COMPLETED'
                      ? entry.rank === 1
                        ? '🥇'
                        : entry.rank === 2
                          ? '🥈'
                          : entry.rank === 3
                            ? '🥉'
                            : null
                      : null
                  return (
                    <div key={entry.player.id} className="tourn-standing-row">
                      <div className="tourn-standing-left">
                        <span className="muted" style={{ width: '24px' }}>#{entry.rank}</span>
                        <span className="tourn-standing-avatar">
                          {entry.player.username.slice(0, 1).toUpperCase()}
                        </span>
                        <div>
                          <strong>{entry.player.username}</strong>{' '}
                          <span className="muted">({entry.seed_rating})</span>
                          <div className="muted" style={{ fontSize: '0.72rem' }}>
                            {entry.wins}W · {entry.draws}D · {entry.losses}L
                          </div>
                        </div>
                      </div>
                      <div style={{ display: 'inline-flex', alignItems: 'center', gap: '0.45rem' }}>
                        {medal && <span style={{ fontSize: '1.1rem' }}>{medal}</span>}
                        {entry.eliminated && (
                          <span className="badge badge-suspended">OUT</span>
                        )}
                        {entry.win_streak > 0 && (
                          <span style={{ color: '#e6912c', fontSize: '0.82rem', fontWeight: 700 }}>
                            🔥{entry.win_streak}
                          </span>
                        )}
                        <strong style={{ fontSize: '1rem' }}>{entry.score.toFixed(1)}</strong>
                      </div>
                    </div>
                  )
                })
              )}
            </div>
          )}

          {activeTab === TAB_GAMES && (
            <div className="tourn-games-feed">
              {rounds.length === 0 ? (
                <p className="muted" style={{ textAlign: 'center', margin: '1rem 0' }}>
                  Pairings will appear once the tournament starts.
                </p>
              ) : (
                rounds.map((round) => (
                  <div key={round.round_number} className="tourn-round-group">
                    <div className="tourn-round-label">
                      {getRoundHeading(tournament, round.round_number)}
                    </div>
                    {round.pairings.map((pairing) => {
                      const isParticipant =
                        user &&
                        (Number(user.id) === Number(pairing.white_player?.id) ||
                          Number(user.id) === Number(pairing.black_player?.id))
                      const whiteOutcome = getPlayerOutcome(pairing, pairing.white_player?.id)
                      const blackOutcome = getPlayerOutcome(pairing, pairing.black_player?.id)
                      return (
                        <div key={pairing.id} className="tourn-game-item">
                          <div className="tourn-game-players">
                            <MatchPlayerSlot
                              player={pairing.white_player}
                              colorSquare="tourn-pip-white"
                              rating={getCategoryRating(
                                pairing.white_player,
                                tournament.time_control_category
                              )}
                              outcome={whiteOutcome}
                            />
                            <MatchPlayerSlot
                              player={pairing.black_player}
                              colorSquare="tourn-pip-black"
                              rating={getCategoryRating(
                                pairing.black_player,
                                tournament.time_control_category
                              )}
                              outcome={blackOutcome}
                              isByeSlot={pairing.is_bye}
                            />
                          </div>
                          <div className="tourn-game-side">
                            <span className="muted" style={{ fontSize: '0.76rem', whiteSpace: 'nowrap' }}>
                              <span style={{ marginRight: '0.25rem' }}>{speedMeta.icon}</span>
                              {gameTimeLabel}
                            </span>
                            <div className="row-actions" style={{ justifyContent: 'flex-end', flexWrap: 'wrap' }}>
                              {pairing.game_id &&
                                isParticipant &&
                                tournament.status === 'ACTIVE' &&
                                pairing.result === 'PENDING' && (
                                  <Link
                                    to={gameRoomPath(pairing.game_id)}
                                    className="btn notification-small-btn"
                                  >
                                    Play
                                  </Link>
                                )}
                              {pairing.game_id && pairing.result !== 'PENDING' && (
                                <Link
                                  to={gameReplayPath(pairing.game_id)}
                                  className="btn btn-secondary notification-small-btn"
                                >
                                  Replay
                                </Link>
                              )}
                            </div>
                          </div>
                          {canManage &&
                            tournament.status === 'ACTIVE' &&
                            pairing.result === 'PENDING' &&
                            !pairing.is_bye && (
                              <div className="tourn-admin-result-bar">
                                <span className="muted" style={{ fontSize: '0.72rem' }}>
                                  Set result:
                                </span>
                                <button
                                  type="button"
                                  className="btn btn-secondary notification-small-btn"
                                  disabled={busy}
                                  onClick={() =>
                                    runAction(() =>
                                      tournamentsApi.recordResult(tournament.id, pairing.id, 'WHITE_WIN')
                                    )
                                  }
                                >
                                  1-0
                                </button>
                                <button
                                  type="button"
                                  className="btn btn-secondary notification-small-btn"
                                  disabled={busy}
                                  onClick={() =>
                                    runAction(() =>
                                      tournamentsApi.recordResult(tournament.id, pairing.id, 'DRAW')
                                    )
                                  }
                                >
                                  ½-½
                                </button>
                                <button
                                  type="button"
                                  className="btn btn-secondary notification-small-btn"
                                  disabled={busy}
                                  onClick={() =>
                                    runAction(() =>
                                      tournamentsApi.recordResult(tournament.id, pairing.id, 'BLACK_WIN')
                                    )
                                  }
                                >
                                  0-1
                                </button>
                              </div>
                            )}
                        </div>
                      )
                    })}
                  </div>
                ))
              )}
            </div>
          )}

          {activeTab === TAB_CHAT && (
            <div>
              <div className="chat-messages" style={{ maxHeight: '280px' }}>
                {messages.length === 0 ? (
                  <p className="muted" style={{ textAlign: 'center', margin: '0.5rem 0' }}>
                    No lobby messages yet.
                  </p>
                ) : (
                  messages.map((message) => (
                    <div key={message.id} className="chat-message">
                      <div className="chat-message-meta">
                        <strong>{message.sender_username}</strong>
                      </div>
                      <div>{message.content}</div>
                    </div>
                  ))
                )}
              </div>
              {user &&
                tournament.status !== 'COMPLETED' &&
                tournament.status !== 'CANCELLED' && (
                  <form onSubmit={handleSendChat} className="chat-form">
                    <input
                      type="text"
                      maxLength={500}
                      placeholder="Chat in tournament lobby..."
                      value={chatDraft}
                      onChange={(event) => setChatDraft(event.target.value)}
                    />
                    <button type="submit" className="btn notification-small-btn">
                      Send
                    </button>
                  </form>
                )}
              {(tournament.status === 'COMPLETED' || tournament.status === 'CANCELLED') && (
                <p className="muted" style={{ fontSize: '0.82rem', textAlign: 'center', margin: '0.5rem 0 0' }}>
                  Tournament chat is closed.
                </p>
              )}
            </div>
          )}

          <div style={{ marginTop: '0.35rem', display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
            {user && (
              tournament.status === 'REGISTRATION' && tournament.is_registered ? (
                <button
                  type="button"
                  className="btn btn-secondary tourn-cta-btn"
                  disabled={busy}
                  onClick={() => runAction(() => tournamentsApi.unregister(tournament.id))}
                >
                  Withdraw
                </button>
              ) : isJoinClosed ? (
                <button type="button" className="btn btn-secondary tourn-cta-btn" disabled>
                  {tournament.status === 'COMPLETED' ||
                  tournament.status === 'CANCELLED' ||
                  endTimeReached
                    ? 'Tournament Ended'
                    : 'Registration Closed'}
                </button>
              ) : tournament.participant_count >= tournament.max_players ? (
                <button type="button" className="btn btn-secondary tourn-cta-btn" disabled>
                  Tournament Full
                </button>
              ) : (
                <button
                  type="button"
                  className="btn tourn-cta-btn"
                  disabled={busy}
                  onClick={() => runAction(() => tournamentsApi.register(tournament.id))}
                >
                  Join
                </button>
              )
            )}
            {canManage && tournament.status === 'REGISTRATION' && (
              <>
                <button
                  type="button"
                  className="btn tourn-cta-btn"
                  disabled={busy || tournament.participant_count < 2}
                  onClick={() => runAction(() => tournamentsApi.startTournament(tournament.id))}
                >
                  Start Tournament
                </button>
                {tournament.participant_count < 2 && (
                  <p className="muted" style={{ fontSize: '0.78rem', textAlign: 'center', margin: 0 }}>
                    At least 2 players are required to start. Events ending with fewer than 2 players cancel automatically with no trophy awarded.
                  </p>
                )}
              </>
            )}
            {tournament.status === 'COMPLETED' && (
              <button
                type="button"
                className="btn tourn-cta-btn"
                onClick={() => setShowOverModal(true)}
              >
                🏆 View Podium
              </button>
            )}
            <Link to={ROUTES.TOURNAMENTS} className="btn btn-secondary" style={{ textAlign: 'center' }}>
              All Tournaments
            </Link>
          </div>
        </div>
      </div>

      {showOverModal && tournament.status === 'COMPLETED' && (
        <div
          className="modal-backdrop"
          onClick={() => setShowOverModal(false)}
          role="presentation"
        >
          <div
            className="tourn-over-modal"
            onClick={(event) => event.stopPropagation()}
            role="dialog"
            aria-modal="true"
          >
            <button
              type="button"
              className="tourn-over-close"
              onClick={() => setShowOverModal(false)}
              aria-label="Close"
            >
              ×
            </button>
            <h2 className="tourn-over-title">Tournament Over</h2>
            <p className="muted" style={{ margin: '0 0 1rem', fontSize: '0.88rem' }}>
              {tournament.name} · {gameTimeLabel}
            </p>

            <div className="tourn-podium-list">
              {tournament.standings.slice(0, 3).map((entry, idx) => {
                const medalEmoji = idx === 0 ? '🥇' : idx === 1 ? '🥈' : '🥉'
                return (
                  <div key={entry.player.id} className="tourn-podium-row">
                    <span className="tourn-podium-medal">{medalEmoji}</span>
                    <span className="tourn-podium-avatar">
                      {entry.player.username.slice(0, 1).toUpperCase()}
                    </span>
                    <div className="tourn-podium-info">
                      <strong>{entry.player.username}</strong>
                      <div>
                        <strong>{entry.score.toFixed(entry.score % 1 === 0 ? 0 : 1)}</strong>{' '}
                        <span className="muted">/ {entry.games_played}</span>
                        {idx === 0 && (
                          <span className="tourn-podium-trophy">
                            {' '}· {tournament.trophy_icon || '🏆'} {tournament.trophy_name}
                          </span>
                        )}
                      </div>
                    </div>
                  </div>
                )
              })}
            </div>

            {upcomingTournaments.length > 0 && (
              <div className="tourn-over-upcoming">
                <div className="tourn-over-upcoming-title">Upcoming Live Tournaments</div>
                {upcomingTournaments.map((item) => {
                  const itemMeta = getTimeControlMeta(item.time_control_category)
                  return (
                    <Link
                      key={item.id}
                      to={`/tournaments/${item.id}`}
                      className="tourn-over-upcoming-row"
                      onClick={() => setShowOverModal(false)}
                    >
                      <span>
                        <span style={{ marginRight: '0.4rem' }}>{itemMeta.icon}</span>
                        {item.name}
                      </span>
                      <span className="muted" style={{ fontSize: '0.78rem' }}>
                        👤 {item.participant_count}
                      </span>
                    </Link>
                  )
                })}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
