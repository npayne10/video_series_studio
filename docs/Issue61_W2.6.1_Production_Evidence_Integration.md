# W2.6.1 — Governed production evidence adapter

ProductionCriticalityAdapter uses current governed Shot, Scene, Episode, Story and
binding readers plus the legacy Shot reader. It checks exact identity, current
upstream hashes and approved/locked Story state. It reuses is_scope_exempt for
reviewed nonvisual bindings; the default visible scope alone is not evidence.
Ready physical bindings establish intended visibility but not prominence.
Legacy subject bindings are retained for reconciliation, not automatically treated
as current governed prominence. No title matching, provider inference, CAP
projection or reference changes occur.

The current contracts do not attest exhaustive asset coverage or explicit
per-asset prominence. Consequently scope_complete is false and physical assets
without further evidence remain unresolved. This is a conservative integration
increment, not complete automated classification of the production. Review and
real-world qualification remain outstanding.

Capture reads twice and assert_fresh recaptures the evidence. The snapshot is
advisory and not a production approval token. No new UI or persistence.
