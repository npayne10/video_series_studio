# Production-Driven Proportional Quality Governance

Approved 2 December 2026. Permanent VSCS development and production principle.

VSCS must achieve sufficient cinematic quality and continuity at the lowest practical
production cost, preparation time and operator effort. Fidelity, reference completeness,
validation and correction effort must be proportional to audience-visible benefit.
Do not pursue engineering-grade geometry by default. Consider story importance, camera
focus, visibility, duration, recurrence, continuity risk, cost, automation and scale.

## W2.6.1 classification engine

A Hero: story-critical visual identity or primary subject with justified detailed fidelity.
B Featured: prominent subject or material interaction, continuity or fidelity requirement.
C Supporting: recognisable secondary visible asset.
D Background: explicit incidental visible asset.
E Contextual: explicit non-visible narrative context.
Unknown or contradictory evidence requires review, never automatic downgrade.

The pure engine accepts immutable asset-specific shot evidence with identity, provenance
and source revision. It does not infer visibility from bindings, camera size, duration,
or asset category. Scope aggregation preserves the highest evidenced class (A through E)
while exposing unresolved shots and incomplete coverage. Scope completeness defaults to
false. Fingerprints include policy version, source revisions, scope and evidence; they
are not signatures or approval tokens. Callers must establish source authority and
recompute with fresh evidence before using an assessment.

No CAP, MASTER, reference or readiness state is altered. No persistence, provider,
GPU or paid AI execution is introduced. Existing readiness gates remain unchanged.
The evidence adapter and real project integration must establish verified scope and
explicit asset usage before classifications can influence downstream workflows.
The engine is advisory even when evidence is complete.

W2.6.2 determines shot-driven minimum reference requirements; W2.6.3 introduces
governed cinematic acceptance without mislabeling viewpoints; W2.6.4 prioritises
corrections and retry limits; W2.6.5 integrates readiness and planning; W2.6.6 proves
end-to-end production. W2.5.3.7C.6 workstation refinement remains suspended unless
production evidence justifies it.
