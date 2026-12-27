import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import {
  AUTOPLAY_INTERVAL_MS,
  BEST_MOVE_ARROW_COLOR,
  CLIPBOARD_FEEDBACK_MS,
  DEFAULT_EVAL_TEXT,
  GAME_STATUS,
  MOVE_CLASSIFICATION,
  PLAYER_COLOR,
} from '../app/constants'
import { ROUTES } from '../app/routes'
import AIAnalysisPanel from '../components/AIAnalysisPanel'
import BoardThemeSelect from '../components/BoardThemeSelect'
import ChessBoard from '../components/ChessBoard'
import EvalBar from '../components/EvalBar'
import GameReviewSummaryModal from '../components/GameReviewSummaryModal'
import MoveMarkerBadge from '../components/MoveMarkerBadge'
import OpeningBookPanel from '../components/OpeningBookPanel'
import { useAuth } from '../context/AuthContext'
import { DEFAULT_BOARD_THEME } from '../features/chess/boardThemes'
import { STARTING_FEN } from '../features/chess/fenUtils'
import {
  formatOutcomeLabel,
  formatSignedDelta,
  formatTimeControl,
  groupMovesIntoPairs,
} from '../features/chess/gameFormatters'
import {
  buildCoachMoveMarkers,
  buildMoveArrow,
  MOVE_MARKER_STYLES,
} from '../features/chess/moveMarkers'
import { aiApi } from '../services/aiApi'
import { gamesApi } from '../services/gamesApi'
import { puzzlesApi } from '../services/puzzlesApi'

function formatRatingChange(ratingChanges, playerId) {
  const entry = ratingChanges?.[String(playerId)]
  if (!entry) {
    return ''
  }
  return ` (${entry.old_rating} → ${entry.new_rating}, ${formatSignedDelta(entry.rating_delta)})`
}

function formatBubbleHeadline(notation, classification) {
  const label = (MOVE_MARKER_STYLES[classification]?.label || classification).toLowerCase()
  const article = /^[aeiou]/.test(label) ? 'an' : 'a'
  if (classification === MOVE_CLASSIFICATION.BOOK) {
    return `${notation} is a book move`
  }
  return `${notation} is ${article} ${label}`
}

function buildReviewMarkers({
  isShowingBestPosition,
  isFinalCompletedPly,
  currentReview,
  record,
  displayFen,
  lastMoveUci,
}) {
  if (isShowingBestPosition) {
    return []
  }
  if (isFinalCompletedPly) {
    return buildCoachMoveMarkers(
      currentReview
        ? { classification: currentReview.classification, move_uci: currentReview.uci }
        : null,
      {
        status: record.status,
        result: record.result,
        termination: record.termination,
        current_fen: displayFen,
        last_move_uci: lastMoveUci,
      }
    )
  }
  if (currentReview) {
    return [
      {
        fromSquare: currentReview.uci.slice(0, 2),
        toSquare: currentReview.uci.slice(2, 4),
        classification: currentReview.classification,
      },
    ]
  }
  return []
}

function ReviewMoveButton({ move, review, isActive, onSelect }) {
  return (
    <button
      type="button"
      className={`replay-move-btn ${isActive ? 'replay-move-active' : ''}`}
      onClick={onSelect}
    >
      {move.notation}
      {review && (
        <span
          className="review-count-dot"
          title={MOVE_MARKER_STYLES[review.classification]?.label}
          style={{
            marginLeft: '0.35rem',
            backgroundColor: MOVE_MARKER_STYLES[review.classification]?.badgeBg,
          }}
        />
      )}
    </button>
  )
}

function formatReviewComment(comment, isOpponentMove) {
  if (!comment || !isOpponentMove) {
    return comment
  }
  return comment
    .replace(/\bThis leaves your\b/gi, 'They leave their')
    .replace(/\bIt leaves your\b/gi, 'They leave their')
    .replace(/\bIt allows\b/gi, 'They allow')
    .replace(/\bYour\b/g, 'Their')
    .replace(/\byour\b/g, 'their')
    .replace(/\bYou missed\b/g, 'They missed')
    .replace(/\bYou could have\b/g, 'They could have')
    .replace(/\byou\b/g, 'they')
}

export default function GameReplayPage() {
  const { gameId } = useParams()
  const [searchParams] = useSearchParams()
  const { user } = useAuth()
  const autoReviewTriggeredRef = useRef(false)

  const [record, setRecord] = useState(null)
  const [plyIndex, setPlyIndex] = useState(0)
  const [isAutoPlaying, setIsAutoPlaying] = useState(false)
  const [flipped, setFlipped] = useState(false)
  const [boardTheme, setBoardTheme] = useState(DEFAULT_BOARD_THEME)
  const [analysisArrows, setAnalysisArrows] = useState([])
  const [openingInfo, setOpeningInfo] = useState(null)
  const [reviewData, setReviewData] = useState(null)
  const [showReviewModal, setShowReviewModal] = useState(false)
  const [showingBestMove, setShowingBestMove] = useState(false)
  const [isReviewing, setIsReviewing] = useState(false)
  const [copiedShareLink, setCopiedShareLink] = useState(false)
  const [errorMessage, setErrorMessage] = useState('')

  const handleBestMovesChange = useCallback((arrows) => {
    setAnalysisArrows(arrows)
  }, [])

  const runGameReview = useCallback(async () => {
    if (isReviewing) {
      return
    }
    setIsReviewing(true)
    setErrorMessage('')
    try {
      const review = await aiApi.reviewGame(gameId)
      setReviewData(review)
      setShowReviewModal(true)
    } catch (error) {
      setErrorMessage(error.message)
    } finally {
      setIsReviewing(false)
    }
  }, [gameId, isReviewing])

  useEffect(() => {
    let active = true
    gamesApi
      .fetchGameRecord(gameId)
      .then((loadedRecord) => {
        if (active) {
          setRecord(loadedRecord)
          setPlyIndex(loadedRecord.moves.length)
        }
      })
      .catch((error) => {
        if (active) {
          setErrorMessage(error.message)
        }
      })
    return () => {
      active = false
    }
  }, [gameId])

  useEffect(() => {
    if (
      record &&
      searchParams.get('review') === '1' &&
      !reviewData &&
      !autoReviewTriggeredRef.current
    ) {
      autoReviewTriggeredRef.current = true
      runGameReview()
    }
  }, [record, searchParams, reviewData, runGameReview])

  useEffect(() => {
    setShowingBestMove(false)
  }, [plyIndex])

  useEffect(() => {
    if (!record) {
      return undefined
    }
    let cancelled = false
    const uciSlice = record.moves.slice(0, plyIndex).map((move) => move.uci)
    puzzlesApi
      .fetchOpeningForMoves(uciSlice)
      .then((result) => {
        if (!cancelled) {
          setOpeningInfo(result.current || result)
        }
      })
      .catch(() => {})
    return () => {
      cancelled = true
    }
  }, [record, plyIndex])

  useEffect(() => {
    if (!isAutoPlaying || !record) {
      return undefined
    }
    const intervalId = window.setInterval(() => {
      setPlyIndex((previousPly) => {
        if (previousPly >= record.moves.length) {
          setIsAutoPlaying(false)
          return previousPly
        }
        return previousPly + 1
      })
    }, AUTOPLAY_INTERVAL_MS)
    return () => window.clearInterval(intervalId)
  }, [isAutoPlaying, record])

  const reviewedMoveByPly = useMemo(() => {
    const map = {}
    for (const reviewedMove of reviewData?.moves || []) {
      map[reviewedMove.ply] = reviewedMove
    }
    return map
  }, [reviewData])

  if (!record) {
    return (
      <div className="card">
        {errorMessage ? (
          <div className="alert-error">{errorMessage}</div>
        ) : (
          <p className="muted">Loading game replay...</p>
        )}
        <Link to={ROUTES.HOME} className="btn btn-secondary">
          Back to Dashboard
        </Link>
      </div>
    )
  }

  const totalPlies = record.moves.length
  const viewerColor =
    user && Number(user.id) === Number(record.white_player?.id)
      ? PLAYER_COLOR.WHITE
      : user && Number(user.id) === Number(record.black_player?.id)
        ? PLAYER_COLOR.BLACK
        : null
  const currentMove = plyIndex > 0 ? record.moves[plyIndex - 1] : null
  const previousMove = plyIndex > 1 ? record.moves[plyIndex - 2] : null
  const currentReview = plyIndex > 0 ? reviewedMoveByPly[plyIndex] : null
  const isOpponentReviewMove = Boolean(
    currentReview && viewerColor && currentReview.color !== viewerColor
  )
  const hasBetterAlternative = Boolean(
    currentReview &&
      !isOpponentReviewMove &&
      currentReview.best_move_uci &&
      currentReview.best_move_uci !== currentReview.uci &&
      currentReview.classification !== MOVE_CLASSIFICATION.BOOK
  )
  const isShowingBestPosition = Boolean(showingBestMove && hasBetterAlternative)
  const fenBeforeCurrentMove = previousMove ? previousMove.fen_after : STARTING_FEN
  const displayFen = isShowingBestPosition
    ? fenBeforeCurrentMove
    : currentMove
      ? currentMove.fen_after
      : STARTING_FEN
  const displayTurnColor =
    displayFen.split(' ')[1] === 'b' ? PLAYER_COLOR.BLACK : PLAYER_COLOR.WHITE
  const isAnalysisPaused = Boolean(viewerColor && displayTurnColor !== viewerColor)
  const lastMoveUci = isShowingBestPosition
    ? previousMove
      ? previousMove.uci
      : ''
    : currentMove
      ? currentMove.uci
      : ''

  const reviewMarkers = buildReviewMarkers({
    isShowingBestPosition,
    isFinalCompletedPly: plyIndex === totalPlies && record.status === GAME_STATUS.COMPLETED,
    currentReview,
    record,
    displayFen,
    lastMoveUci,
  })

  const bestMoveArrow = isShowingBestPosition
    ? buildMoveArrow(currentReview.best_move_uci, BEST_MOVE_ARROW_COLOR)
    : null
  const reviewArrows =
    analysisArrows.length > 0 ? analysisArrows : bestMoveArrow ? [bestMoveArrow] : []

  const handleCopyShareLink = async () => {
    try {
      await navigator.clipboard.writeText(window.location.href)
      setCopiedShareLink(true)
      window.setTimeout(() => setCopiedShareLink(false), CLIPBOARD_FEEDBACK_MS)
    } catch {
      setErrorMessage('Could not copy link. Copy it from your browser address bar.')
    }
  }

  const handleDownloadPgn = async () => {
    try {
      await gamesApi.downloadGamePgn(gameId)
    } catch (error) {
      setErrorMessage(error.message)
    }
  }

  const handleToggleFavorite = async () => {
    if (!user || !record) {
      return
    }
    setErrorMessage('')
    try {
      const response = record.is_favorite
        ? await gamesApi.removeFavoriteGame(gameId)
        : await gamesApi.saveFavoriteGame(gameId)
      setRecord((previous) => (previous ? { ...previous, is_favorite: response.is_favorite } : previous))
    } catch (error) {
      setErrorMessage(error.message)
    }
  }

  const movePairs = groupMovesIntoPairs(record.moves)

  return (
    <div className="game-layout">
      <div className="board-column">
        <div className="player-bar">
          <strong>
            {record.black_player?.username || 'Black'}
            {formatRatingChange(record.rating_changes, record.black_player?.id)}
          </strong>
          <span className="badge">Black</span>
        </div>

        <div className="board-with-eval">
          <EvalBar
            evaluation={currentReview?.evaluation || DEFAULT_EVAL_TEXT}
            centipawns={currentReview?.centipawns || 0}
            flipped={flipped}
          />
          <div style={{ flex: 1 }}>
            <ChessBoard
              fen={displayFen}
              legalMoves={[]}
              lastMoveUci={lastMoveUci}
              flipped={flipped}
              interactive={false}
              boardTheme={boardTheme}
              arrows={reviewArrows}
              moveMarkers={reviewMarkers}
              onMoveAttempt={() => {}}
            />
          </div>
        </div>

        <div className="player-bar">
          <strong>
            {record.white_player?.username || 'White'}
            {formatRatingChange(record.rating_changes, record.white_player?.id)}
          </strong>
          <span className="badge">White</span>
        </div>
      </div>

      <div className="side-column">
        <div className="card">
          <div className="section-header" style={{ marginBottom: '0.5rem' }}>
            <h3 style={{ margin: 0 }}>Game Review</h3>
            <span className={`badge ${record.is_rated ? 'badge-active' : ''}`}>
              {record.is_rated ? 'RATED' : 'CASUAL'}
            </span>
          </div>

          <p className="muted" style={{ marginTop: 0 }}>
            {formatTimeControl(
              record.time_control_category,
              record.initial_seconds,
              record.increment_seconds
            )}{' '}
            · {formatOutcomeLabel(record.result, record.termination)}
          </p>

          {errorMessage && <div className="alert-error">{errorMessage}</div>}

          <div className="row-actions" style={{ marginBottom: '0.75rem' }}>
            <button
              type="button"
              className="btn"
              style={{ flex: 1 }}
              disabled={isReviewing}
              onClick={runGameReview}
            >
              {isReviewing
                ? 'Analyzing Game with Stockfish...'
                : reviewData
                  ? '★ Re-run Game Review'
                  : '★ Run Game Review'}
            </button>
            {reviewData && (
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => setShowReviewModal(true)}
              >
                Summary
              </button>
            )}
          </div>

          {currentReview && (
            <div className="ai-speech-row" style={{ marginBottom: '0.75rem' }}>
              <img src="/knight-logo.jpg" alt="AI Review" className="ai-avatar" />
              <div className="coach-bubbles">
                <div className="ai-speech-bubble">
                  <div className="review-bubble-header">
                    <span style={{ display: 'inline-flex', alignItems: 'center', gap: '0.4rem' }}>
                      <span className="gameover-mini-badge-wrap">
                        <MoveMarkerBadge classification={currentReview.classification} />
                      </span>
                      <strong>
                        {formatBubbleHeadline(
                          currentReview.notation,
                          currentReview.classification
                        )}
                      </strong>
                    </span>
                    <span className="review-eval-pill">{currentReview.evaluation}</span>
                  </div>
                  <div style={{ marginTop: '0.3rem' }}>
                    {formatReviewComment(currentReview.move_comment, isOpponentReviewMove)}
                  </div>
                </div>
                {hasBetterAlternative && (
                  <div className="ai-speech-bubble coach-tip-bubble">
                    <div
                      style={{
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'space-between',
                        gap: '0.5rem',
                        flexWrap: 'wrap',
                      }}
                    >
                      <span>
                        {isShowingBestPosition ? (
                          <>
                            Best move: <strong>{currentReview.best_move_san}</strong> (
                            {currentReview.best_move_uci}) · Eval{' '}
                            {currentReview.best_move_evaluation}
                          </>
                        ) : (
                          <span>
                            A stronger move was available for this position.
                          </span>
                        )}
                      </span>
                      <button
                        type="button"
                        className={`btn notification-small-btn ${
                          isShowingBestPosition ? 'btn-secondary' : ''
                        }`}
                        onClick={() => setShowingBestMove((visible) => !visible)}
                      >
                        {isShowingBestPosition ? 'Show Played Move' : 'Best Move'}
                      </button>
                    </div>
                  </div>
                )}
              </div>
            </div>
          )}

          <div className="row-actions" style={{ marginBottom: '0.75rem' }}>
            <button
              type="button"
              className="btn btn-secondary"
              disabled={plyIndex === 0}
              onClick={() => {
                setIsAutoPlaying(false)
                setPlyIndex(0)
              }}
            >
              |&lt;
            </button>
            <button
              type="button"
              className="btn btn-secondary"
              disabled={plyIndex === 0}
              onClick={() => {
                setIsAutoPlaying(false)
                setPlyIndex((value) => Math.max(0, value - 1))
              }}
            >
              &lt;
            </button>
            <button
              type="button"
              className="btn"
              onClick={() => {
                if (plyIndex >= totalPlies) {
                  setPlyIndex(0)
                }
                setIsAutoPlaying((playing) => !playing)
              }}
            >
              {isAutoPlaying ? 'Pause' : 'Play'}
            </button>
            <button
              type="button"
              className="btn btn-secondary"
              disabled={plyIndex >= totalPlies}
              onClick={() => {
                setIsAutoPlaying(false)
                setPlyIndex((value) => Math.min(totalPlies, value + 1))
              }}
            >
              &gt;
            </button>
            <button
              type="button"
              className="btn btn-secondary"
              disabled={plyIndex >= totalPlies}
              onClick={() => {
                setIsAutoPlaying(false)
                setPlyIndex(totalPlies)
              }}
            >
              &gt;|
            </button>
          </div>

          <div className="row-actions" style={{ marginBottom: '0.75rem' }}>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => setFlipped((previousFlipped) => !previousFlipped)}
            >
              Flip
            </button>
            {user && record.status === GAME_STATUS.COMPLETED && (
              <button
                type="button"
                className={`btn ${record.is_favorite ? '' : 'btn-secondary'}`}
                onClick={handleToggleFavorite}
              >
                {record.is_favorite ? '★ Saved' : '☆ Save'}
              </button>
            )}
            <button type="button" className="btn btn-secondary" onClick={handleDownloadPgn}>
              Download PGN
            </button>
            <button type="button" className="btn btn-secondary" onClick={handleCopyShareLink}>
              {copiedShareLink ? 'Link Copied!' : 'Copy Share Link'}
            </button>
          </div>

          <BoardThemeSelect
            id="replay-board-theme"
            value={boardTheme}
            onChange={setBoardTheme}
          />

          <AIAnalysisPanel
            fen={displayFen}
            paused={isAnalysisPaused}
            onBestMovesChange={handleBestMovesChange}
          />

          <OpeningBookPanel opening={openingInfo || record.opening} />

          <div className="move-list-scroll">
            <table className="table move-table">
              <thead>
                <tr>
                  <th>#</th>
                  <th>White</th>
                  <th>Black</th>
                </tr>
              </thead>
              <tbody>
                {movePairs.map((pair) => {
                  const whiteReview = reviewedMoveByPly[pair.whitePly]
                  const blackReview = pair.blackPly ? reviewedMoveByPly[pair.blackPly] : null
                  return (
                    <tr key={pair.moveNumber}>
                      <td className="muted">{pair.moveNumber}.</td>
                      <td>
                        <ReviewMoveButton
                          move={pair.whiteMove}
                          review={whiteReview}
                          isActive={plyIndex === pair.whitePly}
                          onSelect={() => {
                            setIsAutoPlaying(false)
                            setPlyIndex(pair.whitePly)
                          }}
                        />
                      </td>
                      <td>
                        {pair.blackMove && (
                          <ReviewMoveButton
                            move={pair.blackMove}
                            review={blackReview}
                            isActive={plyIndex === pair.blackPly}
                            onSelect={() => {
                              setIsAutoPlaying(false)
                              setPlyIndex(pair.blackPly)
                            }}
                          />
                        )}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <GameReviewSummaryModal
        open={Boolean(reviewData && showReviewModal)}
        record={record}
        reviewData={reviewData}
        onClose={() => setShowReviewModal(false)}
      />
    </div>
  )
}
