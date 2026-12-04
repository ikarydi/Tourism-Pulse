# Design

## Landing mockups (`landing/`)
Standalone HTML, open in any browser. Exported from the design canvas (editable source lives there).

- `tourism-pulse.html`: landing page for the pressure observatory. The hero is a 40 s CSS loop: sources feed the deterministic pulse engine, one source fails its contract test (interval widens, state turns red), the source is restored (interval narrows), back to idle.
- `loop-terminal.html`: generic FUI terminal landing page, the reference for the motion grammar.

Placeholders in `[BRACKETS]` are deliberate: fill them only with sourced values. Copy follows CLAUDE.md (no accuracy claims, social signals as context only, outlooks append-only).

## Motion skill
`.claude/skills/fui-hud-motion-designer/SKILL.md`: motion-first rules (beat sheet, choreography, timing, easing, seamless loops) used to build these mockups.
