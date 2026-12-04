import { useEffect, useState } from 'react'
import { getPlaceDemographics } from '../api/demographics'
import { getPlaceObservatory } from '../api/observatory'
import { getPlaceContent } from '../api/content'
import { getPlaceAnomaly, getPlaceHistory, getPlacePulse, getPlaceTrend } from '../api/pulse'
import { getPlaceSignals, type Signal } from '../api/signals'
import { ContentFeed } from '../components/ContentFeed'
import { ContextSection } from '../components/context/ContextNote'
import { DemographicsCard } from '../components/DemographicsCard'
import { EconomicCard } from '../components/EconomicCard'
import { EvidencePanel } from '../components/EvidencePanel'
import { HistoryChart } from '../components/HistoryChart'
import { LineageDrawer } from '../components/LineageDrawer'
import { NarrativePanel } from '../components/NarrativePanel'
import { ObservatoryCard } from '../components/ObservatoryCard'
import { RiskBanner } from '../components/RiskBanner'
import { PulseHero } from '../features/pulse/PulseHero'
import type { ContentItem } from '../types/content'
import type { PlaceDemographics } from '../types/demographics'
import type { Observatory } from '../types/observatory'
import type { Place } from '../types/place'
import type { DimensionKey, Pulse, PulseAnomaly, PulseSnapshot, PulseTrend } from '../types/pulse'
import { AttentionPanel } from '../components/AttentionPanel'
import { InboundEconomyPanel } from '../components/InboundEconomyPanel'
import { ForecastCard } from '../components/ForecastCard'
import { PlaceContext } from '../components/PlaceContext'
import { PlaceStatistics } from '../components/PlaceStatistics'
import { isCurated } from '../lib/places'
import type { Catalog } from '../types/explore'
import type { ExploreDraft } from './ExplorePage'
import { RegionDetail } from './RegionDetail'
import './DetailPage.css'

type State = {
  pulse: Pulse | null
  history: PulseSnapshot[]
  trend: PulseTrend | null
  anomaly: PulseAnomaly | null
  signals: Signal[]
  demographics: PlaceDemographics[]
  content: ContentItem[]
  observatory: Observatory | null
}

const EMPTY_STATE: State = {
  pulse: null,
  history: [],
  trend: null,
  anomaly: null,
  signals: [],
  demographics: [],
  content: [],
  observatory: null,
}

type DetailProps = {
  place: Place
  places: Place[]
  catalog: Catalog | null
  onOpenExplore: (draft: ExploreDraft) => void
  onSelectPlace: (placeId: number) => void
  onOpenOutlook?: () => void
}

/** Curated places get the Pulse page; EU regions, areas and cities the statistics page. */
export function DetailPage(props: DetailProps) {
  return isCurated(props.place) ? <CuratedDetail {...props} /> : <RegionDetail {...props} />
}

function CuratedDetail({ place, places, catalog, onOpenExplore, onSelectPlace, onOpenOutlook }: DetailProps) {
  const [state, setState] = useState<State>(EMPTY_STATE)
  const [loading, setLoading] = useState(true)
  const [contextLoading, setContextLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [selectedDimension, setSelectedDimension] = useState<DimensionKey | null>(null)
  const [inspectedSignalId, setInspectedSignalId] = useState<number | null>(null)

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    setContextLoading(true)
    setError(null)
    setState(EMPTY_STATE)
    setSelectedDimension(null)

    const settled = <T,>(result: PromiseSettledResult<T>, fallback: T): T =>
      result.status === 'fulfilled' ? result.value : fallback

    // Official statistics first: the Pressure Index is cheap to read and should
    // not wait for the live Pulse, which can take seconds (narrative included).
    async function loadOfficial() {
      const [signalsResult, demographicsResult, observatoryResult] = await Promise.allSettled([
        getPlaceSignals(place.id),
        getPlaceDemographics(place.id),
        getPlaceObservatory(place.id),
      ])
      if (cancelled) return
      setState((current) => ({
        ...current,
        signals: settled(signalsResult, []),
        demographics: settled(demographicsResult, []),
        observatory: settled(observatoryResult, null),
      }))
      setLoading(false)
    }

    async function loadContext() {
      const [pulseResult, historyResult, trendResult, anomalyResult, contentResult] = await Promise.allSettled([
        getPlacePulse(place.id),
        getPlaceHistory(place.id),
        getPlaceTrend(place.id),
        getPlaceAnomaly(place.id),
        getPlaceContent(place.id),
      ])
      if (cancelled) return

      if (pulseResult.status === 'rejected') {
        const reason = pulseResult.reason
        const message = reason instanceof Error ? reason.message : 'Unable to load pulse data.'
        // "No signals" is an expected empty state (a place with nothing
        // recorded yet), not a failure worth an error panel. A real failure
        // only affects the context section: the index still renders.
        if (!message.includes('No signals')) setError(message)
      }

      setState((current) => ({
        ...current,
        pulse: settled(pulseResult, null),
        history: settled(historyResult, []),
        trend: settled(trendResult, null),
        anomaly: settled(anomalyResult, null),
        content: settled(contentResult, []),
      }))
      setContextLoading(false)
    }

    void loadOfficial()
    void loadContext()
    return () => {
      cancelled = true
    }
  }, [place.id])

  const { pulse, history, trend, anomaly, signals, demographics, content, observatory } = state
  const visitorPressureSignal = signals.find((signal) => signal.signal_type === 'visitor_pressure')
  const turnoverSignal = signals.find((signal) => signal.signal_type === 'tourism_turnover_growth')

  if (loading) {
    return (
      <div className="state-panel loading-panel">
        <span className="spinner" />
        Loading official statistics...
      </div>
    )
  }

  // The page leads with the Pressure Index and the outlook. Everything after
  // that is context: shown to help explain a season, never scored.
  const officialBlocks = (
    <>
      <ObservatoryCard observatory={observatory} placeName={place.name} />
      <ForecastCard placeId={place.id} onOpenOutlook={onOpenOutlook} />
      <div className="detail-grid detail-grid-even">
        <DemographicsCard demographics={demographics} visitorPressureSignal={visitorPressureSignal} />
        <EconomicCard
          turnoverSignal={turnoverSignal}
          relatedArticles={pulse?.evidence?.economic?.related_articles ?? []}
        />
      </div>
      <InboundEconomyPanel placeId={place.id} />
      <PlaceStatistics place={place} catalog={catalog} onOpenExplore={onOpenExplore} />
      <PlaceContext place={place} places={places} onSelectPlace={onSelectPlace} />
    </>
  )

  if (!pulse) {
    return (
      <div className="detail-page">
        {officialBlocks}
        <ContextSection title={`Live signals around ${place.name}`}>
          {contextLoading ? (
            <div className="state-panel loading-panel">
              <span className="spinner" />
              Calculating the live Pulse...
            </div>
          ) : error ? (
            <div className="state-panel error">
              <strong>Live Pulse unavailable</strong>
              <span>{error}</span>
            </div>
          ) : (
            <div className="state-panel">
              <strong>No live Pulse yet</strong>
              <span>{place.name} does not have enough live signals to calculate one.</span>
            </div>
          )}
          <AttentionPanel placeId={place.id} compact />
        </ContextSection>
      </div>
    )
  }

  const activeDimension = selectedDimension ?? 'demand'
  const activeEvidence = pulse.evidence?.[activeDimension]

  return (
    <div className="detail-page">
      {officialBlocks}

      <ContextSection
        title={`Live signals around ${place.name}`}
        description={
          <>
            The live Pulse combines news, events, weather, flights and online attention into an experimental daily
            reading. It is not the Pressure Index and has no published track record. Social media signals carry no
            weight in either score until Gate 4 is scored, around March 2028.
          </>
        }
      >
        <RiskBanner riskValue={pulse.dimensions.risk} evidence={pulse.evidence?.risk} />

        <PulseHero
          place={place}
          pulse={pulse}
          trend={trend}
          selectedDimension={selectedDimension}
          onSelectDimension={setSelectedDimension}
        />

        <div className="detail-grid">
          <NarrativePanel
            narrative={pulse.narrative}
            headline={pulse.interpretation.headline}
            strengths={pulse.interpretation.strengths}
            weaknesses={pulse.interpretation.weaknesses}
          />
          <EvidencePanel
            dimension={activeDimension}
            evidence={activeEvidence}
            onInspectSignal={setInspectedSignalId}
          />
        </div>

        <AttentionPanel placeId={place.id} compact />

        <section className="section-block">
          <div className="section-title">
            <div>
              <p className="eyebrow">Coverage</p>
              <h2>News and video</h2>
            </div>
            <span>{content.length} items</span>
          </div>
          <div className="card content-feed-card">
            <ContentFeed items={content} />
          </div>
        </section>

        <section className="section-block">
          <div className="section-title">
            <div>
              <p className="eyebrow">Over time</p>
              <h2>Live Pulse history</h2>
            </div>
          </div>
          <div className="card history-card">
            <HistoryChart history={history} />
          </div>
        </section>

        {anomaly?.detected && (
          <section className="section-block">
            <div className="card anomaly-card">
              <p className="eyebrow">Anomaly in the live Pulse</p>
              <strong>{anomaly.message}</strong>
              <span>Severity: {anomaly.severity}</span>
            </div>
          </section>
        )}
      </ContextSection>

      {inspectedSignalId !== null && (
        <LineageDrawer
          placeId={place.id}
          signalId={inspectedSignalId}
          onClose={() => setInspectedSignalId(null)}
        />
      )}
    </div>
  )
}
