// Display metadata for lifecycle events and commitment levels, shared by the
// heatmap, the legend and the lifecycle panel so they always agree.

import type { Commitment, EventKind } from './api'

export const EVENT_META: Record<EventKind, { glyph: string; label: string; help: string }> = {
  introduced: { glyph: '●', label: 'Introduced', help: 'First version where the idea is stated' },
  returned: { glyph: '↺', label: 'Came back', help: 'Stated again after being missing' },
  removed: { glyph: '✕', label: 'Removed', help: 'Was stated in the previous version, now nothing matches' },
  excluded: { glyph: '⊘', label: 'Ruled out', help: 'Still mentioned, but now as out of scope / not happening' },
  softened: { glyph: '↓', label: 'Softened', help: 'Commitment got weaker (must → should → maybe)' },
  firmed: { glyph: '↑', label: 'Firmed up', help: 'Commitment got stronger (maybe → should → must)' },
  moved: { glyph: '⇄', label: 'Moved', help: 'Same wording, different section' },
  reworded: { glyph: '✎', label: 'Reworded', help: 'Still there, but most of the words changed' },
  edited: { glyph: '·', label: 'Edited', help: 'Small wording change' },
  steady: { glyph: '', label: 'Unchanged', help: 'Same as the previous version' },
  absent: { glyph: '', label: 'Not stated', help: 'Nothing in this version clears the relevance bar' },
}

export const COMMITMENT_META: Record<Commitment, { label: string; className: string }> = {
  must: { label: 'must', className: 'c-must' },
  should: { label: 'should', className: 'c-should' },
  stated: { label: 'stated', className: 'c-stated' },
  maybe: { label: 'maybe', className: 'c-maybe' },
  excluded: { label: 'out of scope', className: 'c-excluded' },
}

/** Events worth listing in the lifecycle panel (steady/absent are implied). */
export const NOTABLE: EventKind[] = [
  'introduced', 'returned', 'removed', 'excluded', 'softened', 'firmed', 'moved', 'reworded', 'edited',
]
