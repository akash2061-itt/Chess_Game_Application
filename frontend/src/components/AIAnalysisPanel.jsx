import { useEffect, useState } from 'react'
import { BEST_MOVE_ARROW_COLOR } from '../app/constants'
import { buildMoveArrow } from '../features/chess/moveMarkers'
import { aiApi } from '../services/aiApi'

export default function AIAnalysisPanel({ fen, paused = false, onBestMovesChange }) {
  const [isEnabled, setIsEnabled] = useState(false)
  const [analysis, setAnalysis] = useState(null)
  const [isAnalyzing, setIsAnalyzing] = useState(false)
  const [errorMessage, setErrorMessage] = useState('')

  useEffect(() => {
    if (!isEnabled || !fen || paused) {
      if (!isEnabled || !fen) {
        setAnalysis(null)
        setErrorMessage('')
      }
      onBestMovesChange?.([])
      return undefined
    }

    let cancelled = false
    setIsAnalyzing(true)
    setErrorMessage('')

    aiApi
      .analyzePosition(fen)
      .then((result) => {
        if (cancelled) {
          return
        }
        setAnalysis(result)
        const arrow = buildMoveArrow(result.best_moves?.[0]?.uci, BEST_MOVE_ARROW_COLOR)
        onBestMovesChange?.(arrow ? [arrow] : [])
      })
      .catch((error) => {
        if (!cancelled) {
          setErrorMessage(error.message)
          onBestMovesChange?.([])
        }
      })
      .finally(() => {
        if (!cancelled) {
          setIsAnalyzing(false)
        }
      })

    return () => {
      cancelled = true
    }
  }, [isEnabled, fen, paused, onBestMovesChange])

  return (
    <div className="analysis-box">
      <div className="row-actions" style={{ alignItems: 'center', justifyContent: 'space-between' }}>
        <button
          type="button"
          className={`btn ${isEnabled ? '' : 'btn-secondary'}`}
          onClick={() => setIsEnabled((enabled) => !enabled)}
        >
          {isEnabled ? 'Hide AI Analysis' : 'Show AI Analysis & Best Moves'}
        </button>
        {isEnabled && (
          <span className="badge badge-active">
            {isAnalyzing
              ? 'Analyzing...'
              : analysis
                ? `Eval: ${analysis.evaluation} · ${analysis.engine_name}`
                : 'Ready'}
          </span>
        )}
      </div>

      {errorMessage && (
        <div className="alert-error" style={{ marginTop: '0.6rem', marginBottom: 0 }}>
          {errorMessage}
        </div>
      )}

      {isEnabled && analysis && (
        <div style={{ marginTop: '0.65rem' }}>
          {analysis.best_moves.length === 0 ? (
            <p className="muted" style={{ margin: 0, fontSize: '0.88rem' }}>
              No legal moves in this position.
            </p>
          ) : (
            <ol className="analysis-move-list">
              {analysis.best_moves.map((move, index) => (
                <li key={move.uci}>
                  <strong>
                    {index === 0 ? 'Best: ' : `#${index + 1}: `}
                    {move.san}
                  </strong>{' '}
                  <span className="muted">
                    ({move.uci}) · Eval {move.evaluation}
                  </span>
                </li>
              ))}
            </ol>
          )}
        </div>
      )}
    </div>
  )
}
