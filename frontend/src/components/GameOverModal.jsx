import { GAME_RESULT, MOVE_CLASSIFICATION, PLAYER_COLOR } from '../app/constants'
import { formatTermination } from '../features/chess/gameFormatters'
import { MOVE_MARKER_STYLES } from '../features/chess/moveMarkers'
import MoveMarkerBadge from './MoveMarkerBadge'

const TERMINATION_LABELS = {
  CHECKMATE: 'By Checkmate',
  TIMEOUT: 'On Time',
  RESIGNATION: 'By Resignation',
  STALEMATE: 'By Stalemate',
  REPETITION: 'By Repetition',
  INSUFFICIENT_MATERIAL: 'Insufficient Material',
  FIFTY_MOVE: 'Fifty-Move Rule',
  AGREEMENT: 'By Agreement',
  ABANDONED: 'By Abandonment',
}

const CLASSIFICATION_ORDER = [
  MOVE_CLASSIFICATION.BRILLIANT,
  MOVE_CLASSIFICATION.GREAT,
  MOVE_CLASSIFICATION.BEST,
  MOVE_CLASSIFICATION.GOOD,
  MOVE_CLASSIFICATION.BOOK,
  MOVE_CLASSIFICATION.INACCURACY,
  MOVE_CLASSIFICATION.MISTAKE,
  MOVE_CLASSIFICATION.BLUNDER,
]

function formatTerminationText(termination) {
  return TERMINATION_LABELS[termination] || formatTermination(termination) || 'Game Complete'
}

function buildResultScore(result) {
  if (result === GAME_RESULT.WHITE_WIN) {
    return '1 - 0'
  }
  if (result === GAME_RESULT.BLACK_WIN) {
    return '0 - 1'
  }
  return '½ - ½'
}

function resolveHeadline({ result, whiteLabel, blackLabel, playerColor }) {
  if (result === GAME_RESULT.DRAW) {
    return { title: 'Game Drawn', winnerColorText: 'Draw', didUserWin: false }
  }
  const whiteWon = result === GAME_RESULT.WHITE_WIN
  const winnerColorText = whiteWon ? 'White Won' : 'Black Won'
  const winnerName = whiteWon ? whiteLabel : blackLabel
  const didUserWin =
    (whiteWon && playerColor === PLAYER_COLOR.WHITE) ||
    (!whiteWon && playerColor === PLAYER_COLOR.BLACK)

  if (didUserWin) {
    return { title: 'You Won!', winnerColorText, didUserWin: true }
  }
  return {
    title: winnerName ? `${winnerName} Won` : winnerColorText,
    winnerColorText,
    didUserWin: false,
  }
}

function buildDefaultSummary({ result, termination, didUserWin }) {
  if (result === GAME_RESULT.DRAW) {
    return 'A hard-fought draw! Review the key moments to see where either side could press.'
  }
  const reasonText = formatTerminationText(termination).toLowerCase()
  if (didUserWin) {
    return `Great victory (${reasonText})! Check the game moves to lock in your winning ideas.`
  }
  return `Tough result (${reasonText}). Review the turning points to come back stronger next game.`
}

export default function GameOverModal({
  open,
  result,
  termination,
  whiteLabel = 'White',
  blackLabel = 'Black',
  playerColor = null,
  playerRating = null,
  ratingDelta = null,
  isRated = false,
  moveCount = 0,
  timeControlLabel = '',
  classificationCounts = null,
  summaryComment = '',
  primaryActionLabel = 'Game Review',
  onPrimaryAction,
  newGameLabel = 'New Game',
  onNewGame,
  rematchLabel = 'Rematch',
  onRematch,
  onClose,
}) {
  if (!open) {
    return null
  }

  const { title, winnerColorText, didUserWin } = resolveHeadline({
    result,
    whiteLabel,
    blackLabel,
    playerColor,
  })
  const terminationText = formatTerminationText(termination)
  const scoreText = buildResultScore(result)
  const fullMoveCount = Math.ceil((moveCount || 0) / 2)
  const summaryText = summaryComment || buildDefaultSummary({ result, termination, didUserWin })

  const activeClassifications = classificationCounts
    ? CLASSIFICATION_ORDER.filter((key) => (classificationCounts[key] || 0) > 0)
    : []

  return (
    <div className="modal-overlay" role="dialog" aria-modal="true" aria-label={title}>
      <div className="card gameover-modal">
        <button
          type="button"
          className="gameover-close-btn"
          aria-label="Close summary"
          onClick={onClose}
        >
          ×
        </button>

        <div className="gameover-header">
          <h2 className="gameover-title">
            {didUserWin && <span style={{ marginRight: '0.4rem' }}>🏆</span>}
            {title}
          </h2>
          <p className="gameover-subtitle">
            {winnerColorText} · {terminationText}
          </p>
        </div>

        {playerRating !== null && playerRating !== undefined && (
          <div className="gameover-rating-box">
            <div className="gameover-rating-row">
              <strong>{playerRating}</strong>
              {ratingDelta !== null && ratingDelta !== undefined && (
                <span
                  className={
                    ratingDelta >= 0 ? 'gameover-delta-positive' : 'gameover-delta-negative'
                  }
                >
                  {ratingDelta > 0 ? `+${ratingDelta}` : ratingDelta}
                </span>
              )}
            </div>
            <span className="muted">
              {isRated ? 'Rating · Rated' : 'Rating · Casual (Unrated)'}
            </span>
          </div>
        )}

        <div className="ai-speech-row" style={{ marginBottom: '0.9rem' }}>
          <img src="/knight-logo.jpg" alt="Coach Summary" className="ai-avatar" />
          <div className="ai-speech-bubble">{summaryText}</div>
        </div>

        {activeClassifications.length > 0 ? (
          <div className="gameover-stats-grid">
            {activeClassifications.map((key) => (
              <div key={key} className="gameover-stat-tile">
                <div className="gameover-stat-badge-row">
                  <span className="gameover-mini-badge-wrap">
                    <MoveMarkerBadge classification={key} />
                  </span>
                  <strong>{classificationCounts[key]}</strong>
                </div>
                <span className="muted">{MOVE_MARKER_STYLES[key]?.label || key}</span>
              </div>
            ))}
          </div>
        ) : (
          <div className="gameover-stats-grid">
            <div className="gameover-stat-tile">
              <strong>{scoreText}</strong>
              <span className="muted">Result</span>
            </div>
            <div className="gameover-stat-tile">
              <strong>{fullMoveCount}</strong>
              <span className="muted">Moves</span>
            </div>
            <div className="gameover-stat-tile">
              <strong>{timeControlLabel || (isRated ? 'Rated' : 'Casual')}</strong>
              <span className="muted">{timeControlLabel ? 'Format' : 'Mode'}</span>
            </div>
          </div>
        )}

        <div className="gameover-actions">
          <button
            type="button"
            className="btn gameover-primary-btn"
            onClick={onPrimaryAction || onClose}
          >
            ★ {primaryActionLabel}
          </button>
          <div className="gameover-secondary-row">
            {onNewGame && (
              <button type="button" className="btn btn-secondary" onClick={onNewGame}>
                {newGameLabel}
              </button>
            )}
            {onRematch && (
              <button type="button" className="btn btn-secondary" onClick={onRematch}>
                {rematchLabel}
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
