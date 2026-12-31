import { useCallback, useEffect, useMemo, useState } from 'react'
import { defaultPieces } from 'react-chessboard'
import { Link, useNavigate } from 'react-router-dom'
import {
  AI_COACH_PLAYER_REVEAL_MS,
  AI_DEFAULT_DIFFICULTY,
  AI_DEFAULT_ELO_RATING,
  AI_MIN_THINK_DISPLAY_MS,
  COACH_HINT_ARROW_COLOR,
  DEFAULT_EVAL_TEXT,
  DEFAULT_INCREMENT_SECONDS,
  DEFAULT_INITIAL_SECONDS,
  GAME_RESULT,
  GAME_STATUS,
  MOVE_CLASSIFICATION,
  PLAYER_COLOR,
  TERMINATION_TYPE,
} from '../app/constants'
import { gameReplayPath, ROUTES } from '../app/routes'
import AIAnalysisPanel from '../components/AIAnalysisPanel'
import ChessBoard from '../components/ChessBoard'
import EvalBar from '../components/EvalBar'
import GameOverModal from '../components/GameOverModal'
import MoveListPanel from '../components/MoveListPanel'
import OpeningBookPanel from '../components/OpeningBookPanel'
import PromotionModal from '../components/PromotionModal'
import { useAuth } from '../context/AuthContext'
import { useTheme } from '../context/ThemeContext'
import { isPromotionMove, parseFenBoard, STARTING_FEN } from '../features/chess/fenUtils'
import { formatOutcomeLabel } from '../features/chess/gameFormatters'
import { applyLocalMove } from '../features/chess/localChessRules'
import {
  buildCoachMoveMarkers,
  buildMoveArrow,
  buildPlayerMoveMarker,
} from '../features/chess/moveMarkers'
import { aiApi } from '../services/aiApi'
import { gamesApi } from '../services/gamesApi'

const CLASSIFICATION_BADGE_MAP = {
  [MOVE_CLASSIFICATION.BRILLIANT]: 'badge-brilliant',
  [MOVE_CLASSIFICATION.GREAT]: 'badge-great',
  [MOVE_CLASSIFICATION.BOOK]: 'badge-book',
  [MOVE_CLASSIFICATION.BEST]: 'badge-active',
  [MOVE_CLASSIFICATION.GOOD]: 'badge-active',
  [MOVE_CLASSIFICATION.INACCURACY]: 'badge-warning',
  [MOVE_CLASSIFICATION.MISTAKE]: 'badge-suspended',
  [MOVE_CLASSIFICATION.BLUNDER]: 'badge-suspended',
  [MOVE_CLASSIFICATION.INFO]: '',
}

function resolvePlayColor(selectedColorOption) {
  if (selectedColorOption === PLAYER_COLOR.RANDOM) {
    return Math.random() < 0.5 ? PLAYER_COLOR.WHITE : PLAYER_COLOR.BLACK
  }
  return selectedColorOption
}

function buildNextGameState(previousState, responseState) {
  if (previousState.is_guest) {
    return {
      ...previousState,
      ...responseState,
      moves: [...(previousState.moves || []), ...(responseState.appended_moves || [])],
    }
  }
  return responseState
}

function resolveRevealWaitMs(isCoachMode, hasPreview, hasAiReply, elapsedMs) {
  if (!hasAiReply) {
    return 0
  }
  const remainingThinkMs = Math.max(0, AI_MIN_THINK_DISPLAY_MS - elapsedMs)
  if (isCoachMode && hasPreview) {
    return Math.max(AI_COACH_PLAYER_REVEAL_MS, remainingThinkMs)
  }
  return remainingThinkMs
}

export default function PlayAIPage() {
  const navigate = useNavigate()
  const { user } = useAuth()
  const [difficulties, setDifficulties] = useState([])
  const [selectedDifficulty, setSelectedDifficulty] = useState(AI_DEFAULT_DIFFICULTY)
  const [selectedColorOption, setSelectedColorOption] = useState(PLAYER_COLOR.WHITE)
  const [coachMode, setCoachMode] = useState(true)
  const [levelsExpanded, setLevelsExpanded] = useState(true)
  const [gameState, setGameState] = useState(null)
  const [coachFeedback, setCoachFeedback] = useState(null)
  const [coachMarkers, setCoachMarkers] = useState([])
  const [coachClassificationCounts, setCoachClassificationCounts] = useState({})
  const [summaryDismissed, setSummaryDismissed] = useState(false)
  const [premove, setPremove] = useState(null)
  const { boardTheme } = useTheme()
  const [analysisArrows, setAnalysisArrows] = useState([])
  const [pendingPromotion, setPendingPromotion] = useState(null)
  const [isThinking, setIsThinking] = useState(false)
  const [isHintLoading, setIsHintLoading] = useState(false)
  const [errorMessage, setErrorMessage] = useState('')

  useEffect(() => {
    aiApi
      .fetchDifficulties()
      .then(setDifficulties)
      .catch((error) => setErrorMessage(error.message))
  }, [])

  const handleBestMovesChange = useCallback((arrows) => {
    setAnalysisArrows(arrows)
  }, [])

  const activeDifficultyMeta = useMemo(
    () => difficulties.find((item) => item.key === selectedDifficulty) || null,
    [difficulties, selectedDifficulty]
  )

  const board = useMemo(
    () => (gameState ? parseFenBoard(gameState.current_fen) : null),
    [gameState]
  )

  const handleStartGame = async () => {
    setErrorMessage('')
    setPendingPromotion(null)
    setAnalysisArrows([])
    setCoachMarkers([])
    setCoachClassificationCounts({})
    setSummaryDismissed(false)
    setIsThinking(true)
    const resolvedColor = resolvePlayColor(selectedColorOption)
    try {
      const createdGame = await aiApi.createGame({
        difficulty: selectedDifficulty,
        player_color: resolvedColor,
        coach_mode: coachMode,
        time_control: {
          initial_seconds: DEFAULT_INITIAL_SECONDS,
          increment_seconds: DEFAULT_INCREMENT_SECONDS,
        },
      })
      setGameState(createdGame)
      setCoachFeedback(createdGame.coach_feedback || null)
      setCoachMarkers(buildCoachMoveMarkers(createdGame.coach_feedback, createdGame))
    } catch (error) {
      setErrorMessage(error.message)
    } finally {
      setIsThinking(false)
    }
  }

  const submitMove = async (fromSquare, toSquare, promotion = '') => {
    if (!gameState || isThinking) {
      return
    }
    const uciMove = `${fromSquare}${toSquare}${promotion}`
    const snapshotBeforeMove = gameState
    const feedbackBeforeMove = coachFeedback
    const markersBeforeMove = coachMarkers
    const historyUci = gameState.is_guest
      ? gameState.move_history_uci || []
      : (gameState.moves || []).map((move) => move.uci)
    const playerPreview = applyLocalMove(gameState.current_fen, uciMove, historyUci)
    const matchedBookMove = snapshotBeforeMove.coach_mode
      ? snapshotBeforeMove.opening?.book_moves?.find((move) => move.uci === uciMove)
      : null

    setAnalysisArrows([])
    if (matchedBookMove) {
      setCoachMarkers([
        {
          fromSquare,
          toSquare,
          classification: MOVE_CLASSIFICATION.BOOK,
        },
      ])
      setCoachFeedback((previous) => ({
        ...(previous || {}),
        classification: MOVE_CLASSIFICATION.BOOK,
        move_uci: uciMove,
        move_comment: `${matchedBookMove.san} is a book move in the ${matchedBookMove.opening_name}!`,
      }))
    } else {
      setCoachMarkers([])
    }

    if (playerPreview) {
      setGameState((previous) => ({
        ...previous,
        current_fen: playerPreview.fenAfter,
        turn: playerPreview.nextTurn,
        is_check: playerPreview.isCheck,
        last_move_uci: playerPreview.uci,
        legal_moves: [],
      }))
    }

    setErrorMessage('')
    setIsThinking(true)
    const requestStartedAtMs = Date.now()
    try {
      const responseState = gameState.is_guest
        ? await aiApi.submitGuestMove({
            fen: snapshotBeforeMove.current_fen,
            uci: uciMove,
            difficulty: snapshotBeforeMove.difficulty,
            player_color: snapshotBeforeMove.player_color,
            coach_mode: Boolean(snapshotBeforeMove.coach_mode),
            move_history_uci: historyUci,
          })
        : await aiApi.submitMove(snapshotBeforeMove.game_id, { uci: uciMove })

      if (
        snapshotBeforeMove.coach_mode &&
        responseState.coach_feedback &&
        !(responseState.status === GAME_STATUS.COMPLETED && responseState.last_ai_move_uci)
      ) {
        setCoachFeedback(responseState.coach_feedback)
        setCoachMarkers(buildPlayerMoveMarker(responseState.coach_feedback))
      }

      const elapsedMs = Date.now() - requestStartedAtMs
      const waitMs = resolveRevealWaitMs(
        Boolean(snapshotBeforeMove.coach_mode),
        Boolean(playerPreview),
        Boolean(responseState.last_ai_move_uci),
        elapsedMs
      )
      if (waitMs > 0) {
        await new Promise((resolve) => window.setTimeout(resolve, waitMs))
      }

      const nextGameState = buildNextGameState(snapshotBeforeMove, responseState)

      setGameState(nextGameState)
      if (responseState.coach_feedback) {
        setCoachFeedback(responseState.coach_feedback)
        setCoachMarkers(buildCoachMoveMarkers(responseState.coach_feedback, nextGameState))
        const turnClassification = responseState.coach_feedback.classification
        if (turnClassification && turnClassification !== MOVE_CLASSIFICATION.INFO) {
          setCoachClassificationCounts((previous) => ({
            ...previous,
            [turnClassification]: (previous[turnClassification] || 0) + 1,
          }))
        }
      } else {
        setCoachMarkers(buildCoachMoveMarkers(null, nextGameState))
      }
    } catch (error) {
      setGameState(snapshotBeforeMove)
      setCoachFeedback(feedbackBeforeMove)
      setCoachMarkers(markersBeforeMove)
      setErrorMessage(error.message)
    } finally {
      setIsThinking(false)
    }
  }

  const handleMoveAttempt = (fromSquare, toSquare) => {
    if (!gameState || gameState.status !== GAME_STATUS.ACTIVE || !board) {
      return
    }
    if (isPromotionMove(board, fromSquare, toSquare)) {
      setPendingPromotion({ fromSquare, toSquare })
      return
    }
    submitMove(fromSquare, toSquare)
  }

  useEffect(() => {
    if (!gameState || !premove) {
      return
    }
    if (gameState.status !== GAME_STATUS.ACTIVE) {
      setPremove(null)
      return
    }
    if (isThinking || gameState.turn !== gameState.player_color) {
      return
    }
    const legalMoves = gameState.legal_moves || []
    if (legalMoves.length === 0) {
      return
    }
    const baseUci = `${premove.from}${premove.to}`
    const queenPromoUci = `${baseUci}q`
    setPremove(null)
    if (legalMoves.includes(baseUci)) {
      submitMove(premove.from, premove.to)
    } else if (legalMoves.includes(queenPromoUci)) {
      submitMove(premove.from, premove.to, 'q')
    }
  }, [gameState, premove, isThinking])

  const handleCoachHint = async () => {
    if (!gameState || gameState.status !== GAME_STATUS.ACTIVE || isHintLoading || isThinking) {
      return
    }
    if (gameState.turn !== gameState.player_color) {
      return
    }
    setIsHintLoading(true)
    setErrorMessage('')
    try {
      const analysis = await aiApi.analyzePosition(gameState.current_fen)
      const bestMove = analysis.best_moves?.[0]
      const hintArrow = buildMoveArrow(bestMove?.uci, COACH_HINT_ARROW_COLOR)
      if (bestMove && hintArrow) {
        setAnalysisArrows([hintArrow])
        setCoachFeedback((previous) => ({
          ...(previous || {}),
          classification: previous?.classification || MOVE_CLASSIFICATION.INFO,
          evaluation: analysis.evaluation,
          centipawns: bestMove.centipawns,
          tip_comment: `Hint: Consider playing ${bestMove.san} (${bestMove.uci}) — Eval ${bestMove.evaluation}.`,
        }))
      }
    } catch (error) {
      setErrorMessage(error.message)
    } finally {
      setIsHintLoading(false)
    }
  }

  const handleResign = async () => {
    if (!gameState) {
      return
    }
    if (gameState.is_guest) {
      setCoachMarkers([])
      setGameState((previous) => ({
        ...previous,
        status: GAME_STATUS.COMPLETED,
        result:
          previous.player_color === PLAYER_COLOR.WHITE
            ? GAME_RESULT.BLACK_WIN
            : GAME_RESULT.WHITE_WIN,
        termination: TERMINATION_TYPE.RESIGNATION,
        legal_moves: [],
      }))
      return
    }
    try {
      const resignedState = await aiApi.resignGame(gameState.game_id)
      setCoachMarkers([])
      setGameState(resignedState)
    } catch (error) {
      setErrorMessage(error.message)
    }
  }

  const WhiteKingIcon = defaultPieces.wK
  const BlackKingIcon = defaultPieces.bK

  if (!gameState) {
    const previewRating = activeDifficultyMeta?.elo_rating || AI_DEFAULT_ELO_RATING
    const previewFlipped = selectedColorOption === PLAYER_COLOR.BLACK

    return (
      <div className="game-layout">
        <div className="board-column">
          <div className="player-bar">
            <strong>
              {coachMode ? 'AI Coach' : 'Computer AI'} ({previewRating} Elo)
            </strong>
            <span className="badge">{coachMode ? 'COACH' : 'AI'}</span>
          </div>

          <ChessBoard
            fen={STARTING_FEN}
            legalMoves={[]}
            flipped={previewFlipped}
            interactive={false}
            boardTheme={boardTheme}
            onMoveAttempt={() => {}}
          />

          <div className="player-bar">
            <strong>{user ? `${user.username} (${user.rating})` : 'Guest'}</strong>
            <span className="badge">{user ? 'MEMBER' : 'GUEST'}</span>
          </div>
        </div>

        <div className="side-column">
          <div className="card ai-setup-card">
            <h2 className="ai-setup-title">
              {coachMode ? 'Play AI Coach' : 'Play Computer'}
            </h2>

            <div className="ai-mode-tabs">
              <button
                type="button"
                className={`btn ${!coachMode ? '' : 'btn-secondary'}`}
                onClick={() => setCoachMode(false)}
              >
                vs AI
              </button>
              <button
                type="button"
                className={`btn ${coachMode ? '' : 'btn-secondary'}`}
                onClick={() => setCoachMode(true)}
              >
                vs AI Coach
              </button>
            </div>

            <div className="ai-speech-row">
              <img src="/knight-logo.jpg" alt="AI Opponent" className="ai-avatar" />
              <div className="ai-speech-bubble">
                {coachMode
                  ? 'Welcome! I will evaluate your moves, explain mistakes, and coach you as we play.'
                  : 'Pick an AI rating and color, then hit Play to test yourself!'}
                {!user && (
                  <div className="ai-guest-note">
                    Guests can play 800 &amp; 1400 Elo.{' '}
                    <Link to={ROUTES.AUTH}>Sign in</Link> for 2000 &amp; 2600 Elo.
                  </div>
                )}
              </div>
            </div>

            {errorMessage && <div className="alert-error">{errorMessage}</div>}

            <div className="ai-setup-controls-row">
              <button
                type="button"
                className="ai-toggle-levels-btn"
                onClick={() => setLevelsExpanded((expanded) => !expanded)}
              >
                {activeDifficultyMeta ? activeDifficultyMeta.label : `${AI_DEFAULT_ELO_RATING} Elo`}{' '}
                {levelsExpanded ? '▲' : '▼'}
              </button>

              <div className="ai-color-picker">
                <span className="muted" style={{ fontSize: '0.82rem' }}>
                  Play As:
                </span>
                <button
                  type="button"
                  title="Play as White"
                  aria-label="Play as White"
                  className={`ai-color-btn ${
                    selectedColorOption === PLAYER_COLOR.WHITE ? 'ai-color-btn-active' : ''
                  }`}
                  onClick={() => setSelectedColorOption(PLAYER_COLOR.WHITE)}
                >
                  {WhiteKingIcon && <WhiteKingIcon />}
                </button>
                <button
                  type="button"
                  title="Random Color"
                  aria-label="Play as Random Color"
                  className={`ai-color-btn ${
                    selectedColorOption === PLAYER_COLOR.RANDOM ? 'ai-color-btn-active' : ''
                  }`}
                  onClick={() => setSelectedColorOption(PLAYER_COLOR.RANDOM)}
                >
                  ?
                </button>
                <button
                  type="button"
                  title="Play as Black"
                  aria-label="Play as Black"
                  className={`ai-color-btn ${
                    selectedColorOption === PLAYER_COLOR.BLACK ? 'ai-color-btn-active' : ''
                  }`}
                  onClick={() => setSelectedColorOption(PLAYER_COLOR.BLACK)}
                >
                  {BlackKingIcon && <BlackKingIcon />}
                </button>
              </div>
            </div>

            {levelsExpanded && (
              <div className="ai-level-list">
                {difficulties.map((difficulty) => {
                  const isLocked = !user && !difficulty.guest_allowed
                  const isSelected = selectedDifficulty === difficulty.key
                  return (
                    <button
                      key={difficulty.key}
                      type="button"
                      disabled={isLocked}
                      className={`ai-level-item ${isSelected ? 'ai-level-item-active' : ''}`}
                      onClick={() => setSelectedDifficulty(difficulty.key)}
                    >
                      <span>{difficulty.label}</span>
                      {isLocked && <span className="badge">Members</span>}
                    </button>
                  )
                })}
              </div>
            )}

            <button
              type="button"
              className="btn ai-play-cta"
              disabled={isThinking}
              onClick={handleStartGame}
            >
              {isThinking ? 'Starting...' : 'Play'}
            </button>
          </div>
        </div>
      </div>
    )
  }

  const isGameActive = gameState.status === GAME_STATUS.ACTIVE
  const isPlayerTurn = isGameActive && gameState.turn === gameState.player_color
  const isFlipped = gameState.player_color === PLAYER_COLOR.BLACK
  const isCoachGame = Boolean(gameState.coach_mode)

  return (
    <div className="game-layout">
      <div className="board-column">
        <div className="player-bar">
          <strong>
            {gameState.ai_opponent_name || (isCoachGame ? 'AI Coach' : 'Computer AI')} (
            {gameState.ai_rating || AI_DEFAULT_ELO_RATING} Elo)
          </strong>
          <span className="badge">{gameState.engine_name}</span>
        </div>

        <div className={isCoachGame ? 'board-with-eval' : ''}>
          {isCoachGame && (
            <EvalBar
              evaluation={coachFeedback?.evaluation || DEFAULT_EVAL_TEXT}
              centipawns={coachFeedback?.centipawns || 0}
              flipped={isFlipped}
            />
          )}
          <div style={{ flex: 1 }}>
            <ChessBoard
              fen={gameState.current_fen}
              legalMoves={gameState.legal_moves}
              lastMoveUci={gameState.last_move_uci}
              isCheck={gameState.is_check}
              turn={gameState.turn}
              flipped={isFlipped}
              interactive={isGameActive}
              allowedColor={gameState.player_color}
              boardTheme={boardTheme}
              enablePremoves
              premove={premove}
              onPremoveSet={setPremove}
              arrows={isPlayerTurn ? analysisArrows : []}
              moveMarkers={isCoachGame ? coachMarkers : []}
              onMoveAttempt={handleMoveAttempt}
            />
          </div>
        </div>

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
          <strong>{user ? user.username : 'Guest'}</strong>
          <span className="badge">{gameState.saved ? 'UNRATED · SAVED' : 'GUEST · UNSAVED'}</span>
        </div>
      </div>

      <div className="side-column">
        <div className="card">
          <div className="section-header" style={{ marginBottom: '0.75rem' }}>
            <h3 style={{ margin: 0 }}>{isCoachGame ? 'Play Coach' : 'vs Computer'}</h3>
            <span className="badge">{isThinking ? 'Thinking...' : gameState.status}</span>
          </div>

          {isCoachGame && coachFeedback && (
            <div className="coach-panel">
              <div className="ai-speech-row">
                <img src="/knight-logo.jpg" alt="AI Coach" className="ai-avatar" />
                <div className="coach-bubbles">
                  <div className="ai-speech-bubble">
                    {coachFeedback.classification !== MOVE_CLASSIFICATION.INFO && (
                      <span
                        className={`badge ${
                          CLASSIFICATION_BADGE_MAP[coachFeedback.classification] || ''
                        }`}
                        style={{ marginRight: '0.45rem' }}
                      >
                        {coachFeedback.classification}
                      </span>
                    )}
                    {coachFeedback.move_comment}
                  </div>
                  {coachFeedback.tip_comment && (
                    <div className="ai-speech-bubble coach-tip-bubble">
                      {coachFeedback.tip_comment}
                    </div>
                  )}
                </div>
              </div>
            </div>
          )}

          {errorMessage && <div className="alert-error">{errorMessage}</div>}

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
            {isCoachGame && isGameActive && (
              <button
                type="button"
                className="btn"
                disabled={!isPlayerTurn || isHintLoading || isThinking}
                onClick={handleCoachHint}
              >
                {isHintLoading ? 'Thinking...' : 'Coach Hint'}
              </button>
            )}
            <button
              type="button"
              className="btn btn-secondary"
              disabled={isThinking}
              onClick={handleStartGame}
            >
              Restart
            </button>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => {
                setGameState(null)
                setCoachFeedback(null)
                setCoachMarkers([])
                setCoachClassificationCounts({})
                setSummaryDismissed(false)
              }}
            >
              Change Mode
            </button>
            {isGameActive && (
              <button
                type="button"
                className="btn btn-danger"
                disabled={isThinking}
                onClick={handleResign}
              >
                Resign
              </button>
            )}
          </div>

          {gameState.saved && gameState.status === GAME_STATUS.COMPLETED && (
            <div className="row-actions" style={{ marginBottom: '0.75rem' }}>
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
            </div>
          )}

          <AIAnalysisPanel
            fen={gameState.current_fen}
            paused={!isPlayerTurn}
            onBestMovesChange={handleBestMovesChange}
          />

          <OpeningBookPanel
            opening={gameState.opening}
            canPlayBookMoves={isPlayerTurn && !isThinking}
            onPlayBookMove={(uci) =>
              submitMove(uci.slice(0, 2), uci.slice(2, 4), uci[4] || '')
            }
          />

          <MoveListPanel moves={gameState.moves} />
        </div>
      </div>

      <GameOverModal
        open={gameState.status === GAME_STATUS.COMPLETED && !summaryDismissed}
        result={gameState.result}
        termination={gameState.termination}
        whiteLabel={
          gameState.player_color === PLAYER_COLOR.WHITE
            ? user?.username || 'Guest'
            : gameState.ai_opponent_name || (isCoachGame ? 'AI Coach' : 'Computer AI')
        }
        blackLabel={
          gameState.player_color === PLAYER_COLOR.BLACK
            ? user?.username || 'Guest'
            : gameState.ai_opponent_name || (isCoachGame ? 'AI Coach' : 'Computer AI')
        }
        playerColor={gameState.player_color}
        moveCount={(gameState.moves || []).length}
        timeControlLabel={isCoachGame ? 'AI Coach' : 'vs AI'}
        classificationCounts={isCoachGame ? coachClassificationCounts : null}
        summaryComment={isCoachGame ? coachFeedback?.move_comment || '' : ''}
        primaryActionLabel={gameState.saved ? 'Game Review' : 'Review Board'}
        onPrimaryAction={() => {
          if (gameState.saved) {
            navigate(`${gameReplayPath(gameState.game_id)}?review=1`)
            return
          }
          setSummaryDismissed(true)
        }}
        newGameLabel="New Game"
        onNewGame={() => {
          setGameState(null)
          setCoachFeedback(null)
          setCoachMarkers([])
          setCoachClassificationCounts({})
          setSummaryDismissed(false)
        }}
        rematchLabel="Rematch"
        onRematch={handleStartGame}
        onClose={() => setSummaryDismissed(true)}
      />

      {pendingPromotion && (
        <PromotionModal
          color={gameState.player_color}
          onSelect={(pieceCode) => {
            submitMove(pendingPromotion.fromSquare, pendingPromotion.toSquare, pieceCode)
            setPendingPromotion(null)
          }}
          onCancel={() => setPendingPromotion(null)}
        />
      )}
    </div>
  )
}
