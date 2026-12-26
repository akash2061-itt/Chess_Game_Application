import { GAME_RESULT, MAX_DISPLAY_CP, MATE_CP_THRESHOLD, MOVE_CLASSIFICATION } from '../app/constants'
import { MOVE_MARKER_STYLES } from '../features/chess/moveMarkers'
import MoveMarkerBadge from './MoveMarkerBadge'

const REVIEW_ROWS = [
  MOVE_CLASSIFICATION.BRILLIANT,
  MOVE_CLASSIFICATION.GREAT,
  MOVE_CLASSIFICATION.BOOK,
  MOVE_CLASSIFICATION.BEST,
  MOVE_CLASSIFICATION.GOOD,
  MOVE_CLASSIFICATION.INACCURACY,
  MOVE_CLASSIFICATION.MISTAKE,
  MOVE_CLASSIFICATION.BLUNDER,
]

const GRAPH_WIDTH = 360
const GRAPH_HEIGHT = 76
const GRAPH_MID_Y = GRAPH_HEIGHT / 2

function clampEvalToY(centipawns) {
  if (centipawns >= MATE_CP_THRESHOLD) {
    return 4
  }
  if (centipawns <= -MATE_CP_THRESHOLD) {
    return GRAPH_HEIGHT - 4
  }
  const clamped = Math.max(-MAX_DISPLAY_CP, Math.min(MAX_DISPLAY_CP, centipawns || 0))
  return GRAPH_MID_Y - (clamped / MAX_DISPLAY_CP) * (GRAPH_MID_Y - 4)
}

function EvaluationGraph({ moves = [] }) {
  if (moves.length === 0) {
    return null
  }
  const points = [
    { x: 0, y: GRAPH_MID_Y, classification: null },
    ...moves.map((move, index) => ({
      x: ((index + 1) / moves.length) * GRAPH_WIDTH,
      y: clampEvalToY(move.centipawns),
      classification: move.classification,
    })),
  ]

  const lineCoords = points.map((point) => `${point.x.toFixed(1)},${point.y.toFixed(1)}`).join(' ')
  const whiteAreaCoords = `0,${GRAPH_HEIGHT} ${lineCoords} ${GRAPH_WIDTH},${GRAPH_HEIGHT}`

  return (
    <svg
      viewBox={`0 0 ${GRAPH_WIDTH} ${GRAPH_HEIGHT}`}
      className="review-eval-graph"
      preserveAspectRatio="none"
      aria-label="Evaluation graph"
    >
      <rect x="0" y="0" width={GRAPH_WIDTH} height={GRAPH_HEIGHT} fill="#312e2b" />
      <polygon points={whiteAreaCoords} fill="#f3f1ed" />
      <line
        x1="0"
        y1={GRAPH_MID_Y}
        x2={GRAPH_WIDTH}
        y2={GRAPH_MID_Y}
        stroke="rgba(120, 120, 120, 0.45)"
        strokeWidth="1"
      />
      {points.slice(1).map((point, index) => {
        if (
          point.classification === MOVE_CLASSIFICATION.GOOD ||
          !MOVE_MARKER_STYLES[point.classification]
        ) {
          return null
        }
        return (
          <circle
            key={index}
            cx={point.x}
            cy={point.y}
            r="3.2"
            fill={MOVE_MARKER_STYLES[point.classification].badgeBg}
          />
        )
      })}
    </svg>
  )
}

function buildReviewHeadline(result, moveCount) {
  if (result === GAME_RESULT.DRAW) {
    return 'A balanced battle ended in a draw. Let us review the turning points together!'
  }
  if (moveCount <= 16) {
    return 'Opening tactics decided this game quickly. Let us review so you come out ahead next time!'
  }
  return 'Middlegame tactics shaped the outcome. Let us review key moments to spot stronger ideas!'
}

export default function GameReviewSummaryModal({
  open,
  record,
  reviewData,
  onClose,
}) {
  if (!open || !record || !reviewData) {
    return null
  }

  const whiteName = record.white_player?.username || 'White'
  const blackName = record.black_player?.username || 'Black'
  const whiteStats = reviewData.summary?.white || {}
  const blackStats = reviewData.summary?.black || {}
  const whiteWon = record.result === GAME_RESULT.WHITE_WIN
  const blackWon = record.result === GAME_RESULT.BLACK_WIN
  const summaryMessage = buildReviewHeadline(record.result, reviewData.moves?.length || 0)

  return (
    <div
      className="modal-overlay"
      role="dialog"
      aria-modal="true"
      aria-label="Game Review Summary"
    >
      <div className="card gameover-modal review-breakdown-modal">
        <button
          type="button"
          className="gameover-close-btn"
          aria-label="Close review summary"
          onClick={onClose}
        >
          ×
        </button>

        <div className="review-modal-title-row">
          <span className="gameover-mini-badge-wrap">
            <MoveMarkerBadge classification={MOVE_CLASSIFICATION.BEST} />
          </span>
          <h2 className="gameover-title" style={{ fontSize: '1.3rem' }}>
            Game Review
          </h2>
        </div>

        <div className="ai-speech-row" style={{ marginBottom: '0.85rem' }}>
          <img src="/knight-logo.jpg" alt="Coach" className="ai-avatar" />
          <div className="ai-speech-bubble">{summaryMessage}</div>
        </div>

        <div className="review-eval-graph-wrap">
          <EvaluationGraph moves={reviewData.moves} />
        </div>

        <div className="review-comparison-table">
          <div className="review-comparison-row review-comparison-names">
            <span className="review-row-label" />
            <span className="review-player-name">{whiteName}</span>
            <span />
            <span className="review-player-name">{blackName}</span>
          </div>

          <div className="review-comparison-row review-comparison-players">
            <span className="review-row-label">Players</span>
            <div className={`review-avatar-tile ${whiteWon ? 'review-avatar-winner' : ''}`}>
              {whiteName.slice(0, 1).toUpperCase()}
            </div>
            <span />
            <div className={`review-avatar-tile review-avatar-dark ${blackWon ? 'review-avatar-winner' : ''}`}>
              {blackName.slice(0, 1).toUpperCase()}
            </div>
          </div>

          <div className="review-comparison-row review-comparison-accuracy">
            <span className="review-row-label">Accuracy</span>
            <span className="review-accuracy-pill review-accuracy-white">
              {Number(whiteStats.accuracy ?? 0).toFixed(1)}
            </span>
            <span />
            <span className="review-accuracy-pill review-accuracy-black">
              {Number(blackStats.accuracy ?? 0).toFixed(1)}
            </span>
          </div>

          <div className="review-divider" />

          {REVIEW_ROWS.map((key) => {
            const style = MOVE_MARKER_STYLES[key]
            return (
              <div key={key} className="review-comparison-row">
                <span className="review-row-label">{style.label}</span>
                <strong style={{ color: style.badgeBg, textAlign: 'center' }}>
                  {whiteStats[key] || 0}
                </strong>
                <span className="gameover-mini-badge-wrap" style={{ margin: '0 auto' }}>
                  <MoveMarkerBadge classification={key} />
                </span>
                <strong style={{ color: style.badgeBg, textAlign: 'center' }}>
                  {blackStats[key] || 0}
                </strong>
              </div>
            )
          })}
        </div>

        <button
          type="button"
          className="btn gameover-primary-btn"
          style={{ marginTop: '0.9rem' }}
          onClick={onClose}
        >
          Start Review
        </button>
      </div>
    </div>
  )
}
