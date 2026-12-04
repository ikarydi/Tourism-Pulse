import { bandLabel, formatIndicatorValue, ordinal, pressureBand } from '../lib/observatory'
import type { Observatory } from '../types/observatory'
import './ObservatoryCard.css'

export function ObservatoryCard({
  observatory,
  placeName,
}: {
  observatory: Observatory | null
  placeName: string
}) {
  if (!observatory || observatory.score === null || !observatory.indicators.length) {
    return (
      <article className="card observatory-card observatory-empty">
        <p className="eyebrow">Tourism Pressure Index</p>
        <p className="empty-note">No official regional pressure data for this place yet.</p>
      </article>
    )
  }

  const { score, level, region_name, level_name, indicators, method } = observatory

  return (
    <article className={`card observatory-card ${level ?? ''}`}>
      <div className="observatory-summary">
        <p className="eyebrow">Tourism Pressure Index</p>
        <div className="observatory-headline">
          <span className="observatory-score">{score.toFixed(0)}</span>
          <div className="observatory-headline-meta">
            {level && <span className={`band-pill ${level}`}>{bandLabel(level)} pressure</span>}
            <span>out of 100</span>
          </div>
        </div>
        <p className="observatory-explain">
          {/* Countries have no boundary row, so no region name. */}
          Data for {region_name ?? placeName} ({level_name}). Each indicator is ranked against European{' '}
          {level_name === 'country' ? 'countries' : 'regions at the same level'}; the score is the mean percentile.
        </p>
        {method && (
          <p className="observatory-method">
            Source: {indicators[0].source === 'eurostat' ? 'Eurostat' : indicators[0].source}, latest year available.
            Official statistics only.
          </p>
        )}
      </div>

      <div className="observatory-detail">
      <ul className="observatory-indicators">
        {indicators.map((reading) => (
          <li key={reading.indicator} className={pressureBand(reading.percentile)} title={reading.definition}>
            <div className="observatory-indicator-head">
              <span>{reading.label}</span>
              <span className="observatory-rank">
                #{reading.rank} of {reading.peers} · {reading.year}
                {reading.region_code !== observatory.nuts_code && ` · ${reading.level_name}`}
              </span>
            </div>
            <div className="observatory-track" aria-hidden="true">
              <span className="observatory-fill" style={{ width: `${reading.percentile}%` }} />
            </div>
            <div className="observatory-indicator-foot">
              <span>{formatIndicatorValue(reading)}</span>
              <span>{ordinal(reading.percentile)} percentile</span>
            </div>
          </li>
        ))}
      </ul>

      {!!observatory.dependence?.length && (
        <div className="observatory-dependence">
          <p className="mini-label">
            Economic dependence <span>shown beside the score, not part of it</span>
          </p>
          <ul className="observatory-indicators">
            {observatory.dependence.map((reading) => (
              <li key={reading.indicator} className="dependence" title={reading.definition}>
                <div className="observatory-indicator-head">
                  <span>{reading.label}</span>
                  <span className="observatory-rank">
                    #{reading.rank} of {reading.peers} · {reading.year}
                    {reading.region_code !== observatory.nuts_code && ` · ${reading.level_name}`}
                  </span>
                </div>
                <div className="observatory-track" aria-hidden="true">
                  <span className="observatory-fill" style={{ width: `${reading.percentile}%` }} />
                </div>
                <div className="observatory-indicator-foot">
                  <span>{formatIndicatorValue(reading)}</span>
                  <span>{ordinal(reading.percentile)} percentile</span>
                </div>
              </li>
            ))}
          </ul>
          <p className="observatory-method">
            Trade, transport, accommodation and food service (NACE G–I) as a share of the region's economy. Broader
            than tourism: Eurostat's regional accounts have no finer split.
          </p>
        </div>
      )}

      </div>
    </article>
  )
}
