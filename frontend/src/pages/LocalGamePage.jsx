import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { GAME_RESULT, GAME_STATUS, MILLISECONDS_PER_SECOND } from '../app/constants'
import { ROUTES } from '../app/routes'
import AIAnalysisPanel from '../components/AIAnalysisPanel'
import ChessBoard from '../components/ChessBoard'
import GameClock from '../components/GameClock'
import GameOverModal from '../components/GameOverModal'
import MoveListPanel from '../components/MoveListPanel'
import OpeningBookPanel from '../components/OpeningBookPanel'
import PromotionModal from '../components/PromotionModal'
import { useTheme } from '../context/ThemeContext'
import { isPromotionMove, parseFenBoard, STARTING_FEN } from '../features/chess/fenUtils'
import { formatOutcomeLabel } from '../features/chess/gameFormatters'
import { applyLocalMove, getLocalLegalMoves } from '../features/chess/localChessRules'
import { buildCoachMoveMarkers } from '../features/chess/moveMarkers'
import { gamesApi } from '../services/gamesApi'
import { puzzlesApi } from '../services/puzzlesApi'

const NO_CLOCK_CONTROL = { label: 'No Clock', initialSeconds: 0, incrementSeconds: 0 }

function createInitialLocalState(timeControl) {
  const initialMs = timeControl.initialSeconds * MILLISECONDS_PER_SECOND
  return {
    fen: STARTING_FEN,
    uciHistory: [],
    turn: 'WHITE',
    isCheck: false,
    legalMoves: getLocalLegalMoves(STARTING_FEN).map((move) => move.uci),
    moves: [],
    lastMoveUci: '',
    status: GAME_STATUS.ACTIVE,
    result: GAME_RESULT.ONGOING,
    termination: 'NONE',
    whiteTimeRemainingMs: initialMs,
    blackTimeRemainingMs: initialMs,
    incrementSeconds: timeControl.incrementSeconds,
    hasClock: timeControl.initialSeconds > 0,
    turnStartedAtMs: Date.now(),
  }
}

export default function LocalGamePage() {
  const [timeControls, setTimeControls] = useState([NO_CLOCK_CONTROL])
  const [selectedControl, setSelectedControl] = useState(NO_CLOCK_CONTROL)
  const [gameState, setGameState] = useState(() => createInitialLocalState(NO_CLOCK_CONTROL))

  useEffect(() => {
    let active = true
    gamesApi
      .fetchTimeControls()
      .then((presets) => {
        if (!active || !Array.isArray(presets) || presets.length === 0) {
          return
        }
        const options = [
          NO_CLOCK_CONTROL,
          ...presets.slice(0, 6).map((preset) => ({
            label: `${preset.label} ${preset.category.charAt(0) + preset.category.slice(1).toLowerCase()}`,
            initialSeconds: preset.initial_seconds,
            incrementSeconds: preset.increment_seconds,
          })),
        ]
        setTimeControls(options)
      })
      .catch(() => {})
    return () => {
      active = false
    }
  }, [])
  const [flipped, setFlipped] = useState(false)
  const { boardTheme } = useTheme()
  const [analysisArrows, setAnalysisArrows] = useState([])
  const [openingInfo, setOpeningInfo] = useState(null)
  const [pendingPromotion, setPendingPromotion] = useState(null)
  const [summaryDismissed, setSummaryDismissed] = useState(false)

  useEffect(() => {
    let cancelled = false
    puzzlesApi
      .fetchOpeningForMoves(gameState.uciHistory)
      .then((result) => {
        if (!cancelled) {
          setOpeningInfo(result.current || result)
        }
      })
      .catch(() => {})
    return () => {
      cancelled = true
    }
  }, [gameState.uciHistory])

  const handleBestMovesChange = useCallback((arrows) => {
    setAnalysisArrows(arrows)
  }, [])

  const board = useMemo(() => parseFenBoard(gameState.fen), [gameState.fen])

  const resetGame = (timeControl = selectedControl) => {
    setSelectedControl(timeControl)
    setPendingPromotion(null)
    setGameState(createInitialLocalState(timeControl))
  }

  const executeMove = useCallback((fromSquare, toSquare, promotion = '') => {
    setGameState((previous) => {
      if (previous.status !== 'ACTIVE') {
        return previous
      }
      const uciMove = `${fromSquare}${toSquare}${promotion}`
      const moveOutcome = applyLocalMove(previous.fen, uciMove, previous.uciHistory)
      if (!moveOutcome) {
        return previous
      }

      const nowMs = Date.now()
      const elapsedMs = previous.hasClock ? Math.max(0, nowMs - previous.turnStartedAtMs) : 0
      const incrementMs =
        moveOutcome.result === GAME_RESULT.ONGOING
          ? previous.incrementSeconds * MILLISECONDS_PER_SECOND
          : 0
      const nextWhiteMs =
        previous.turn === 'WHITE'
          ? Math.max(0, previous.whiteTimeRemainingMs - elapsedMs) + incrementMs
          : previous.whiteTimeRemainingMs
      const nextBlackMs =
        previous.turn === 'BLACK'
          ? Math.max(0, previous.blackTimeRemainingMs - elapsedMs) + incrementMs
          : previous.blackTimeRemainingMs

      return {
        ...previous,
        fen: moveOutcome.fenAfter,
        uciHistory: [...previous.uciHistory, moveOutcome.uci],
        turn: moveOutcome.nextTurn,
        isCheck: moveOutcome.isCheck,
        legalMoves: moveOutcome.result === 'ONGOING' ? moveOutcome.legalMoves : [],
        moves: [
          ...previous.moves,
          { move_number: previous.moves.length + 1, notation: moveOutcome.san },
        ],
        lastMoveUci: moveOutcome.uci,
        status: moveOutcome.result === 'ONGOING' ? 'ACTIVE' : 'COMPLETED',
        result: moveOutcome.result,
        termination: moveOutcome.termination,
        whiteTimeRemainingMs: nextWhiteMs,
        blackTimeRemainingMs: nextBlackMs,
        turnStartedAtMs: nowMs,
      }
    })
  }, [])

  const handleMoveAttempt = (fromSquare, toSquare) => {
    if (gameState.status !== 'ACTIVE') {
      return
    }
    if (isPromotionMove(board, fromSquare, toSquare)) {
      setPendingPromotion({ fromSquare, toSquare })
      return
    }
    executeMove(fromSquare, toSquare)
  }

  const handleTimeout = useCallback((flaggedColor) => {
    setGameState((previous) => {
      if (previous.status !== 'ACTIVE' || !previous.hasClock) {
        return previous
      }
      return {
        ...previous,
        status: 'COMPLETED',
        result: flaggedColor === 'WHITE' ? 'BLACK_WIN' : 'WHITE_WIN',
        termination: 'TIMEOUT',
        legalMoves: [],
        whiteTimeRemainingMs:
          flaggedColor === 'WHITE' ? 0 : previous.whiteTimeRemainingMs,
        blackTimeRemainingMs:
          flaggedColor === 'BLACK' ? 0 : previous.blackTimeRemainingMs,
      }
    })
  }, [])

  const handleResign = () => {
    setGameState((previous) => ({
      ...previous,
      status: 'COMPLETED',
      result: previous.turn === 'WHITE' ? 'BLACK_WIN' : 'WHITE_WIN',
      termination: 'RESIGNATION',
      legalMoves: [],
    }))
  }

  const handleDraw = () => {
    setGameState((previous) => ({
      ...previous,
      status: 'COMPLETED',
      result: 'DRAW',
      termination: 'DRAW_AGREEMENT',
      legalMoves: [],
    }))
  }

  const topColor = flipped ? 'WHITE' : 'BLACK'
  const bottomColor = flipped ? 'BLACK' : 'WHITE'

  return (
    <div className="game-layout">
      <div className="board-column">
        <div className="player-bar">
          <strong>{topColor === 'WHITE' ? 'Player 1 (White)' : 'Player 2 (Black)'}</strong>
          {gameState.hasClock && (
            <GameClock
              timeRemainingMs={
                topColor === 'WHITE'
                  ? gameState.whiteTimeRemainingMs
                  : gameState.blackTimeRemainingMs
              }
              syncedAtMs={gameState.turnStartedAtMs}
              isRunning={gameState.status === 'ACTIVE' && gameState.turn === topColor}
              onExpire={() => handleTimeout(topColor)}
            />
          )}
        </div>

        <ChessBoard
          fen={gameState.fen}
          legalMoves={gameState.legalMoves}
          lastMoveUci={gameState.lastMoveUci}
          isCheck={gameState.isCheck}
          turn={gameState.turn}
          flipped={flipped}
          interactive={gameState.status === GAME_STATUS.ACTIVE}
          boardTheme={boardTheme}
          arrows={analysisArrows}
          moveMarkers={
            gameState.status === GAME_STATUS.COMPLETED
              ? buildCoachMoveMarkers(null, {
                  status: gameState.status,
                  result: gameState.result,
                  termination: gameState.termination,
                  current_fen: gameState.fen,
                  last_move_uci: gameState.lastMoveUci,
                })
              : []
          }
          onMoveAttempt={handleMoveAttempt}
        />

        <div className="player-bar">
          <strong>{bottomColor === 'WHITE' ? 'Player 1 (White)' : 'Player 2 (Black)'}</strong>
          {gameState.hasClock && (
            <GameClock
              timeRemainingMs={
                bottomColor === 'WHITE'
                  ? gameState.whiteTimeRemainingMs
                  : gameState.blackTimeRemainingMs
              }
              syncedAtMs={gameState.turnStartedAtMs}
              isRunning={gameState.status === 'ACTIVE' && gameState.turn === bottomColor}
              onExpire={() => handleTimeout(bottomColor)}
            />
          )}
        </div>
      </div>

      <div className="side-column">
        <div className="card">
          <h3 style={{ marginTop: 0 }}>Local Two-Player</h3>
          <p className="muted" style={{ fontSize: '0.88rem' }}>
            Guest-friendly pass-and-play game on one device. Not rated and not saved.
          </p>

          <div className="row-actions" style={{ marginBottom: '0.75rem' }}>
            {timeControls.map((control) => (
              <button
                key={control.label}
                type="button"
                className={`btn ${
                  selectedControl.label === control.label ? '' : 'btn-secondary'
                }`}
                onClick={() => resetGame(control)}
              >
                {control.label}
              </button>
            ))}
          </div>

          {gameState.status === GAME_STATUS.COMPLETED && (
            <div className="alert-success" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.5rem' }}>
              <span>
                <strong>Game Over:</strong>{' '}
                {formatOutcomeLabel(gameState.result, gameState.termination)}
              </span>
              <button
                type="button"
                className="btn btn-secondary notification-small-btn"
                onClick={() => setSummaryDismissed(false)}
              >
                Summary
              </button>
            </div>
          )}

          <div className="row-actions" style={{ marginBottom: '0.75rem' }}>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => setFlipped((previousFlipped) => !previousFlipped)}
            >
              Flip Board
            </button>
            <button type="button" className="btn btn-secondary" onClick={() => resetGame()}>
              New Game
            </button>
            {gameState.status === 'ACTIVE' && (
              <>
                <button type="button" className="btn btn-secondary" onClick={handleDraw}>
                  Agree Draw
                </button>
                <button type="button" className="btn btn-danger" onClick={handleResign}>
                  Resign ({gameState.turn})
                </button>
              </>
            )}
          </div>

          <AIAnalysisPanel
            fen={gameState.fen}
            onBestMovesChange={handleBestMovesChange}
          />

          <OpeningBookPanel
            opening={openingInfo}
            canPlayBookMoves={gameState.status === GAME_STATUS.ACTIVE}
            onPlayBookMove={(uci) =>
              executeMove(uci.slice(0, 2), uci.slice(2, 4), uci[4] || '')
            }
          />

          <MoveListPanel moves={gameState.moves} />

          <div className="row-actions" style={{ marginTop: '1rem' }}>
            <Link to={ROUTES.HOME} className="btn btn-secondary">
              Dashboard
            </Link>
          </div>
        </div>
      </div>

      <GameOverModal
        open={gameState.status === GAME_STATUS.COMPLETED && !summaryDismissed}
        result={gameState.result}
        termination={gameState.termination}
        whiteLabel="White"
        blackLabel="Black"
        moveCount={gameState.moves.length}
        timeControlLabel={selectedControl.label}
        primaryActionLabel="Review Board"
        onPrimaryAction={() => setSummaryDismissed(true)}
        newGameLabel="New Game"
        onNewGame={() => {
          setSummaryDismissed(false)
          resetGame()
        }}
        rematchLabel="Rematch"
        onRematch={() => {
          setSummaryDismissed(false)
          resetGame()
        }}
        onClose={() => setSummaryDismissed(true)}
      />

      {pendingPromotion && (
        <PromotionModal
          color={gameState.turn}
          onSelect={(pieceCode) => {
            executeMove(pendingPromotion.fromSquare, pendingPromotion.toSquare, pieceCode)
            setPendingPromotion(null)
          }}
          onCancel={() => setPendingPromotion(null)}
        />
      )}
    </div>
  )
}
