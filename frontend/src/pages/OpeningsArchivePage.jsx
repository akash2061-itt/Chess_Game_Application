import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { BEST_MOVE_ARROW_COLOR, CLIPBOARD_FEEDBACK_MS, MOVE_CLASSIFICATION } from '../app/constants'
import { ROUTES } from '../app/routes'
import ChessBoard from '../components/ChessBoard'
import MoveMarkerBadge from '../components/MoveMarkerBadge'
import { useTheme } from '../context/ThemeContext'
import { STARTING_FEN } from '../features/chess/fenUtils'
import { buildMoveArrow } from '../features/chess/moveMarkers'
import { puzzlesApi } from '../services/puzzlesApi'

const BOOKMARKS_STORAGE_KEY = 'chess_bookmarked_openings'
const SIDE_FILTER_ALL = 'ALL'
const SIDE_FILTER_WHITE = 'WHITE'
const SIDE_FILTER_BLACK = 'BLACK'
const SIDE_FILTER_BOOKMARKED = 'BOOKMARKED'
const AUTOPLAY_STEP_MS = 1350
const PAGE_SIZE = 24

function readBookmarks() {
  try {
    const raw = window.localStorage.getItem(BOOKMARKS_STORAGE_KEY)
    const parsed = raw ? JSON.parse(raw) : []
    return Array.isArray(parsed) ? parsed : []
  } catch {
    return []
  }
}

function formatMoveSequence(movesSan = []) {
  const parts = []
  for (let i = 0; i < movesSan.length; i += 2) {
    const num = Math.floor(i / 2) + 1
    const white = movesSan[i]
    const black = movesSan[i + 1]
    parts.push(black ? `${num}. ${white} ${black}` : `${num}. ${white}`)
  }
  return parts.join(' ')
}

export default function OpeningsArchivePage() {
  const { boardTheme } = useTheme()
  const [searchParams, setSearchParams] = useSearchParams()
  const initialOpeningId = searchParams.get('id')
  const [openings, setOpenings] = useState([])
  const [totalCount, setTotalCount] = useState(0)
  const [archiveCount, setArchiveCount] = useState(0)
  const [totalBookPlies, setTotalBookPlies] = useState(0)
  const [hasMore, setHasMore] = useState(false)
  const [selectedOpening, setSelectedOpening] = useState(null)
  const [lessonMode, setLessonMode] = useState(Boolean(initialOpeningId))
  const [plyIndex, setPlyIndex] = useState(0)
  const [isAutoPlaying, setIsAutoPlaying] = useState(false)
  const [flipped, setFlipped] = useState(false)
  const [searchQuery, setSearchQuery] = useState('')
  const [sideFilter, setSideFilter] = useState(SIDE_FILTER_ALL)
  const [levelFilter, setLevelFilter] = useState('ALL')
  const [familyFilter, setFamilyFilter] = useState('ALL')
  const [bookmarks, setBookmarks] = useState(readBookmarks)
  const [copiedLink, setCopiedLink] = useState(false)
  const [errorMessage, setErrorMessage] = useState('')
  const [statusMessage, setStatusMessage] = useState('')
  const [isLoading, setIsLoading] = useState(true)
  const [isSyncing, setIsSyncing] = useState(false)
  const [isLoadingLesson, setIsLoadingLesson] = useState(false)

  const loadArchive = useCallback(
    async ({ offset = 0, append = false } = {}) => {
      if (!append) {
        setIsLoading(true)
      }
      setErrorMessage('')
      try {
        const response = await puzzlesApi.fetchOpeningsArchive({
          query: searchQuery,
          side: sideFilter,
          level: levelFilter,
          family: familyFilter,
          limit: PAGE_SIZE,
          offset,
        })
        setOpenings((prev) =>
          append ? [...prev, ...(response.openings || [])] : response.openings || []
        )
        setTotalCount(response.total_count || 0)
        setArchiveCount(response.archive_count || 0)
        setTotalBookPlies(response.total_book_plies || 0)
        setHasMore(Boolean(response.has_more))
      } catch (error) {
        setErrorMessage(error.message)
      } finally {
        setIsLoading(false)
      }
    },
    [searchQuery, sideFilter, levelFilter, familyFilter]
  )

  useEffect(() => {
    const timer = window.setTimeout(() => {
      loadArchive({ offset: 0, append: false })
    }, 180)
    return () => window.clearTimeout(timer)
  }, [loadArchive])

  useEffect(() => {
    try {
      window.localStorage.setItem(BOOKMARKS_STORAGE_KEY, JSON.stringify(bookmarks))
    } catch {
      return
    }
  }, [bookmarks])

  const openLessonById = useCallback(
    async (openingId, startPly = 1) => {
      setIsLoadingLesson(true)
      setErrorMessage('')
      setIsAutoPlaying(false)
      try {
        const detail = await puzzlesApi.fetchOpeningDetail(openingId)
        setSelectedOpening(detail)
        setLessonMode(true)
        const maxSteps = detail.move_steps?.length || 0
        setPlyIndex(Math.min(startPly, maxSteps))
        setFlipped(detail.side === 'BLACK')
        setSearchParams({ id: String(detail.id) }, { replace: true })
      } catch (error) {
        setErrorMessage(error.message)
      } finally {
        setIsLoadingLesson(false)
      }
    },
    [setSearchParams]
  )

  useEffect(() => {
    if (initialOpeningId && !selectedOpening) {
      openLessonById(Number(initialOpeningId), 0)
    }
  }, [initialOpeningId, selectedOpening, openLessonById])

  const displayedOpenings = useMemo(() => {
    if (sideFilter !== SIDE_FILTER_BOOKMARKED) {
      return openings
    }
    return openings.filter((item) => bookmarks.includes(item.id))
  }, [openings, sideFilter, bookmarks])

  const steps = selectedOpening?.move_steps || []
  const maxPly = steps.length
  const activeStep = plyIndex > 0 ? steps[plyIndex - 1] : null
  const displayFen = activeStep ? activeStep.fen_after : STARTING_FEN
  const lastMoveUci = activeStep ? activeStep.uci : ''
  const nextBookStep = plyIndex < maxPly ? steps[plyIndex] : null

  useEffect(() => {
    if (!isAutoPlaying || !lessonMode || !selectedOpening) {
      return undefined
    }
    if (plyIndex >= maxPly) {
      setIsAutoPlaying(false)
      return undefined
    }
    const timer = window.setTimeout(() => {
      setPlyIndex((prev) => Math.min(maxPly, prev + 1))
    }, AUTOPLAY_STEP_MS)
    return () => window.clearTimeout(timer)
  }, [isAutoPlaying, lessonMode, selectedOpening, plyIndex, maxPly])

  const toggleBookmark = (openingId) => {
    setBookmarks((prev) =>
      prev.includes(openingId) ? prev.filter((item) => item !== openingId) : [...prev, openingId]
    )
  }

  const handleCopyShareLink = async () => {
    try {
      await navigator.clipboard.writeText(window.location.href)
      setCopiedLink(true)
      window.setTimeout(() => setCopiedLink(false), CLIPBOARD_FEEDBACK_MS)
    } catch {
      setErrorMessage('Could not copy link. Copy it from your browser address bar.')
    }
  }

  const handleClearFilters = () => {
    setSearchQuery('')
    setSideFilter(SIDE_FILTER_ALL)
    setLevelFilter('ALL')
    setFamilyFilter('ALL')
  }

  const handleSyncExternal = async () => {
    setIsSyncing(true)
    setErrorMessage('')
    setStatusMessage('')
    try {
      const result = await puzzlesApi.syncOpenings()
      setStatusMessage(
        `Openings archive updated (${result.imported} new, ${result.total} total openings).`
      )
      await loadArchive({ offset: 0, append: false })
    } catch (error) {
      setErrorMessage(error.message)
    } finally {
      setIsSyncing(false)
    }
  }

  const handleStartFeatured = () => {
    const featured = openings.find((item) => item.eco === 'C50') || openings[0]
    if (featured) {
      openLessonById(featured.id, 0)
    }
  }

  const activeBookMarker = activeStep
    ? [
        {
          fromSquare: activeStep.uci.slice(0, 2),
          toSquare: activeStep.uci.slice(2, 4),
          classification: MOVE_CLASSIFICATION.BOOK,
        },
      ]
    : []

  const lessonArrows = useMemo(() => {
    if (!nextBookStep) {
      return []
    }
    const arrow = buildMoveArrow(nextBookStep.uci, BEST_MOVE_ARROW_COLOR)
    return arrow ? [arrow] : []
  }, [nextBookStep])

  const isSelectedBookmarked = selectedOpening ? bookmarks.includes(selectedOpening.id) : false

  return (
    <div>
      <div className="page-banner">
        <div className="page-banner-title">
          <span className="page-banner-icon" aria-hidden="true">🎓</span>
          <div>
            <h2>Book Moves Archive &amp; Opening Coach</h2>
            <p className="muted">
              {archiveCount.toLocaleString()} ECO openings with step-by-step Coach explanations.
            </p>
          </div>
        </div>
        {lessonMode && (
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => {
              setLessonMode(false)
              setIsAutoPlaying(false)
              setSearchParams({}, { replace: true })
            }}
          >
            ← All Lessons
          </button>
        )}
      </div>

      {errorMessage && <div className="alert-error">{errorMessage}</div>}
      {statusMessage && <div className="alert-success">{statusMessage}</div>}

      <div className="openings-layout">
        <div className="openings-main-col">
          {!lessonMode ? (
            <div className="card openings-hero-card">
              <div className="openings-hero-graphic">
                <div className="openings-hero-count">
                  <span className="openings-big-num">
                    {archiveCount > 0 ? archiveCount.toLocaleString() : 'ECO'}
                  </span>
                  <div className="openings-hero-badge-card">
                    <span>📖</span>
                    <div>
                      <strong>chess opening</strong>
                      <div>lessons</div>
                    </div>
                  </div>
                </div>
              </div>

              <div className="openings-hero-body">
                <div className="section-header" style={{ marginBottom: '0.5rem', flexWrap: 'wrap' }}>
                  <div>
                    <h1 style={{ margin: 0, fontSize: '1.85rem' }}>Learn Every Chess Opening</h1>
                    <div className="openings-coach-tag">
                      <img src="/knight-logo.jpg" alt="AI Coach" className="openings-coach-avatar" />
                      <span className="badge badge-active">COACH</span>
                      <strong>Chess Arena Coach</strong>
                    </div>
                  </div>
                  <button
                    type="button"
                    className="btn openings-start-btn"
                    disabled={openings.length === 0 || isLoadingLesson}
                    onClick={handleStartFeatured}
                  >
                    {isLoadingLesson ? 'Loading...' : 'Start'}
                  </button>
                </div>

                <p style={{ margin: '0.45rem 0 0.7rem', fontWeight: 700 }}>
                  Master the main lines, pawn structures, and key ideas behind every classic opening.
                </p>
                <ul className="openings-hero-list muted">
                  <li>Step through every book move interactively while Coach explains the purpose of each ply.</li>
                  <li>Search by opening name, ECO code (e.g. C50, B90), or SAN move sequence.</li>
                  <li>Explore branching continuations and practice lines live against the AI Coach.</li>
                </ul>
              </div>
            </div>
          ) : (
            selectedOpening && (
              <div className="card openings-lesson-card">
                <div className="openings-lesson-grid">
                  <div>
                    <div className="section-header" style={{ marginBottom: '0.6rem', flexWrap: 'wrap' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
                        <span className="badge badge-book">{selectedOpening.eco}</span>
                        <h3 style={{ margin: 0 }}>{selectedOpening.name}</h3>
                      </div>
                      <span className="badge">{selectedOpening.level}</span>
                    </div>
                    <div className="dash-board-frame">
                      <ChessBoard
                        fen={displayFen}
                        legalMoves={[]}
                        lastMoveUci={lastMoveUci}
                        flipped={flipped}
                        interactive={false}
                        boardTheme={boardTheme}
                        arrows={lessonArrows}
                        moveMarkers={activeBookMarker}
                        onMoveAttempt={() => {}}
                      />
                    </div>
                    <div className="row-actions" style={{ marginTop: '0.75rem', flexWrap: 'wrap' }}>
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
                          setPlyIndex((v) => Math.max(0, v - 1))
                        }}
                      >
                        &lt;
                      </button>
                      <button
                        type="button"
                        className="btn"
                        onClick={() => {
                          if (plyIndex >= maxPly) {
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
                        disabled={plyIndex >= maxPly}
                        onClick={() => {
                          setIsAutoPlaying(false)
                          setPlyIndex((v) => Math.min(maxPly, v + 1))
                        }}
                      >
                        &gt;
                      </button>
                      <button
                        type="button"
                        className="btn btn-secondary"
                        disabled={plyIndex >= maxPly}
                        onClick={() => {
                          setIsAutoPlaying(false)
                          setPlyIndex(maxPly)
                        }}
                      >
                        &gt;|
                      </button>
                      <button
                        type="button"
                        className="btn btn-secondary"
                        onClick={() => setFlipped((prev) => !prev)}
                      >
                        Flip
                      </button>
                    </div>
                  </div>

                  <div className="openings-lesson-side">
                    <div className="ai-speech-row">
                      <img src="/knight-logo.jpg" alt="AI Coach" className="ai-avatar" />
                      <div className="ai-speech-bubble" style={{ flex: 1 }}>
                        <div className="review-bubble-header">
                          <span style={{ display: 'inline-flex', alignItems: 'center', gap: '0.4rem' }}>
                            {activeStep && (
                              <span className="gameover-mini-badge-wrap">
                                <MoveMarkerBadge classification={MOVE_CLASSIFICATION.BOOK} />
                              </span>
                            )}
                            <strong>
                              {activeStep
                                ? `${activeStep.move_number}${activeStep.color === 'WHITE' ? '.' : '...'} ${activeStep.san} — Book Move`
                                : `${selectedOpening.name} (${selectedOpening.eco})`}
                            </strong>
                          </span>
                          <span className="badge">{plyIndex}/{maxPly}</span>
                        </div>
                        <p style={{ margin: '0.4rem 0 0', fontSize: '0.92rem' }}>
                          {activeStep ? activeStep.coach_note : selectedOpening.coach_intro}
                        </p>
                      </div>
                    </div>

                    <div className="openings-move-strip">
                      <button
                        type="button"
                        className={`openings-ply-pill ${plyIndex === 0 ? 'openings-ply-active' : ''}`}
                        onClick={() => {
                          setIsAutoPlaying(false)
                          setPlyIndex(0)
                        }}
                      >
                        Start
                      </button>
                      {steps.map((step) => (
                        <button
                          key={step.ply}
                          type="button"
                          className={`openings-ply-pill ${plyIndex === step.ply ? 'openings-ply-active' : ''}`}
                          onClick={() => {
                            setIsAutoPlaying(false)
                            setPlyIndex(step.ply)
                          }}
                        >
                          {step.move_number}
                          {step.color === 'WHITE' ? '.' : '...'} {step.san}
                        </button>
                      ))}
                    </div>

                    {selectedOpening.child_moves?.length > 0 && (
                      <div className="openings-branches-box">
                        <strong style={{ fontSize: '0.86rem' }}>
                          Branching Book Continuations
                        </strong>
                        <div className="dash-list" style={{ marginTop: '0.45rem' }}>
                          {selectedOpening.child_moves.slice(0, 8).map((branch) => (
                            <button
                              key={`${branch.eco}-${branch.uci}`}
                              type="button"
                              className="openings-branch-btn"
                              onClick={() => openLessonById(branch.id, plyIndex + 1)}
                            >
                              <span>
                                <span className="badge badge-book" style={{ marginRight: '0.45rem' }}>
                                  {branch.eco}
                                </span>
                                <strong>{branch.san}</strong> · {branch.opening_name}
                              </span>
                              <span>›</span>
                            </button>
                          ))}
                        </div>
                      </div>
                    )}

                    <div className="row-actions" style={{ marginTop: 'auto', flexWrap: 'wrap' }}>
                      <button
                        type="button"
                        className={`btn ${isSelectedBookmarked ? '' : 'btn-secondary'}`}
                        onClick={() => toggleBookmark(selectedOpening.id)}
                      >
                        {isSelectedBookmarked ? '★ Bookmarked' : '☆ Bookmark'}
                      </button>
                      <button
                        type="button"
                        className="btn btn-secondary"
                        onClick={handleCopyShareLink}
                      >
                        {copiedLink ? 'Link Copied!' : 'Share'}
                      </button>
                      <Link to={ROUTES.AI} className="btn">
                        Practice vs AI Coach
                      </Link>
                    </div>
                  </div>
                </div>
              </div>
            )
          )}

          {isLoading ? (
            <div className="card">
              <p className="muted" style={{ margin: 0 }}>Loading book moves archive...</p>
            </div>
          ) : displayedOpenings.length === 0 ? (
            <div className="card">
              <p className="muted" style={{ margin: '0 0 0.75rem' }}>
                No openings match your current filters.
              </p>
              <button type="button" className="btn btn-secondary" onClick={handleClearFilters}>
                Clear Filters
              </button>
            </div>
          ) : (
            <>
              <div className="openings-cards-grid">
                {displayedOpenings.map((opening) => {
                  const isSaved = bookmarks.includes(opening.id)
                  const isCurrent = lessonMode && selectedOpening?.id === opening.id
                  return (
                    <div
                      key={opening.id}
                      className={`card openings-archive-card ${isCurrent ? 'openings-card-active' : ''}`}
                    >
                      <div className="section-header" style={{ marginBottom: '0.5rem' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', flexWrap: 'wrap' }}>
                          <span className="badge badge-book">{opening.eco}</span>
                          <span className="badge">{opening.level}</span>
                          <span className="badge">{opening.side}</span>
                        </div>
                        <button
                          type="button"
                          className="openings-star-btn"
                          aria-label={`Bookmark ${opening.name}`}
                          onClick={() => toggleBookmark(opening.id)}
                        >
                          {isSaved ? '★' : '☆'}
                        </button>
                      </div>

                      <div className="openings-card-preview">
                        <ChessBoard
                          fen={opening.fen}
                          legalMoves={[]}
                          flipped={opening.side === 'BLACK'}
                          interactive={false}
                          boardTheme={boardTheme}
                          onMoveAttempt={() => {}}
                        />
                      </div>

                      <h4 style={{ margin: '0.65rem 0 0.2rem' }}>{opening.name}</h4>
                      <div className="openings-san-line muted">
                        {formatMoveSequence(opening.moves_san)}
                      </div>
                      <p className="muted" style={{ fontSize: '0.84rem', margin: '0.4rem 0 0.75rem', flex: 1 }}>
                        {opening.ply_count} book plies · {opening.family}
                      </p>
                      <button
                        type="button"
                        className="btn"
                        style={{ width: '100%' }}
                        disabled={isLoadingLesson}
                        onClick={() => openLessonById(opening.id, 1)}
                      >
                        Learn with Coach
                      </button>
                    </div>
                  )
                })}
              </div>

              {hasMore && sideFilter !== SIDE_FILTER_BOOKMARKED && (
                <div style={{ textAlign: 'center', marginTop: '0.25rem' }}>
                  <button
                    type="button"
                    className="btn btn-secondary"
                    onClick={() => loadArchive({ offset: openings.length, append: true })}
                  >
                    Load More Openings ({openings.length} / {totalCount})
                  </button>
                </div>
              )}
            </>
          )}
        </div>

        <aside className="openings-side-col">
          <div className="card">
            <h3 style={{ marginTop: 0 }}>Learn Every Chess Opening</h3>
            <div className="openings-side-links">
              {[
                { key: SIDE_FILTER_ALL, icon: '🎓', label: `All Openings (${archiveCount.toLocaleString()})` },
                { key: SIDE_FILTER_WHITE, icon: '♔', label: 'Openings for White' },
                { key: SIDE_FILTER_BLACK, icon: '♚', label: 'Openings for Black' },
                { key: SIDE_FILTER_BOOKMARKED, icon: '★', label: `Bookmarks (${bookmarks.length})` },
              ].map((item) => (
                <button
                  key={item.key}
                  type="button"
                  className={`openings-side-link ${sideFilter === item.key ? 'openings-side-link-active' : ''}`}
                  onClick={() => setSideFilter(item.key)}
                >
                  <span>{item.icon}</span>
                  <span>{item.label}</span>
                </button>
              ))}
            </div>

            <div className="openings-meta-list">
              <div className="tourn-standing-row">
                <span className="muted">Lessons</span>
                <strong>{archiveCount.toLocaleString()}</strong>
              </div>
              <div className="tourn-standing-row">
                <span className="muted">Total Book Moves</span>
                <strong>{totalBookPlies.toLocaleString()}</strong>
              </div>
              <div className="tourn-standing-row">
                <span className="muted">Matching</span>
                <strong>{totalCount.toLocaleString()}</strong>
              </div>
            </div>

            <button
              type="button"
              className="btn"
              style={{ width: '100%', marginTop: '0.85rem' }}
              disabled={isSyncing}
              onClick={handleSyncExternal}
            >
              {isSyncing ? 'Updating Archive...' : 'Refresh Openings Archive'}
            </button>
          </div>

          <div className="card">
            <div className="form-group">
              <label htmlFor="openings-search">Search Archive</label>
              <input
                id="openings-search"
                type="text"
                placeholder="Name, ECO (e.g. C50), or move..."
                value={searchQuery}
                onChange={(event) => setSearchQuery(event.target.value)}
              />
            </div>

            <div className="form-group">
              <label htmlFor="openings-level">Level</label>
              <select
                id="openings-level"
                value={levelFilter}
                onChange={(event) => setLevelFilter(event.target.value)}
              >
                <option value="ALL">All Levels</option>
                <option value="Beginner">Beginner</option>
                <option value="Intermediate">Intermediate</option>
                <option value="Advanced">Advanced</option>
              </select>
            </div>

            <div className="form-group">
              <label htmlFor="openings-family">Opening Family</label>
              <select
                id="openings-family"
                value={familyFilter}
                onChange={(event) => setFamilyFilter(event.target.value)}
              >
                <option value="ALL">All Families</option>
                <option value="1. e4">1. e4 (King&apos;s Pawn)</option>
                <option value="1. d4">1. d4 (Queen&apos;s Pawn)</option>
                <option value="Flank">Flank Openings</option>
              </select>
            </div>

            <button
              type="button"
              className="btn btn-secondary"
              style={{ width: '100%' }}
              onClick={handleClearFilters}
            >
              Clear Filters
            </button>
          </div>
        </aside>
      </div>
    </div>
  )
}
