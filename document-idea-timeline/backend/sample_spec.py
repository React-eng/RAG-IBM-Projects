"""
Sample data: eight saved versions of a product spec for "Trailhead", a
fictional hiking app, plus five ideas to track through them.

The versions are written to show each kind of change the analyzer labels:

  offline maps       must → reworded → should → nice-to-have → out of scope → gone
  location sharing   appears as "should", firms up to "must", moves to a new section
  account deletion   steady, then edited (a 30-day window is added)
  premium plan       appears as "may", becomes "will"
  screen readers     dropped in v4 by accident, comes back in v7
"""

V1 = """# Trailhead: product spec

## Goal
Help casual hikers find a good trail nearby and get home safely.

## Maps
- The app must work fully offline: trail maps download before the hike so navigation works with no signal.
- Show elevation profile and distance for every trail.

## Accounts
- Sign in with email or Apple ID.

## Accessibility
- Every screen must work with VoiceOver and TalkBack screen readers.

## Business
- Free at launch, no ads.
"""

V2 = V1.replace(
    "- Sign in with email or Apple ID.",
    "- Sign in with email or Apple ID.\n- Users must be able to delete their account and all their data from settings.",
)

V3 = V2.replace(
    "- The app must work fully offline: trail maps download before the hike so navigation works with no signal.",
    "- Trail maps must be downloadable for offline use, since most trailheads have no cell coverage.",
).replace(
    "## Accounts",
    "## Social\n- Hikers should be able to share their live location with a friend during a hike.\n\n## Accounts",
)

V4 = V3.replace(
    "- Trail maps must be downloadable for offline use, since most trailheads have no cell coverage.",
    "- The app should cache trail maps for offline use where possible.",
).replace(
    # accidental loss: the accessibility section is deleted in a restructure
    "## Accessibility\n- Every screen must work with VoiceOver and TalkBack screen readers.\n\n",
    "",
).replace(
    "- Free at launch, no ads.",
    "- Free at launch, no ads.\n- A premium subscription with route planning may be offered later.",
)

V5 = V4.replace(
    "- The app should cache trail maps for offline use where possible.",
    "- Offline trail maps are a nice-to-have if time allows.",
).replace(
    "- Hikers should be able to share their live location with a friend during a hike.",
    "- Hikers must be able to share their live location with a friend during a hike.",
)

V6 = V5.replace(
    "- Offline trail maps are a nice-to-have if time allows.",
    "- Offline trail maps are out of scope for launch.",
).replace(
    # location sharing moves from Social to a new Safety section
    "## Social\n- Hikers must be able to share their live location with a friend during a hike.\n\n",
    "",
).replace(
    "## Accounts",
    "## Safety\n- Hikers must be able to share their live location with a friend during a hike.\n"
    "- Send an alert if a hiker is overdue by more than an hour.\n\n## Accounts",
).replace(
    "- Users must be able to delete their account and all their data from settings.",
    "- Users must be able to delete their account and all their data from settings; data is erased within 30 days.",
).replace(
    "- A premium subscription with route planning may be offered later.",
    "- A premium subscription with route planning will launch at $4.99 per month.",
)

V7 = V6.replace(
    "- Offline trail maps are out of scope for launch.\n",
    "",
).replace(
    "## Business",
    "## Accessibility\n- All screens must support VoiceOver and TalkBack, with large tap targets.\n\n## Business",
)

V8 = V7.replace(
    "- Show elevation profile and distance for every trail.",
    "- Show elevation profile, distance and estimated time for every trail.",
)

SAMPLE_VERSIONS = [
    {"id": "v1", "label": "v1", "date": "2026-09-02", "note": "First draft", "text": V1},
    {"id": "v2", "label": "v2", "date": "2026-09-16", "note": "Privacy review: add account deletion", "text": V2},
    {"id": "v3", "label": "v3", "date": "2026-10-01", "note": "Maps wording, add social", "text": V3},
    {"id": "v4", "label": "v4", "date": "2026-10-14", "note": "Restructure; premium idea", "text": V4},
    {"id": "v5", "label": "v5", "date": "2026-10-28", "note": "Scope cut after estimate", "text": V5},
    {"id": "v6", "label": "v6", "date": "2026-11-11", "note": "New Safety section; pricing", "text": V6},
    {"id": "v7", "label": "v7", "date": "2026-11-25", "note": "Accessibility audit", "text": V7},
    {"id": "v8", "label": "v8", "date": "2026-12-09", "note": "Polish", "text": V8},
]

SAMPLE_IDEAS = [
    {"id": "i1", "text": "offline trail maps without signal"},
    {"id": "i2", "text": "share live location with a friend"},
    {"id": "i3", "text": "delete account and personal data"},
    {"id": "i4", "text": "premium subscription plan"},
    {"id": "i5", "text": "screen reader support (VoiceOver, TalkBack)"},
]
