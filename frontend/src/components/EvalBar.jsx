import {
  DEFAULT_EVAL_TEXT,
  EVAL_BAR_MAX_OFFSET_PERCENT,
  EVAL_BAR_MIDPOINT_PERCENT,
  MATE_CP_THRESHOLD,
  MAX_DISPLAY_CP,
} from '../app/constants'

function computeWhiteFillPercent(centipawns) {
  if (centipawns >= MATE_CP_THRESHOLD) {
    return 100
  }
  if (centipawns <= -MATE_CP_THRESHOLD) {
    return 0
  }
  const clamped = Math.max(-MAX_DISPLAY_CP, Math.min(MAX_DISPLAY_CP, centipawns || 0))
  return EVAL_BAR_MIDPOINT_PERCENT + (clamped / MAX_DISPLAY_CP) * EVAL_BAR_MAX_OFFSET_PERCENT
}

export default function EvalBar({
  evaluation = DEFAULT_EVAL_TEXT,
  centipawns = 0,
  flipped = false,
}) {
  const whitePercent = computeWhiteFillPercent(centipawns)
  const whiteHeight = `${whitePercent.toFixed(1)}%`
  const blackHeight = `${(100 - whitePercent).toFixed(1)}%`

  return (
    <div className="eval-bar" aria-label={`Position evaluation ${evaluation}`}>
      <div
        className={`eval-bar-segment ${flipped ? 'eval-bar-white' : 'eval-bar-black'}`}
        style={{ height: flipped ? whiteHeight : blackHeight }}
      />
      <div
        className={`eval-bar-segment ${flipped ? 'eval-bar-black' : 'eval-bar-white'}`}
        style={{ height: flipped ? blackHeight : whiteHeight }}
      />
      <span className="eval-bar-label">{evaluation}</span>
    </div>
  )
}
