import { NAV, NAV_GROUPS, type View } from './nav'
import { NavIcon } from './NavIcon'

export function Sidebar({
  view,
  detailEnabled,
  detailLabel,
  onNavigate,
  onOpenPalette,
}: {
  view: View
  detailEnabled: boolean
  detailLabel?: string
  onNavigate: (view: View) => void
  onOpenPalette: () => void
}) {
  return (
    <nav className="sidebar" aria-label="Main">
      <button type="button" className="sidebar-brand" onClick={() => onNavigate('index')}>
        <span className="brand-mark" aria-hidden="true">
          <svg viewBox="0 0 24 24" width="16" height="16">
            <path d="M3 17c3 0 3-6 6-6s3 6 6 6 3-10 6-10" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
          </svg>
        </span>
        <span className="sidebar-brand-text">
          <span className="sidebar-brand-name">Tourism Pulse</span>
          <span className="sidebar-brand-tag">Pressure observatory</span>
        </span>
      </button>

      <button type="button" className="sidebar-search" onClick={onOpenPalette}>
        <NavIcon path="M11 18a7 7 0 1 1 0-14 7 7 0 0 1 0 14zM20 20l-4-4" />
        <span>Find a place</span>
        <kbd>Ctrl K</kbd>
      </button>

      {NAV_GROUPS.map((group) => (
        <div key={group.key} className={`sidebar-group sidebar-group-${group.key}`}>
          <p className="sidebar-group-label">
            {group.label}
            {group.note && <span>{group.note}</span>}
          </p>
          <ul className="sidebar-nav">
            {NAV.filter((item) => item.group === group.key).map((item) => {
              const label = item.view === 'detail' && detailLabel ? detailLabel : item.label
              return (
                <li key={item.view}>
                  <button
                    type="button"
                    className={view === item.view ? 'active' : ''}
                    aria-current={view === item.view ? 'page' : undefined}
                    disabled={item.view === 'detail' && !detailEnabled}
                    onClick={() => onNavigate(item.view)}
                    title={label}
                  >
                    <NavIcon path={item.icon} />
                    <span>{label}</span>
                  </button>
                </li>
              )
            })}
          </ul>
        </div>
      ))}

      <p className="sidebar-foot">
        Scores use official statistics only. Context signals are shown, never scored.
      </p>
    </nav>
  )
}
