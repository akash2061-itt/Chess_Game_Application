import { BOARD_THEMES } from '../features/chess/boardThemes'

export default function BoardThemeSelect({ id, value, onChange, marginBottom = '0.75rem' }) {
  return (
    <div className="form-group" style={{ marginBottom }}>
      <label htmlFor={id}>Board Theme</label>
      <select
        id={id}
        value={value}
        onChange={(event) => onChange(event.target.value)}
      >
        {Object.entries(BOARD_THEMES).map(([themeKey, themeConfig]) => (
          <option key={themeKey} value={themeKey}>
            {themeConfig.label}
          </option>
        ))}
      </select>
    </div>
  )
}
