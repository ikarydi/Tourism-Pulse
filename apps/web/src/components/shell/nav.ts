export type View =
  | 'index'
  | 'dashboard'
  | 'explore'
  | 'outlook'
  | 'attention'
  | 'map'
  | 'observatory'
  | 'destinations'
  | 'detail'

export type NavGroup = 'index' | 'outlook' | 'context' | 'workspace'

// The sidebar reads top to bottom as the product: the Pressure Index first,
// then the seasonal outlook, then context signals that carry no weight in
// the index, then the analyst workspace.
export const NAV_GROUPS: { key: NavGroup; label: string; note?: string }[] = [
  { key: 'index', label: 'Pressure Index' },
  { key: 'outlook', label: 'Outlook' },
  { key: 'context', label: 'Context', note: 'Not part of the index' },
  { key: 'workspace', label: 'Workspace' },
]

export const NAV: { view: View; group: NavGroup; label: string; description: string; icon: string }[] = [
  {
    view: 'index',
    group: 'index',
    label: 'Pressure Index',
    description: 'How tourism pressure in each destination ranks against Europe, from official statistics.',
    icon: 'M12 3a9 9 0 1 0 9 9M12 12l6-6M12 7v5h5',
  },
  {
    view: 'map',
    group: 'index',
    label: 'Map',
    description: 'Tourism pressure across European regions, with live destination markers for context.',
    icon: 'M9 4 3 6v14l6-2 6 2 6-2V4l-6 2-6-2zM9 4v14M15 6v14',
  },
  {
    view: 'observatory',
    group: 'index',
    label: 'All regions',
    description: 'Every European region, area and city ranked on the same official indicators.',
    icon: 'M4 6h16M4 12h16M4 18h10',
  },
  {
    view: 'detail',
    group: 'index',
    label: 'Destination',
    description: 'Pressure, outlook and context for one place.',
    icon: 'M12 21s-7-6.2-7-11a7 7 0 1 1 14 0c0 4.8-7 11-7 11zM12 12.5a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5z',
  },
  {
    view: 'outlook',
    group: 'outlook',
    label: 'Seasonal outlook',
    description: 'Official nights forecast 12 months ahead, with ranges and a public track record.',
    icon: 'M3 17l6-6 4 4 8-8M15 7h6v6',
  },
  {
    view: 'destinations',
    group: 'context',
    label: 'Live Pulse',
    description: 'Experimental live composite per destination. Context only: it is not the Pressure Index.',
    icon: 'M3 12h4l3-8 4 16 3-8h4',
  },
  {
    view: 'attention',
    group: 'context',
    label: 'Attention',
    description: 'Who is reading about each place on Wikipedia, and what international news says. Context only.',
    icon: 'M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12zM12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z',
  },
  {
    view: 'dashboard',
    group: 'workspace',
    label: 'Dashboard',
    description: 'Your own charts, refreshed from the live API.',
    icon: 'M3 3h7v9H3zM14 3h7v5h-7zM14 12h7v9h-7zM3 16h7v5H3z',
  },
  {
    view: 'explore',
    group: 'workspace',
    label: 'Explore',
    description: 'Combine any stored data into a chart, or ask a question.',
    icon: 'M4 19V5M4 19h16M8 15l3-4 3 2 4-6',
  },
]
