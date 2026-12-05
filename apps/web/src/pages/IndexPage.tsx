import { useEffect, useMemo, useState } from 'react'
import { getObservatoryRanking } from '../api/observatory'
import { CONTEXT_RULE } from '../components/context/ContextNote'
import { bandLabel, formatIndicatorValue, OBSERVATORY_INDICATORS, pressureBand } from '../lib/observatory'
import { isCurated } from '../lib/places'
import type { IndicatorReading, ObservatoryRanking } from '../types/observatory'
import type { Place } from '../types/place'
import './IndexPage.css'

type Scope = 'destination' | 'country'

const INDICATOR_COPY: Record<string, string> = {
  tourism_intensity: 'Nights spent per 1,000 residents.',
  tourism_density: 'Nights spent per km² of land.',
  seasonality_peak_share: "Share of the year's nights in the busiest month.",
  str_share: 'Share of nights booked through online platforms.',
}

function readingOf(row: ObservatoryRanking, key: string): IndicatorReading | undefined {
  return row.indicators.find((reading) => reading.indicator === key)
}

export function IndexPage({
  places,
  onOpenPlace,
  onOpenAllRegions,
}: {
  places: Place[]
  onOpenPlace: (placeId: number) => void
  onOpenAllRegions: () => void
}) {
  const [rows, setRows] = useState<ObservatoryRanking[]>([])
  const [total, setTotal] = useState<number | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [scope, setScope] = useState<Scope>('destination')
  const [country, setCountry] = useState('')
  const [search, setSearch] = useState('')

  useEffect(() => {
    let cancelled = false
    getObservatoryRanking()
      .then((ranking) => {
        if (cancelled) return
        setTotal(ranking.length)
        setRows(ranking.filter((row) => isCurated(row) && row.score !== null))
      })
      .catch((cause) => !cancelled && setError(cause instanceof Error ? cause.message : 'Unable to load the index.'))
      .finally(() => !cancelled && setLoading(false))
    return () => {
      cancelled = true
    }
  }, [])

  const countryNames = useMemo(() => {
    const names = new Map<string, string>()
    for (const place of places) if (place.place_type === 'country' && place.country_code) names.set(place.country_code, place.name)
    return names
  }, [places])

  const scoped = useMemo(() => rows.filter((row) => row.place_type === scope), [rows, scope])

  const countries = useMemo(
    () =>
      [...new Set(scoped.map((row) => row.country_code).filter((code): code is string => Boolean(code)))]
        .map((code) => ({ code, name: countryNames.get(code) ?? code }))
        .sort((a, b) => a.name.localeCompare(b.name)),
    [scoped, countryNames],
  )

  const ranked = useMemo(() => {
    const needle = search.trim().toLowerCase()
    return scoped
      .filter((row) => (!country || row.country_code === country) && (!needle || row.place_name.toLowerCase().includes(needle)))
      .sort((a, b) => (b.score ?? -1) - (a.score ?? -1))
  }, [scoped, country, search])

  const summary = useMemo(() => {
    const years = rows.flatMap((row) => row.indicators.map((reading) => reading.year))
    return {
      places: rows.length,
      high: rows.filter((row) => row.level === 'high').length,
      latestYear: years.length ? Math.max(...years) : null,
      earliestYear: years.length ? Math.min(...years) : null,
    }
  }, [rows])

  return (
    <div className="index-page">
      <section className="index-hero">
        <div className="index-hero-copy">
          <p className="eyebrow">Tourism Pressure Index · Europe</p>
          <h2>How much pressure does tourism put on a place, compared with the rest of Europe?</h2>
          <p className="index-lede">
            A transparent 0 to 100 score built only from official statistics. Each destination is ranked against every
            European region at the same level on four Eurostat indicators, and the score is the mean of those
            percentiles. No models, no social media, no black box.
          </p>
          <div className="index-ramp" aria-label="Score bands">
            <span className="band-pill low">Low, below 40</span>
            <span className="band-pill moderate">Moderate, 40 to 70</span>
            <span className="band-pill high">High, 70 and above</span>
          </div>
        </div>
        <dl className="index-stats">
          <div>
            <dt>Destinations and countries scored</dt>
            <dd className="num">{loading ? '…' : summary.places}</dd>
          </div>
          <div>
            <dt>In the high band</dt>
            <dd className="num">{loading ? '…' : summary.high}</dd>
          </div>
          <div>
            <dt>Data years</dt>
            <dd className="num">
              {summary.latestYear === null
                ? '…'
                : summary.earliestYear === summary.latestYear
                  ? summary.latestYear
                  : `${summary.earliestYear}–${summary.latestYear}`}
            </dd>
          </div>
        </dl>
      </section>

      <div className="index-layout">
        <section className="index-ranking" aria-label="Ranking">
          <div className="index-toolbar">
            <div className="segmented index-scope" role="radiogroup" aria-label="Scope">
              {(['destination', 'country'] as const).map((value) => (
                <button
                  key={value}
                  type="button"
                  role="radio"
                  aria-checked={scope === value}
                  className={scope === value ? 'active' : ''}
                  onClick={() => {
                    setScope(value)
                    setCountry('')
                  }}
                >
                  {value === 'destination' ? 'Destinations' : 'Countries'}
                </button>
              ))}
            </div>
            {scope === 'destination' && (
              <select className="field index-country" value={country} onChange={(event) => setCountry(event.target.value)}>
                <option value="">All countries</option>
                {countries.map((item) => (
                  <option key={item.code} value={item.code}>
                    {item.name}
                  </option>
                ))}
              </select>
            )}
            <input
              className="field index-search"
              type="search"
              placeholder="Find a place"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />
          </div>

          {loading && (
            <div className="state-panel loading-panel">
              <span className="spinner" />
              Ranking destinations against Europe...
            </div>
          )}
          {error && (
            <div className="state-panel error">
              <strong>Connection issue</strong>
              <span>{error}</span>
            </div>
          )}
          {!loading && !error && !ranked.length && (
            <div className="state-panel">
              <strong>No places match</strong>
              <span>Try another country or clear the search.</span>
            </div>
          )}

          {!!ranked.length && (
            <div className="index-list-wrap">
            <ol className="index-list">
              <li className="index-list-head" aria-hidden="true">
                <span>#</span>
                <span>Place</span>
                <span>Score</span>
                {OBSERVATORY_INDICATORS.map((indicator) => (
                  <span key={indicator.key}>{indicator.short}</span>
                ))}
              </li>
              {ranked.map((row, index) => {
                const band = row.level ?? pressureBand(row.score ?? 0)
                return (
                  <li key={row.place_id}>
                    <button type="button" className="index-row" onClick={() => onOpenPlace(row.place_id)}>
                      <span className="index-rank num">{index + 1}</span>
                      <span className="index-place">
                        <strong>{row.place_name}</strong>
                        <span>
                          {row.place_type === 'country'
                            ? 'National figures'
                            : [row.region_name ?? row.nuts_code, countryNames.get(row.country_code ?? '') ?? row.country_code]
                                .filter(Boolean)
                                .join(' · ')}
                        </span>
                      </span>
                      <span className={`index-score ${band}`}>
                        <strong className="num">{row.score?.toFixed(0)}</strong>
                        <span className={`band-pill ${band}`}>{bandLabel(band)}</span>
                      </span>
                      {OBSERVATORY_INDICATORS.map((indicator) => {
                        const reading = readingOf(row, indicator.key)
                        if (!reading) {
                          return (
                            <span key={indicator.key} className="index-bar missing" title="No official data">
                              <span className="index-bar-value">No data</span>
                            </span>
                          )
                        }
                        return (
                          <span
                            key={indicator.key}
                            className={`index-bar ${pressureBand(reading.percentile)}`}
                            title={`${reading.label}: ${formatIndicatorValue(reading)}. Rank ${reading.rank} of ${reading.peers} ${reading.level_name}s, ${reading.year}.`}
                          >
                            <span className="index-bar-track" aria-hidden="true">
                              <span style={{ width: `${Math.max(2, reading.percentile)}%` }} />
                            </span>
                            <span className="index-bar-value num">{formatIndicatorValue(reading, 'short')}</span>
                          </span>
                        )
                      })}
                    </button>
                  </li>
                )
              })}
            </ol>
            </div>
          )}
          {!!ranked.length && (
          <p className="index-footnote">
            Bars show each indicator's percentile among European regions at the same NUTS level: a full bar is the most
            pressured region in Europe. Hover a bar for the rank and year.{' '}
            <button type="button" className="link-button" onClick={onOpenAllRegions}>
              {total ? `See all ${total.toLocaleString()} ranked regions, areas and cities` : 'See every ranked region'}
            </button>
          </p>
          )}
        </section>

        <aside className="index-aside">
          <article className="index-card" id="method">
            <p className="eyebrow">Method</p>
            <h3>What goes into the score</h3>
            <ul className="index-method-list">
              {OBSERVATORY_INDICATORS.map((indicator) => (
                <li key={indicator.key}>
                  <strong>{indicator.short}</strong>
                  <span>{INDICATOR_COPY[indicator.key]}</span>
                </li>
              ))}
            </ul>
            <p className="index-card-note">
              Each indicator uses the finest region with data (NUTS 3, else NUTS 2) and is ranked among all European
              regions at that level for the same year. The score is the plain mean of the percentiles. It is relative,
              not a carrying-capacity threshold. Source: Eurostat.
            </p>
          </article>

          <article className="index-card index-card-context">
            <span className="context-tag">Not in the score</span>
            <h3>Context we show, but never score</h3>
            <p>
              Destination pages also show the live Pulse, Wikipedia and news attention, YouTube, Reddit and Bluesky
              activity, and Inside Airbnb listings. They help explain a season. {CONTEXT_RULE}
            </p>
          </article>

          <article className="index-card index-card-brief">
            <p className="eyebrow">Destination Pressure Brief</p>
            <h3>A citable brief for one destination</h3>
            <p>
              Score, indicators, peers and sources on a few pages, with a reuse licence for reports and grant
              applications.
            </p>
            <span className="index-card-status">In preparation</span>
          </article>
        </aside>
      </div>
    </div>
  )
}
