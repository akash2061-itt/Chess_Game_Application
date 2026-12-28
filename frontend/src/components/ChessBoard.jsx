import { useCallback, useMemo, useState } from 'react'
import { Chessboard } from 'react-chessboard'
import { BOARD_ANIMATION_DURATION_MS, PLAYER_COLOR } from '../app/constants'
import { BOARD_THEMES, DEFAULT_BOARD_THEME } from '../features/chess/boardThemes'
import { findKingSquare, parseFenBoard, squareNameToCoords } from '../features/chess/fenUtils'
import { MOVE_MARKER_STYLES } from '../features/chess/moveMarkers'
import MoveMarkerBadge from './MoveMarkerBadge'

function colorFromPieceType(pieceType) {
  if (!pieceType) {
    return null
  }
  return pieceType.startsWith('w') ? PLAYER_COLOR.WHITE : PLAYER_COLOR.BLACK
}

export default function ChessBoard({
  fen,
  legalMoves = [],
  lastMoveUci = '',
  isCheck = false,
  turn = PLAYER_COLOR.WHITE,
  flipped = false,
  interactive = true,
  allowedColor = null,
  boardTheme = DEFAULT_BOARD_THEME,
  arrows = [],
  moveMarkers = [],
  enablePremoves = false,
  premove = null,
  onPremoveSet = null,
  onMoveAttempt,
}) {
  const [selectedSquare, setSelectedSquare] = useState(null)
  const boardMatrix = useMemo(() => parseFenBoard(fen), [fen])
  const activeTheme = BOARD_THEMES[boardTheme] || BOARD_THEMES[DEFAULT_BOARD_THEME]
  const isPremovePhase = Boolean(
    enablePremoves && onPremoveSet && interactive && allowedColor && turn !== allowedColor
  )

  const destinationsBySource = useMemo(() => {
    const map = new Map()
    for (const uci of legalMoves) {
      const from = uci.slice(0, 2)
      const to = uci.slice(2, 4)
      if (!map.has(from)) {
        map.set(from, new Set())
      }
      map.get(from).add(to)
    }
    return map
  }, [legalMoves])

  const canMoveColor = (color) => {
    if (!interactive || !color) {
      return false
    }
    if (isPremovePhase) {
      return color === allowedColor
    }
    if (color !== turn) {
      return false
    }
    return !allowedColor || color === allowedColor
  }

  const markerBadgesBySquare = useMemo(() => {
    const badges = {}
    for (const marker of moveMarkers) {
      if (marker?.toSquare && MOVE_MARKER_STYLES[marker.classification]) {
        badges[marker.toSquare] = marker.classification
      }
    }
    return badges
  }, [moveMarkers])

  const squareStyles = useMemo(() => {
    const styles = {}

    if (lastMoveUci && lastMoveUci.length >= 4) {
      styles[lastMoveUci.slice(0, 2)] = { backgroundColor: activeTheme.lastMoveSquare }
      styles[lastMoveUci.slice(2, 4)] = { backgroundColor: activeTheme.lastMoveSquare }
    }

    for (const marker of moveMarkers) {
      const markerStyle = MOVE_MARKER_STYLES[marker?.classification]
      if (!markerStyle || !markerStyle.squareTint) {
        continue
      }
      if (marker.fromSquare) {
        styles[marker.fromSquare] = { backgroundColor: markerStyle.squareTint }
      }
      if (marker.toSquare) {
        styles[marker.toSquare] = { backgroundColor: markerStyle.squareTint }
      }
    }

    if (premove?.from && premove?.to) {
      styles[premove.from] = { backgroundColor: 'rgba(224, 90, 71, 0.42)' }
      styles[premove.to] = { backgroundColor: 'rgba(224, 90, 71, 0.62)' }
    }

    if (selectedSquare) {
      styles[selectedSquare] = { backgroundColor: activeTheme.selectedSquare }
      const legalTargets = destinationsBySource.get(selectedSquare)
      if (!isPremovePhase && legalTargets) {
        for (const targetSquare of legalTargets) {
          const { row, col } = squareNameToCoords(targetSquare)
          const hasTargetPiece = Boolean(boardMatrix[row]?.[col])
          styles[targetSquare] = {
            ...(styles[targetSquare] || {}),
            background: hasTargetPiece
              ? 'radial-gradient(circle, rgba(0,0,0,0) 60%, rgba(0,0,0,0.32) 64%)'
              : 'radial-gradient(circle, rgba(0,0,0,0.28) 22%, rgba(0,0,0,0) 25%)',
          }
        }
      }
    }

    if (isCheck) {
      const checkedKingSquare = findKingSquare(boardMatrix, turn)
      if (checkedKingSquare) {
        styles[checkedKingSquare] = {
          background: 'radial-gradient(circle, #e05a47 22%, rgba(224,90,71,0.45) 75%)',
        }
      }
    }

    return styles
  }, [
    lastMoveUci,
    moveMarkers,
    premove,
    isPremovePhase,
    selectedSquare,
    destinationsBySource,
    boardMatrix,
    isCheck,
    turn,
    activeTheme,
  ])

  const attemptMove = (sourceSquare, targetSquare) => {
    if (isPremovePhase) {
      if (sourceSquare === targetSquare) {
        return false
      }
      setSelectedSquare(null)
      onPremoveSet({ from: sourceSquare, to: targetSquare })
      return true
    }
    const validTargets = destinationsBySource.get(sourceSquare)
    if (!validTargets || !validTargets.has(targetSquare)) {
      return false
    }
    setSelectedSquare(null)
    onMoveAttempt(sourceSquare, targetSquare)
    return true
  }

  const handlePieceDrop = ({ sourceSquare, targetSquare }) => {
    if (!interactive || !targetSquare || sourceSquare === targetSquare) {
      return false
    }
    return attemptMove(sourceSquare, targetSquare)
  }

  const handleSquareClick = ({ piece, square }) => {
    if (!interactive) {
      return
    }
    if (selectedSquare && selectedSquare !== square) {
      if (attemptMove(selectedSquare, square)) {
        return
      }
    }
    const clickedColor = colorFromPieceType(piece?.pieceType)
    if (canMoveColor(clickedColor)) {
      setSelectedSquare((previous) => (previous === square ? null : square))
      return
    }
    setSelectedSquare(null)
    if (premove && onPremoveSet) {
      onPremoveSet(null)
    }
  }

  const handleCanDragPiece = ({ piece }) => {
    return canMoveColor(colorFromPieceType(piece?.pieceType))
  }

  const renderSquare = useCallback(
    ({ square, children }) => {
      const classification = markerBadgesBySquare[square]
      return (
        <div
          style={{
            width: '100%',
            height: '100%',
            position: 'relative',
            transition: 'background-color 0.22s ease',
            ...squareStyles[square],
          }}
        >
          {children}
          {classification && <MoveMarkerBadge key={`${square}-${classification}`} classification={classification} />}
        </div>
      )
    },
    [markerBadgesBySquare, squareStyles]
  )

  const handleContextMenu = (event) => {
    if (!premove || !onPremoveSet) {
      return
    }
    event.preventDefault()
    setSelectedSquare(null)
    onPremoveSet(null)
  }

  return (
    <div className="chessboard-frame" onContextMenu={handleContextMenu}>
      <Chessboard
        options={{
          position: fen,
          boardOrientation: flipped ? 'black' : 'white',
          allowDragging: interactive,
          showNotation: true,
          animationDurationInMs: BOARD_ANIMATION_DURATION_MS,
          arrows,
          boardStyle: {
            borderRadius: '6px',
            boxShadow: '0 8px 24px rgba(0, 0, 0, 0.35)',
          },
          lightSquareStyle: { backgroundColor: activeTheme.lightSquare },
          darkSquareStyle: { backgroundColor: activeTheme.darkSquare },
          squareStyles,
          squareRenderer: renderSquare,
          canDragPiece: handleCanDragPiece,
          onPieceDrop: handlePieceDrop,
          onSquareClick: handleSquareClick,
        }}
      />
    </div>
  )
}
