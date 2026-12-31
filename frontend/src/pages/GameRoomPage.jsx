import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import {
  CLIPBOARD_FEEDBACK_MS,
  DEFAULT_RECONNECT_TIMEOUT_SECONDS,
  GAME_STATUS,
  MILLISECONDS_PER_SECOND,
} from '../app/constants'
import { gameReplayPath, ROUTES } from '../app/routes'
import ChessBoard from '../components/ChessBoard'
import GameChatPanel from '../components/GameChatPanel'
import GameClock from '../components/GameClock'
import GameInviteModal from '../components/GameInviteModal'
import GameOverModal from '../components/GameOverModal'
import MoveListPanel from '../components/MoveListPanel'
import PromotionModal from '../components/PromotionModal'
import { useAuth } from '../context/AuthContext'
import { useTheme } from '../context/ThemeContext'
import { isPromotionMove, parseFenBoard } from '../features/chess/fenUtils'
import { formatOutcomeLabel, formatTimeControl } from '../features/chess/gameFormatters'
import { applyLocalMove } from '../features/chess/localChessRules'
import { buildCoachMoveMarkers } from '../features/chess/moveMarkers'
import { createFriendChallenge } from '../features/social/challengeFriend'
import { useGameSocket } from '../hooks/useGameSocket'
import { chatApi } from '../services/chatApi'
import { gamesApi } from '../services/gamesApi'

function secondsRemainingBeforeForfeit(disconnectedAtIso, timeoutSeconds, currentTimeMs) {
  if (!disconnectedAtIso) {
    return null
  }
  const elapsedSeconds =
    (currentTimeMs - new Date(disconnectedAtIso).getTime()) / MILLISECONDS_PER_SECOND
  return Math.max(0, Math.ceil(timeoutSeconds - elapsedSeconds))
}

export default function GameRoomPage() {
  const { gameId } = useParams()
  const navigate = useNavigate()
  const [searchParams, setSearchParams] = useSearchParams()
  const { user } = useAuth()

  const [gameState, setGameState] = useState(null)
  const [syncedAtMs, setSyncedAtMs] = useState(Date.now())
  const [errorMessage, setErrorMessage] = useState('')
  const [statusNotice, setStatusNotice] = useState('')
  const [copiedCode, setCopiedCode] = useState(false)
  const [pendingPromotion, setPendingPromotion] = useState(null)
  const [confirmingResign, setConfirmingResign] = useState(false)
  const [premove, setPremove] = useState(null)
  const { boardTheme } = useTheme()
  const [tickNowMs, setTickNowMs] = useState(Date.now())
  const [chatMessages, setChatMessages] = useState([])
  const [showInviteModal, setShowInviteModal] = useState(false)
  const [summaryDismissed, setSummaryDismissed] = useState(false)
  const authoritativeStateRef = useRef(null)

  useEffect(() => {
    setSummaryDismissed(false)
  }, [gameId])

  useEffect(() => {
    if (searchParams.get('invite') === '1' && gameState?.status === GAME_STATUS.WAITING) {
      setShowInviteModal(true)
      const nextParams = new URLSearchParams(searchParams)
      nextParams.delete('invite')
      setSearchParams(nextParams, { replace: true })
    }
  }, [searchParams, setSearchParams, gameState?.status])

  const applyAuthoritativeState = useCallback((nextState) => {
    authoritativeStateRef.current = nextState
    setGameState(nextState)
    setSyncedAtMs(Date.now())
    setErrorMessage('')
    setPendingPromotion(null)
  }, [])

  const applyClockUpdate = useCallback((clockData) => {
    setGameState((previous) => {
      if (!previous) {
        return previous
      }
      return {
        ...previous,
        white_time_remaining_ms: clockData.white_time_remaining_ms,
        black_time_remaining_ms: clockData.black_time_remaining_ms,
        turn: clockData.active_turn,
        is_clock_running: clockData.is_running,
      }
    })
    setSyncedAtMs(Date.now())
  }, [])

  const handlePlayerStatus = useCallback((statusPayload) => {
    setGameState((previous) => {
      if (!previous) {
        return previous
      }
      const field =
        statusPayload.color === 'WHITE' ? 'white_disconnected_at' : 'black_disconnected_at'
      return {
        ...previous,
        [field]: statusPayload.connected ? null : statusPayload.disconnected_at || new Date().toISOString(),
      }
    })
    setStatusNotice(
      statusPayload.connected
        ? `${statusPayload.username} connected.`
        : `${statusPayload.username} disconnected. Waiting up to 60 seconds to reconnect.`
    )
    if (
      statusPayload.connected &&
      authoritativeStateRef.current?.status === GAME_STATUS.WAITING
    ) {
      gamesApi
        .fetchGame(gameId)
        .then(applyAuthoritativeState)
        .catch(() => {})
    }
  }, [gameId, applyAuthoritativeState])

  const handleChatMessage = useCallback((chatPayload) => {
    setChatMessages((previous) => {
      if (previous.some((item) => item.id === chatPayload.id)) {
        return previous
      }
      return [...previous, chatPayload]
    })
  }, [])

  const handleSocketError = useCallback((errorPayload) => {
    if (authoritativeStateRef.current) {
      setGameState(authoritativeStateRef.current)
    }
    setErrorMessage(errorPayload.message || 'Move or action rejected by server.')
  }, [])

  useEffect(() => {
    let active = true
    gamesApi
      .fetchGame(gameId)
      .then((initialGame) => {
        if (active) {
          applyAuthoritativeState(initialGame)
        }
      })
      .catch((error) => {
        if (active) {
          setErrorMessage(error.message)
        }
      })
    chatApi
      .fetchMessages(gameId)
      .then((history) => {
        if (active && Array.isArray(history)) {
          setChatMessages(history)
        }
      })
      .catch(() => {})
    return () => {
      active = false
    }
  }, [gameId, applyAuthoritativeState])

  const {
    connectionStatus,
    sendMove,
    sendResign,
    sendDrawAction,
    requestClockSync,
    sendChatMessage,
  } = useGameSocket({
    gameId,
    enabled: Boolean(gameId && user),
    onState: applyAuthoritativeState,
    onClock: applyClockUpdate,
    onPlayerStatus: handlePlayerStatus,
    onChat: handleChatMessage,
    onError: handleSocketError,
  })

  const handleSendChat = useCallback(
    async (content, messageType) => {
      if (sendChatMessage(content, messageType)) {
        return true
      }
      try {
        const sent = await chatApi.sendMessage(gameId, content, messageType)
        handleChatMessage(sent)
        return true
      } catch (error) {
        setErrorMessage(error.message)
        return false
      }
    },
    [gameId, sendChatMessage, handleChatMessage]
  )

  const isGameActive = gameState?.status === GAME_STATUS.ACTIVE
  const anyDisconnected = Boolean(
    isGameActive && (gameState?.white_disconnected_at || gameState?.black_disconnected_at)
  )

  useEffect(() => {
    if (!anyDisconnected) {
      return undefined
    }
    const intervalId = window.setInterval(() => {
      setTickNowMs(Date.now())
    }, 1000)
    return () => window.clearInterval(intervalId)
  }, [anyDisconnected])

  const board = useMemo(
    () => (gameState ? parseFenBoard(gameState.current_fen) : null),
    [gameState]
  )

  useEffect(() => {
    if (!gameState || !premove) {
      return
    }
    const myColor =
      gameState.white_player?.id === user?.id
        ? 'WHITE'
        : gameState.black_player?.id === user?.id
          ? 'BLACK'
          : null
    if (!isGameActive || !myColor) {
      setPremove(null)
      return
    }
    if (gameState.turn !== myColor || !Array.isArray(gameState.legal_moves)) {
      return
    }
    if (gameState.legal_moves.length === 0) {
      return
    }
    const baseUci = `${premove.from}${premove.to}`
    const queenPromoUci = `${baseUci}q`
    setPremove(null)
    const chosenUci = gameState.legal_moves.includes(baseUci)
      ? baseUci
      : gameState.legal_moves.includes(queenPromoUci)
        ? queenPromoUci
        : ''
    if (!chosenUci) {
      return
    }
    const movePayload = {
      uci: chosenUci,
      move_number: gameState.move_count,
    }
    const optimisticPreview = applyLocalMove(
      gameState.current_fen,
      chosenUci,
      (gameState.moves || []).map((move) => move.uci)
    )
    if (optimisticPreview) {
      setGameState((previous) => ({
        ...previous,
        current_fen: optimisticPreview.fenAfter,
        turn: optimisticPreview.nextTurn,
        is_check: optimisticPreview.isCheck,
        last_move_uci: optimisticPreview.uci,
        legal_moves: [],
      }))
    }
    const sent = sendMove(movePayload)
    if (!sent) {
      if (authoritativeStateRef.current) {
        setGameState(authoritativeStateRef.current)
      }
      setErrorMessage('WebSocket disconnected. Reconnecting to server...')
    }
  }, [gameState, premove, isGameActive, user?.id, sendMove])

  if (!gameState) {
    return (
      <div className="card">
        {errorMessage ? (
          <>
            <div className="alert-error">{errorMessage}</div>
            <Link to={ROUTES.PLAY} className="btn btn-secondary">
              Back to Play Lobby
            </Link>
          </>
        ) : (
          <p className="muted">Loading game...</p>
        )}
      </div>
    )
  }

  const playerColor =
    user?.id === gameState.white_player?.id
      ? 'WHITE'
      : user?.id === gameState.black_player?.id
        ? 'BLACK'
        : null
  const isFlipped = playerColor === 'BLACK'
  const topColor = isFlipped ? 'WHITE' : 'BLACK'
  const bottomColor = isFlipped ? 'BLACK' : 'WHITE'
  const topPlayer = topColor === 'WHITE' ? gameState.white_player : gameState.black_player
  const bottomPlayer = bottomColor === 'WHITE' ? gameState.white_player : gameState.black_player
  const topRemainingMs =
    topColor === 'WHITE'
      ? gameState.white_time_remaining_ms
      : gameState.black_time_remaining_ms
  const bottomRemainingMs =
    bottomColor === 'WHITE'
      ? gameState.white_time_remaining_ms
      : gameState.black_time_remaining_ms
  const opponentDisconnectedAt =
    playerColor === 'WHITE' ? gameState.black_disconnected_at : gameState.white_disconnected_at
  const forfeitCountdown = secondsRemainingBeforeForfeit(
    opponentDisconnectedAt,
    gameState.reconnect_timeout_seconds || DEFAULT_RECONNECT_TIMEOUT_SECONDS,
    tickNowMs
  )

  const pendingDrawOfferFromOpponent =
    isGameActive &&
    gameState.draw_offered_by_id !== null &&
    gameState.draw_offered_by_id !== user?.id
  const pendingDrawOfferFromMe =
    isGameActive && gameState.draw_offered_by_id === user?.id

  const submitMoveToServer = (fromSquare, toSquare, promotion = '') => {
    const uciMove = `${fromSquare}${toSquare}${promotion}`
    const movePayload = {
      uci: uciMove,
      move_number: gameState.move_count,
    }
    const optimisticPreview = applyLocalMove(
      gameState.current_fen,
      uciMove,
      (gameState.moves || []).map((move) => move.uci)
    )
    if (optimisticPreview) {
      setGameState((previous) => ({
        ...previous,
        current_fen: optimisticPreview.fenAfter,
        turn: optimisticPreview.nextTurn,
        is_check: optimisticPreview.isCheck,
        last_move_uci: optimisticPreview.uci,
        legal_moves: [],
      }))
    }
    const sent = sendMove(movePayload)
    if (!sent) {
      if (authoritativeStateRef.current) {
        setGameState(authoritativeStateRef.current)
      }
      setErrorMessage('WebSocket disconnected. Reconnecting to server...')
    }
  }

  const handleMoveAttempt = (fromSquare, toSquare) => {
    if (!isGameActive || !board) {
      return
    }
    if (isPromotionMove(board, fromSquare, toSquare)) {
      setPendingPromotion({ fromSquare, toSquare })
      return
    }
    submitMoveToServer(fromSquare, toSquare)
  }

  const handleCopyRoomCode = async () => {
    if (!gameState.room_code) {
      return
    }
    try {
      await navigator.clipboard.writeText(gameState.room_code)
      setCopiedCode(true)
      window.setTimeout(() => setCopiedCode(false), CLIPBOARD_FEEDBACK_MS)
    } catch {
      setStatusNotice(`Room code: ${gameState.room_code}`)
    }
  }

  const handleResign = async () => {
    setConfirmingResign(false)
    if (sendResign()) {
      return
    }
    try {
      const updated = await gamesApi.resignGame(gameId)
      applyAuthoritativeState(updated)
    } catch (error) {
      setErrorMessage(error.message)
    }
  }

  const handleDrawAction = async (action) => {
    if (sendDrawAction(action)) {
      return
    }
    try {
      const updated = await gamesApi.sendDrawAction(gameId, action)
      applyAuthoritativeState(updated)
    } catch (error) {
      setErrorMessage(error.message)
    }
  }

  const handleClockExpire = () => {
    if (!requestClockSync()) {
      gamesApi.checkTimeout(gameId).then(applyAuthoritativeState).catch(() => {})
    }
  }

  return (
    <div className="game-layout">
      <div className="board-column">
        <div className="player-bar">
          <div>
            <strong>{topPlayer?.username || 'Waiting for opponent...'}</strong>{' '}
            {topPlayer && <span className="muted">({topPlayer.rating})</span>}
          </div>
          <GameClock
            timeRemainingMs={topRemainingMs}
            syncedAtMs={syncedAtMs}
            isRunning={isGameActive && gameState.is_clock_running !== false && gameState.turn === topColor}
            onExpire={handleClockExpire}
          />
        </div>

        <ChessBoard
          fen={gameState.current_fen}
          legalMoves={gameState.legal_moves}
          lastMoveUci={gameState.last_move_uci}
          isCheck={gameState.is_check}
          turn={gameState.turn}
          flipped={isFlipped}
          interactive={isGameActive && Boolean(playerColor)}
          allowedColor={playerColor}
          boardTheme={boardTheme}
          enablePremoves
          premove={premove}
          onPremoveSet={setPremove}
          moveMarkers={
            gameState.status === GAME_STATUS.COMPLETED
              ? buildCoachMoveMarkers(null, gameState)
              : []
          }
          onMoveAttempt={handleMoveAttempt}
        />

        {premove && (
          <div className="premove-banner">
            <span>
              Premove queued: <strong>{premove.from} → {premove.to}</strong>
            </span>
            <button
              type="button"
              className="btn btn-secondary notification-small-btn"
              onClick={() => setPremove(null)}
            >
              Cancel
            </button>
          </div>
        )}

        <div className="player-bar">
          <div>
            <strong>{bottomPlayer?.username || 'Waiting for opponent...'}</strong>{' '}
            {bottomPlayer && <span className="muted">({bottomPlayer.rating})</span>}
          </div>
          <GameClock
            timeRemainingMs={bottomRemainingMs}
            syncedAtMs={syncedAtMs}
            isRunning={isGameActive && gameState.is_clock_running !== false && gameState.turn === bottomColor}
            onExpire={handleClockExpire}
          />
        </div>
      </div>

      <div className="side-column">
        <div className="card">
          <div className="section-header" style={{ marginBottom: '0.5rem' }}>
            <h3 style={{ margin: 0 }}>
              {formatTimeControl(
                gameState.time_control_category,
                gameState.initial_seconds,
                gameState.increment_seconds
              )}
            </h3>
            <div className="row-actions" style={{ alignItems: 'center' }}>
              <span className={`badge ${gameState.is_rated ? 'badge-active' : ''}`}>
                {gameState.is_rated ? 'RATED' : 'CASUAL'}
              </span>
              <span
                className={`badge ${
                  connectionStatus === 'connected' ? 'badge-active' : 'badge-suspended'
                }`}
              >
                {connectionStatus}
              </span>
            </div>
          </div>

          {gameState.status === GAME_STATUS.WAITING && gameState.room_code && (
            <div className="room-code-box">
              <div>
                <div className="muted" style={{ fontSize: '0.82rem' }}>
                  Share this room code with your friend:
                </div>
                <div className="room-code-value">{gameState.room_code}</div>
              </div>
              <button type="button" className="btn btn-secondary" onClick={handleCopyRoomCode}>
                {copiedCode ? 'Copied!' : 'Copy'}
              </button>
            </div>
          )}

          {forfeitCountdown !== null && (
            <div className="alert-error" style={{ marginBottom: '0.75rem' }}>
              Opponent disconnected — forfeit in {forfeitCountdown}s if they do not reconnect.
            </div>
          )}

          {errorMessage && <div className="alert-error">{errorMessage}</div>}
          {statusNotice && !errorMessage && (
            <div className="alert-success">{statusNotice}</div>
          )}

          {gameState.status === GAME_STATUS.COMPLETED && (
            <div className="alert-success">
              <strong>Game Over:</strong>{' '}
              {formatOutcomeLabel(gameState.result, gameState.termination)}
            </div>
          )}

          {isGameActive && (
            <p className="muted" style={{ margin: '0.25rem 0 0.75rem 0' }}>
              Turn: <strong>{gameState.turn}</strong>
              {gameState.is_check ? ' · CHECK' : ''}
              {playerColor ? ` · You play ${playerColor}` : ''}
            </p>
          )}

          {pendingDrawOfferFromOpponent && (
            <div className="draw-banner">
              <span>Opponent offered a draw.</span>
              <div className="row-actions">
                <button
                  type="button"
                  className="btn"
                  onClick={() => handleDrawAction('ACCEPT')}
                >
                  Accept
                </button>
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => handleDrawAction('DECLINE')}
                >
                  Decline
                </button>
              </div>
            </div>
          )}

          {isGameActive && (
            <div className="row-actions" style={{ marginBottom: '0.75rem' }}>
              {!pendingDrawOfferFromOpponent && (
                <button
                  type="button"
                  className="btn btn-secondary"
                  disabled={pendingDrawOfferFromMe}
                  onClick={() => handleDrawAction('OFFER')}
                >
                  {pendingDrawOfferFromMe ? 'Draw Offered' : 'Offer Draw'}
                </button>
              )}
              {confirmingResign ? (
                <>
                  <button type="button" className="btn btn-danger" onClick={handleResign}>
                    Confirm Resign
                  </button>
                  <button
                    type="button"
                    className="btn btn-secondary"
                    onClick={() => setConfirmingResign(false)}
                  >
                    Cancel
                  </button>
                </>
              ) : (
                <button
                  type="button"
                  className="btn btn-danger"
                  onClick={() => setConfirmingResign(true)}
                >
                  Resign
                </button>
              )}
            </div>
          )}

          <MoveListPanel moves={gameState.moves} />

          {gameState.status === GAME_STATUS.WAITING && (
            <div className="row-actions" style={{ marginTop: '0.75rem' }}>
              <button
                type="button"
                className="btn"
                onClick={() => setShowInviteModal(true)}
              >
                Invite Friend
              </button>
            </div>
          )}

          <GameChatPanel
            messages={chatMessages}
            currentUserId={user?.id}
            disabled={gameState.status === GAME_STATUS.COMPLETED}
            onSendMessage={handleSendChat}
          />

          <div className="row-actions" style={{ marginTop: '1rem' }}>
            {gameState.status === GAME_STATUS.COMPLETED && (
              <>
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => setSummaryDismissed(false)}
                >
                  View Summary
                </button>
                <Link to={gameReplayPath(gameState.game_id)} className="btn">
                  Replay / Share
                </Link>
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => gamesApi.downloadGamePgn(gameState.game_id)}
                >
                  Download PGN
                </button>
              </>
            )}
            <Link to={ROUTES.PLAY} className="btn btn-secondary">
              Back to Lobby
            </Link>
          </div>
        </div>
      </div>

      <GameOverModal
        open={gameState.status === GAME_STATUS.COMPLETED && !summaryDismissed}
        result={gameState.result}
        termination={gameState.termination}
        whiteLabel={gameState.white_player?.username || 'White'}
        blackLabel={gameState.black_player?.username || 'Black'}
        playerColor={playerColor}
        playerRating={
          playerColor === 'WHITE'
            ? gameState.white_player?.rating
            : playerColor === 'BLACK'
              ? gameState.black_player?.rating
              : null
        }
        ratingDelta={
          user?.id && gameState.rating_changes?.[String(user.id)]
            ? gameState.rating_changes[String(user.id)].rating_delta
            : null
        }
        isRated={gameState.is_rated}
        moveCount={gameState.move_count}
        timeControlLabel={formatTimeControl(
          gameState.time_control_category,
          gameState.initial_seconds,
          gameState.increment_seconds
        )}
        primaryActionLabel="Game Review"
        onPrimaryAction={() => navigate(`${gameReplayPath(gameState.game_id)}?review=1`)}
        newGameLabel="New Game"
        onNewGame={() => navigate(ROUTES.PLAY)}
        rematchLabel="Rematch"
        onRematch={async () => {
          const opponent =
            playerColor === 'WHITE' ? gameState.black_player : gameState.white_player
          if (gameState.mode === 'PRIVATE' && opponent?.id) {
            try {
              const rematchGame = await createFriendChallenge({
                friendId: opponent.id,
                initialSeconds: gameState.initial_seconds,
                incrementSeconds: gameState.increment_seconds,
                isRated: gameState.is_rated,
              })
              navigate(gameRoomPath(rematchGame.game_id))
              return
            } catch (error) {
              setErrorMessage(error.message)
              return
            }
          }
          navigate(ROUTES.PLAY)
        }}
        onClose={() => setSummaryDismissed(true)}
      />

      {showInviteModal && (
        <GameInviteModal
          gameId={gameState.game_id}
          onClose={() => setShowInviteModal(false)}
        />
      )}

      {pendingPromotion && (
        <PromotionModal
          color={playerColor || gameState.turn}
          onSelect={(pieceCode) => {
            submitMoveToServer(pendingPromotion.fromSquare, pendingPromotion.toSquare, pieceCode)
            setPendingPromotion(null)
          }}
          onCancel={() => setPendingPromotion(null)}
        />
      )}
    </div>
  )
}
