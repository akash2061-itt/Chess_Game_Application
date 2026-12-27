import { TIME_CONTROL_CATEGORIES } from '../features/chess/timeControlMeta'

export default function RatingBadgesRow({ ratings, style }) {
  if (!ratings) {
    return null
  }
  return (
    <div className="row-actions" style={{ flexWrap: 'wrap', ...style }}>
      {TIME_CONTROL_CATEGORIES.map((category) => (
        <span key={category.key} className="badge">
          {category.label}: {ratings[category.key] ?? 1200}
        </span>
      ))}
    </div>
  )
}
