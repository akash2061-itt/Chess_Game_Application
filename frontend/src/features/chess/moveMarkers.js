import {
  GAME_RESULT,
  GAME_STATUS,
  MOVE_CLASSIFICATION,
  PLAYER_COLOR,
  TERMINATION_TYPE,
} from '../../app/constants'
import { findKingSquare, parseFenBoard } from './fenUtils'

export const MOVE_MARKER_STYLES = {
  [MOVE_CLASSIFICATION.BRILLIANT]: {
    label: 'Brilliant',
    symbol: '!!',
    badgeBg: '#1baca6',
    squareTint: 'rgba(27, 172, 166, 0.44)',
  },
  [MOVE_CLASSIFICATION.GREAT]: {
    label: 'Great',
    symbol: '!',
    badgeBg: '#5c8bb0',
    squareTint: 'rgba(92, 139, 176, 0.44)',
  },
  [MOVE_CLASSIFICATION.BOOK]: {
    label: 'Book',
    symbol: 'B',
    badgeBg: '#a88765',
    squareTint: 'rgba(168, 135, 101, 0.45)',
  },
  [MOVE_CLASSIFICATION.BEST]: {
    label: 'Best',
    symbol: '★',
    badgeBg: '#81b64c',
    squareTint: 'rgba(129, 182, 76, 0.44)',
  },
  [MOVE_CLASSIFICATION.GOOD]: {
    label: 'Good',
    symbol: '✓',
    badgeBg: '#96bc4b',
    squareTint: 'rgba(150, 188, 75, 0.44)',
  },
  [MOVE_CLASSIFICATION.INACCURACY]: {
    label: 'Inaccuracy',
    symbol: '?!',
    badgeBg: '#f0c15c',
    squareTint: 'rgba(240, 193, 92, 0.48)',
  },
  [MOVE_CLASSIFICATION.MISTAKE]: {
    label: 'Mistake',
    symbol: '?',
    badgeBg: '#e6912c',
    squareTint: 'rgba(230, 145, 44, 0.48)',
  },
  [MOVE_CLASSIFICATION.BLUNDER]: {
    label: 'Blunder',
    symbol: '??',
    badgeBg: '#ca3431',
    squareTint: 'rgba(202, 52, 49, 0.5)',
  },
  [MOVE_CLASSIFICATION.WINNER]: {
    label: 'Winner',
    symbol: '♔',
    badgeBg: '#81b64c',
    squareTint: null,
  },
  [MOVE_CLASSIFICATION.CHECKMATED]: {
    label: 'Checkmate',
    symbol: '#',
    badgeBg: '#ca3431',
    squareTint: null,
  },
  [MOVE_CLASSIFICATION.DRAW]: {
    label: 'Draw',
    symbol: '½',
    badgeBg: '#767a82',
    squareTint: null,
  },
}

export function buildMoveArrow(uci, color) {
  if (!uci || uci.length < 4) {
    return null
  }
  return {
    startSquare: uci.slice(0, 2),
    endSquare: uci.slice(2, 4),
    color,
  }
}

export function buildPlayerMoveMarker(coachFeedback) {
  if (!coachFeedback) {
    return []
  }
  const { classification, move_uci: moveUci } = coachFeedback
  if (moveUci && moveUci.length >= 4 && MOVE_MARKER_STYLES[classification]) {
    return [
      {
        fromSquare: moveUci.slice(0, 2),
        toSquare: moveUci.slice(2, 4),
        classification,
      },
    ]
  }
  return []
}

function buildEndgameMarkers(gameState) {
  if (!gameState || gameState.status !== GAME_STATUS.COMPLETED || !gameState.current_fen) {
    return null
  }

  const boardMatrix = parseFenBoard(gameState.current_fen)
  if (
    gameState.termination === TERMINATION_TYPE.CHECKMATE &&
    (gameState.result === GAME_RESULT.WHITE_WIN || gameState.result === GAME_RESULT.BLACK_WIN)
  ) {
    const winnerColor =
      gameState.result === GAME_RESULT.WHITE_WIN ? PLAYER_COLOR.WHITE : PLAYER_COLOR.BLACK
    const loserColor =
      winnerColor === PLAYER_COLOR.WHITE ? PLAYER_COLOR.BLACK : PLAYER_COLOR.WHITE
    const winnerKingSquare = findKingSquare(boardMatrix, winnerColor)
    const loserKingSquare = findKingSquare(boardMatrix, loserColor)
    const markers = []

    const matingMoveUci = gameState.last_move_uci || ''
    if (matingMoveUci.length >= 4) {
      const matingDest = matingMoveUci.slice(2, 4)
      if (matingDest !== winnerKingSquare && matingDest !== loserKingSquare) {
        markers.push({
          fromSquare: matingMoveUci.slice(0, 2),
          toSquare: matingDest,
          classification: MOVE_CLASSIFICATION.BEST,
        })
      }
    }

    if (winnerKingSquare) {
      markers.push({ toSquare: winnerKingSquare, classification: MOVE_CLASSIFICATION.WINNER })
    }
    if (loserKingSquare) {
      markers.push({ toSquare: loserKingSquare, classification: MOVE_CLASSIFICATION.CHECKMATED })
    }
    return markers
  }

  if (gameState.result === GAME_RESULT.DRAW) {
    return [PLAYER_COLOR.WHITE, PLAYER_COLOR.BLACK]
      .map((color) => findKingSquare(boardMatrix, color))
      .filter(Boolean)
      .map((square) => ({ toSquare: square, classification: MOVE_CLASSIFICATION.DRAW }))
  }

  return null
}

export function buildCoachMoveMarkers(coachFeedback, gameState = null) {
  const endgameMarkers = buildEndgameMarkers(gameState)
  if (endgameMarkers) {
    return endgameMarkers
  }
  if (!coachFeedback) {
    return []
  }

  const markers = buildPlayerMoveMarker(coachFeedback)
  const { ai_move_uci: aiMoveUci, ai_is_book: aiIsBook } = coachFeedback

  if (aiIsBook && aiMoveUci && aiMoveUci.length >= 4) {
    const aiDest = aiMoveUci.slice(2, 4)
    const alreadyMarked = markers.some((item) => item.toSquare === aiDest)
    if (!alreadyMarked) {
      markers.push({
        fromSquare: aiMoveUci.slice(0, 2),
        toSquare: aiDest,
        classification: MOVE_CLASSIFICATION.BOOK,
      })
    }
  }

  return markers
}
