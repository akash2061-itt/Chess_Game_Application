export default function TrophyShowcase({ trophies = [] }) {
  return (
    <div className="card">
      <h3 style={{ marginTop: 0 }}>E-Trophies ({trophies.length})</h3>
      {trophies.length === 0 ? (
        <p className="muted" style={{ marginBottom: 0 }}>
          No trophies earned yet. Win a tournament to display its e-trophy here!
        </p>
      ) : (
        <div className="trophy-grid">
          {trophies.map((trophy) => (
            <div key={trophy.id} className="trophy-card">
              <span className="trophy-icon">{trophy.trophy_icon || '🏆'}</span>
              <div>
                <strong>{trophy.trophy_name}</strong>
                <div className="muted" style={{ fontSize: '0.78rem' }}>
                  {trophy.tournament_name} · {trophy.tournament_format.replaceAll('_', ' ')}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
