# W2.6.1C — Automated classification and review

The current governed shot text is inspected for narrowly explicit asset-specific
prominence, detailed fidelity, material interaction and continuity phrases.
Canonical names must be unique and linked to an upstream-current binding.
Positive full clauses such as "Observe the console", "Camera approaches the console",
"Secondary subject: console" and "Background asset: console" are recognised.
Arbitrary mentions, negated or compound clauses, ambiguous names and stale
bindings remain unresolved. This is a limited deterministic extractor, not
general natural-language understanding. No paid inference is invoked.

Capture exposes unresolved shot/asset pairs independently from the unconfirmed
episode-wide completeness. A review decision supplies explicit evidence, reviewer
and reason against a freshly recaptured snapshot. It cannot override conflicting
facts, change existing authority or persist anything. Review is an application
API, not a new operator UI. No completeness attestation has been introduced.

Real-world qualification can call ProductionCriticalityAdapter.capture with the
existing governed Shot and Asset Resolution services on the same project.
Review and capture are advisory only. The report script runs on a disposable
temporary copy rather than opening or writing the source project.
