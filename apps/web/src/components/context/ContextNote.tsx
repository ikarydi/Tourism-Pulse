import type { ReactNode } from 'react'

// One sentence used wherever context signals appear, so the rule reads the
// same on every page.
export const CONTEXT_RULE =
  'Context only. These signals carry no weight in the Pressure Index until a pre-registered test (Gate 4) is scored, around March 2028.'

/** Inline banner at the top of a context-only page. */
export function ContextNote({ children }: { children?: ReactNode }) {
  return (
    <div className="context-note" role="note">
      <span className="context-tag">Context</span>
      <span>
        <strong>Not part of the Pressure Index.</strong> {children ?? CONTEXT_RULE}
      </span>
    </div>
  )
}

/** A dashed, violet-tinted block that groups every context signal on a page. */
export function ContextSection({
  title,
  description,
  children,
}: {
  title: string
  description?: ReactNode
  children: ReactNode
}) {
  return (
    <section className="context-section" aria-label={title}>
      <header className="context-section-head">
        <div>
          <p className="eyebrow">Context signals</p>
          <h2>{title}</h2>
          <p>{description ?? CONTEXT_RULE}</p>
        </div>
        <span className="context-tag">Not in the index</span>
      </header>
      {children}
    </section>
  )
}
