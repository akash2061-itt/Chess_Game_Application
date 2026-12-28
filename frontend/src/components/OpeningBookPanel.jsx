import { useState } from 'react'

export default function OpeningBookPanel({
  opening,
  canPlayBookMoves = false,
  onPlayBookMove,
}) {
  const [showBookMoves, setShowBookMoves] = useState(false)

  if (!opening) {
    return null
  }

  const bookMoves = opening.book_moves || []
  if (bookMoves.length === 0) {
    return null
  }

  return (
    <div className="opening-book-box">
      <div className="opening-header-row">
        <div className="opening-title-group">
          <span className="badge">{opening.eco}</span>
          <strong>{opening.name}</strong>
        </div>
        <button
          type="button"
          className="btn btn-secondary opening-book-btn"
          onClick={() => setShowBookMoves((visible) => !visible)}
        >
          {showBookMoves ? 'Hide Book' : `Book Moves (${bookMoves.length})`}
        </button>
      </div>

      {opening.summary && (
        <p className="muted" style={{ margin: '0.35rem 0 0 0', fontSize: '0.82rem' }}>
          {opening.summary}
        </p>
      )}

      {showBookMoves && (
        <div className="book-moves-list">
          {bookMoves.length === 0 ? (
            <span className="muted" style={{ fontSize: '0.82rem' }}>
              Out of opening book — calculate from here!
            </span>
          ) : (
            bookMoves.map((move) => (
              <button
                key={move.uci}
                type="button"
                disabled={!canPlayBookMoves}
                className="book-move-chip"
                title={move.opening_name}
                onClick={() => onPlayBookMove?.(move.uci)}
              >
                <strong>{move.san}</strong>
                <span className="muted">{move.opening_name}</span>
              </button>
            ))
          )}
        </div>
      )}
    </div>
  )
}
