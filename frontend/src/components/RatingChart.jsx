import { useId, useMemo, useRef, useState } from 'react'
import { formatSignedDelta } from '../features/chess/gameFormatters'

const CHART_WIDTH = 760
const CHART_HEIGHT = 270
const PAD_LEFT = 54
const PAD_RIGHT = 24
const PAD_TOP = 20
const PAD_BOTTOM = 42
const PLOT_WIDTH = CHART_WIDTH - PAD_LEFT - PAD_RIGHT
const PLOT_HEIGHT = CHART_HEIGHT - PAD_TOP - PAD_BOTTOM
const MS_PER_DAY = 86400000

function computeNiceYScale(values) {
  const minVal = Math.min(...values)
  const maxVal = Math.max(...values)
  const span = maxVal - minVal
  const padding = span === 0 ? 25 : Math.max(8, span * 0.22)
  const rawMin = minVal - padding
  const rawMax = maxVal + padding
  const roughStep = (rawMax - rawMin) / 4
  const stepOptions = [5, 10, 20, 25, 50, 100, 200, 250, 500]
  const step = stepOptions.find((candidate) => candidate >= roughStep) || 500
  const domainMin = Math.floor(rawMin / step) * step
  const domainMax = Math.ceil(rawMax / step) * step
  const ticks = []
  for (let tick = domainMin; tick <= domainMax; tick += step) {
    ticks.push(tick)
  }
  return { domainMin, domainMax, ticks }
}

function buildMonotoneSplinePath(coords) {
  const count = coords.length
  if (count === 0) {
    return ''
  }
  if (count === 1) {
    return `M ${coords[0].x.toFixed(2)} ${coords[0].y.toFixed(2)}`
  }
  if (count === 2) {
    const midX = (coords[0].x + coords[1].x) / 2
    return [
      `M ${coords[0].x.toFixed(2)} ${coords[0].y.toFixed(2)}`,
      `C ${midX.toFixed(2)} ${coords[0].y.toFixed(2)},`,
      `${midX.toFixed(2)} ${coords[1].y.toFixed(2)},`,
      `${coords[1].x.toFixed(2)} ${coords[1].y.toFixed(2)}`,
    ].join(' ')
  }

  const deltasX = []
  const slopes = []
  for (let i = 0; i < count - 1; i += 1) {
    const dx = Math.max(0.001, coords[i + 1].x - coords[i].x)
    deltasX.push(dx)
    slopes.push((coords[i + 1].y - coords[i].y) / dx)
  }

  const tangents = new Array(count)
  tangents[0] = slopes[0]
  tangents[count - 1] = slopes[count - 2]
  for (let i = 1; i < count - 1; i += 1) {
    if (slopes[i - 1] * slopes[i] <= 0) {
      tangents[i] = 0
    } else {
      tangents[i] = (slopes[i - 1] + slopes[i]) / 2
    }
  }

  for (let i = 0; i < count - 1; i += 1) {
    if (slopes[i] === 0) {
      tangents[i] = 0
      tangents[i + 1] = 0
    } else {
      const alpha = tangents[i] / slopes[i]
      const beta = tangents[i + 1] / slopes[i]
      const squaredSum = alpha * alpha + beta * beta
      if (squaredSum > 9) {
        const scale = 3 / Math.sqrt(squaredSum)
        tangents[i] = scale * alpha * slopes[i]
        tangents[i + 1] = scale * beta * slopes[i]
      }
    }
  }

  const segments = [`M ${coords[0].x.toFixed(2)} ${coords[0].y.toFixed(2)}`]
  for (let i = 0; i < count - 1; i += 1) {
    const dx = deltasX[i]
    const cp1x = coords[i].x + dx / 3
    const cp1y = coords[i].y + (tangents[i] * dx) / 3
    const cp2x = coords[i + 1].x - dx / 3
    const cp2y = coords[i + 1].y - (tangents[i + 1] * dx) / 3
    segments.push(
      `C ${cp1x.toFixed(2)} ${cp1y.toFixed(2)}, ${cp2x.toFixed(2)} ${cp2y.toFixed(2)}, ${coords[i + 1].x.toFixed(2)} ${coords[i + 1].y.toFixed(2)}`
    )
  }
  return segments.join(' ')
}

function formatAxisTime(timestampMs, spanMs, isSameDay) {
  const date = new Date(timestampMs)
  if (isSameDay) {
    return date.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })
  }
  if (spanMs <= 2 * MS_PER_DAY) {
    return date.toLocaleDateString([], { month: 'short', day: 'numeric' }) +
      ' ' +
      date.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })
  }
  if (spanMs <= 180 * MS_PER_DAY) {
    return date.toLocaleDateString([], { month: 'short', day: 'numeric' })
  }
  return date.toLocaleDateString([], { month: 'short', year: '2-digit' })
}

function formatTooltipTimestamp(timestampMs) {
  return new Date(timestampMs).toLocaleString([], {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  })
}

export function SmoothSparkline({ history = [], color = '#81b64c', height = 42 }) {
  const ordered = useMemo(() => [...history].reverse(), [history])

  const { linePath, areaPath } = useMemo(() => {
    if (ordered.length < 2) {
      return { linePath: '', areaPath: '' }
    }
    const values = ordered.map((item) => item.new_rating)
    const minVal = Math.min(...values) - 10
    const maxVal = Math.max(...values) + 10
    const range = Math.max(1, maxVal - minVal)
    const coords = values.map((val, index) => ({
      x: (index / (values.length - 1)) * 120,
      y: height - 4 - ((val - minVal) / range) * (height - 8),
    }))
    const curve = buildMonotoneSplinePath(coords)
    return {
      linePath: curve,
      areaPath: `${curve} L 120 ${height} L 0 ${height} Z`,
    }
  }, [ordered, height])

  if (ordered.length < 2) {
    return (
      <svg
        viewBox={`0 0 120 ${height}`}
        className="prof-sparkline"
        style={{ height }}
        preserveAspectRatio="none"
      >
        <line
          x1="0"
          y1={height / 2}
          x2="120"
          y2={height / 2}
          stroke={color}
          strokeWidth="2"
          opacity="0.65"
          vectorEffect="non-scaling-stroke"
        />
      </svg>
    )
  }

  return (
    <svg
      viewBox={`0 0 120 ${height}`}
      className="prof-sparkline"
      style={{ height }}
      preserveAspectRatio="none"
    >
      <path d={areaPath} fill={color} opacity="0.18" />
      <path
        d={linePath}
        fill="none"
        stroke={color}
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
        vectorEffect="non-scaling-stroke"
      />
    </svg>
  )
}

export default function RatingChart({ points = [], color = '#5ea8d8' }) {
  const svgRef = useRef(null)
  const gradientId = useId().replace(/:/g, '')
  const [hoveredIndex, setHoveredIndex] = useState(null)

  const chartModel = useMemo(() => {
    if (points.length === 0) {
      return null
    }
    const ratings = points.map((point) => point.rating)
    const { domainMin, domainMax, ticks: yTicks } = computeNiceYScale(ratings)
    const yRange = Math.max(1, domainMax - domainMin)
    const mapY = (rating) =>
      PAD_TOP + PLOT_HEIGHT - ((rating - domainMin) / yRange) * PLOT_HEIGHT

    const minTime = points[0].timestampMs
    const maxTime = points[points.length - 1].timestampMs
    const rawSpan = maxTime - minTime
    const firstDate = new Date(minTime).toDateString()
    const lastDate = new Date(maxTime).toDateString()
    const isSameDay = firstDate === lastDate

    const coords = points.map((point, index) => {
      let ratio = 0.5
      if (points.length > 1) {
        if (rawSpan > 0) {
          const timeRatio = (point.timestampMs - minTime) / rawSpan
          const indexRatio = index / (points.length - 1)
          ratio = rawSpan < 60000 ? indexRatio : timeRatio
        } else {
          ratio = index / (points.length - 1)
        }
      }
      return {
        x: PAD_LEFT + ratio * PLOT_WIDTH,
        y: mapY(point.rating),
        point,
      }
    })

    for (let i = 1; i < coords.length; i += 1) {
      if (coords[i].x <= coords[i - 1].x) {
        coords[i].x = Math.min(PAD_LEFT + PLOT_WIDTH, coords[i - 1].x + 0.5)
      }
    }

    const linePath =
      coords.length === 1
        ? `M ${PAD_LEFT} ${coords[0].y.toFixed(2)} L ${PAD_LEFT + PLOT_WIDTH} ${coords[0].y.toFixed(2)}`
        : buildMonotoneSplinePath(coords)

    const startX = coords.length === 1 ? PAD_LEFT : coords[0].x
    const endX = coords.length === 1 ? PAD_LEFT + PLOT_WIDTH : coords[coords.length - 1].x
    const bottomY = PAD_TOP + PLOT_HEIGHT
    const areaPath = `${linePath} L ${endX.toFixed(2)} ${bottomY} L ${startX.toFixed(2)} ${bottomY} Z`

    const xTicks = []
    if (points.length === 1) {
      xTicks.push({
        x: PAD_LEFT + PLOT_WIDTH / 2,
        label: formatAxisTime(minTime, 0, true),
      })
    } else if (rawSpan < 60000) {
      const tickCount = Math.min(points.length, 5)
      for (let i = 0; i < tickCount; i += 1) {
        const idx = Math.round((i / (tickCount - 1)) * (coords.length - 1))
        xTicks.push({
          x: coords[idx].x,
          label: formatAxisTime(points[idx].timestampMs, rawSpan, isSameDay),
        })
      }
    } else {
      const tickCount = Math.min(6, Math.max(2, Math.min(points.length, 6)))
      for (let i = 0; i < tickCount; i += 1) {
        const fraction = i / (tickCount - 1)
        const tickMs = minTime + fraction * rawSpan
        xTicks.push({
          x: PAD_LEFT + fraction * PLOT_WIDTH,
          label: formatAxisTime(tickMs, rawSpan, isSameDay),
        })
      }
    }

    return {
      yTicks: yTicks.map((value) => ({ value, y: mapY(value) })),
      xTicks,
      coords,
      linePath,
      areaPath,
      bottomY,
    }
  }, [points])

  if (!chartModel) {
    return (
      <div className="stats-chart-empty">
        <p className="muted" style={{ margin: 0 }}>
          No rated games match the selected filter and time range.
        </p>
      </div>
    )
  }

  const handleMouseMove = (event) => {
    const svgElement = svgRef.current
    if (!svgElement) {
      return
    }
    const rect = svgElement.getBoundingClientRect()
    const svgX = ((event.clientX - rect.left) / rect.width) * CHART_WIDTH
    let closestIdx = 0
    let closestDist = Infinity
    chartModel.coords.forEach((coord, index) => {
      const dist = Math.abs(coord.x - svgX)
      if (dist < closestDist) {
        closestDist = dist
        closestIdx = index
      }
    })
    setHoveredIndex(closestIdx)
  }

  const activeCoord = hoveredIndex !== null ? chartModel.coords[hoveredIndex] : null
  const tooltipWidth = 178
  const tooltipHeight = 62
  const tooltipX = activeCoord
    ? activeCoord.x + 14 + tooltipWidth > CHART_WIDTH - 8
      ? activeCoord.x - tooltipWidth - 14
      : activeCoord.x + 14
    : 0
  const tooltipY = activeCoord
    ? Math.max(8, Math.min(activeCoord.y - tooltipHeight / 2, CHART_HEIGHT - PAD_BOTTOM - tooltipHeight))
    : 0

  return (
    <div className="stats-chart-wrap">
      <svg
        ref={svgRef}
        viewBox={`0 0 ${CHART_WIDTH} ${CHART_HEIGHT}`}
        className="stats-chart-svg"
        onMouseMove={handleMouseMove}
        onMouseLeave={() => setHoveredIndex(null)}
      >
        <defs>
          <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={color} stopOpacity="0.34" />
            <stop offset="100%" stopColor={color} stopOpacity="0.02" />
          </linearGradient>
        </defs>

        {chartModel.yTicks.map((tick) => (
          <g key={tick.value}>
            <line
              x1={PAD_LEFT}
              y1={tick.y}
              x2={PAD_LEFT + PLOT_WIDTH}
              y2={tick.y}
              stroke="rgba(255,255,255,0.08)"
              strokeDasharray="3 4"
            />
            <text
              x={PAD_LEFT - 10}
              y={tick.y + 4}
              textAnchor="end"
              fill="#9e9990"
              fontSize="11"
            >
              {tick.value}
            </text>
          </g>
        ))}

        {chartModel.xTicks.map((tick, index) => (
          <g key={`${tick.x}-${index}`}>
            <line
              x1={tick.x}
              y1={PAD_TOP}
              x2={tick.x}
              y2={chartModel.bottomY}
              stroke="rgba(255,255,255,0.06)"
              strokeDasharray="3 4"
            />
            <text
              x={tick.x}
              y={CHART_HEIGHT - 14}
              textAnchor={
                index === 0 && chartModel.xTicks.length > 1
                  ? 'start'
                  : index === chartModel.xTicks.length - 1 && chartModel.xTicks.length > 1
                    ? 'end'
                    : 'middle'
              }
              fill="#9e9990"
              fontSize="11"
            >
              {tick.label}
            </text>
          </g>
        ))}

        <path d={chartModel.areaPath} fill={`url(#${gradientId})`} />
        <path
          d={chartModel.linePath}
          fill="none"
          stroke={color}
          strokeWidth="2.6"
          strokeLinecap="round"
          strokeLinejoin="round"
        />

        {chartModel.coords.length <= 24 &&
          chartModel.coords.map((coord, index) => (
            <circle
              key={`${coord.point.id || index}`}
              cx={coord.x}
              cy={coord.y}
              r={hoveredIndex === index ? 5.5 : 3.2}
              fill={hoveredIndex === index ? '#ffffff' : color}
              stroke={color}
              strokeWidth="2"
            />
          ))}

        {activeCoord && (
          <g pointerEvents="none">
            <line
              x1={activeCoord.x}
              y1={PAD_TOP}
              x2={activeCoord.x}
              y2={chartModel.bottomY}
              stroke="rgba(255,255,255,0.28)"
              strokeDasharray="3 3"
            />
            <circle
              cx={activeCoord.x}
              cy={activeCoord.y}
              r="7"
              fill={color}
              fillOpacity="0.25"
            />
            <circle
              cx={activeCoord.x}
              cy={activeCoord.y}
              r="4.5"
              fill="#ffffff"
              stroke={color}
              strokeWidth="2.2"
            />
            <g transform={`translate(${tooltipX}, ${tooltipY})`}>
              <rect
                width={tooltipWidth}
                height={tooltipHeight}
                rx="7"
                fill="#1d1b18"
                stroke="rgba(255,255,255,0.16)"
              />
              <text x="11" y="21" fill="#f3f1ed" fontSize="13" fontWeight="700">
                {activeCoord.point.rating} Elo
                {activeCoord.point.delta !== null && activeCoord.point.delta !== undefined
                  ? ` (${formatSignedDelta(activeCoord.point.delta)})`
                  : ''}
              </text>
              <text x="11" y="38" fill="#b7b2a8" fontSize="10.5">
                {activeCoord.point.subtitle}
              </text>
              <text x="11" y="53" fill="#8f8a81" fontSize="10">
                {formatTooltipTimestamp(activeCoord.point.timestampMs)}
              </text>
            </g>
          </g>
        )}
      </svg>
    </div>
  )
}
