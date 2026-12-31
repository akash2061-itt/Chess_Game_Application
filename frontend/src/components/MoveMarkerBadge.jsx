import { MOVE_CLASSIFICATION } from '../app/constants'
import { MOVE_MARKER_STYLES } from '../features/chess/moveMarkers'

function SvgIcon({ children }) {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true" className="move-marker-svg">
      {children}
    </svg>
  )
}

function MarkerGlyph({ classification }) {
  switch (classification) {
    case MOVE_CLASSIFICATION.BOOK:
      return (
        <SvgIcon>
          <path
            fill="currentColor"
            d="M12 6.2C10.5 5 8.3 4.5 6 4.5H3.5A1.5 1.5 0 0 0 2 6v11.5A1.5 1.5 0 0 0 3.5 19H6c2.2 0 4.2.5 5.5 1.5V6.2zm1 14.3c1.3-1 3.3-1.5 5.5-1.5h2A1.5 1.5 0 0 0 22 17.5V6a1.5 1.5 0 0 0-1.5-1.5H18c-2.3 0-4.5.5-6 1.7v14.3z"
          />
        </SvgIcon>
      )
    case MOVE_CLASSIFICATION.BEST:
      return (
        <SvgIcon>
          <path
            fill="currentColor"
            d="M12 2.8l2.7 5.5 6 .9-4.3 4.2 1 6-5.4-2.8-5.4 2.8 1-6-4.3-4.2 6-.9z"
          />
        </SvgIcon>
      )
    case MOVE_CLASSIFICATION.GOOD:
      return (
        <SvgIcon>
          <path
            fill="none"
            stroke="currentColor"
            strokeWidth="3.2"
            strokeLinecap="round"
            strokeLinejoin="round"
            d="M5.5 12.5l4.2 4.2 8.8-9"
          />
        </SvgIcon>
      )
    case MOVE_CLASSIFICATION.WINNER:
      return (
        <SvgIcon>
          <path
            fill="currentColor"
            d="M3.5 17.5h17l1.2-9-5 3.6L12 5.5 7.3 12.1l-5-3.6 1.2 9zm1 2.2h15v-1.4h-15v1.4z"
          />
        </SvgIcon>
      )
    case MOVE_CLASSIFICATION.CHECKMATED:
      return (
        <SvgIcon>
          <g transform="rotate(-40 12 12)">
            <path
              fill="currentColor"
              d="M11 3.5h2v2h2v2h-2v1.6l3.2 1.9-1.4 6.5H9.2L7.8 11 11 9.1V7.5H9v-2h2v-2zm-2.5 15h7V20h-7v-1.5z"
            />
          </g>
        </SvgIcon>
      )
    default:
      return <span>{MOVE_MARKER_STYLES[classification]?.symbol || ''}</span>
  }
}

export default function MoveMarkerBadge({ classification }) {
  const markerConfig = MOVE_MARKER_STYLES[classification]
  if (!markerConfig) {
    return null
  }

  return (
    <span
      className="move-marker-badge"
      title={markerConfig.label}
      style={{ backgroundColor: markerConfig.badgeBg }}
    >
      <MarkerGlyph classification={classification} />
    </span>
  )
}
