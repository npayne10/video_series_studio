# AP2-RES-01 — Governed Resolution Qualification

Owner implementation approval: 2026-12-16, following formal AP2-TASK-01
acceptance. This package qualifies the offline spatial contract, not actual
MiniMax H3 generation or GPU fit. Preserve current governed Shot authority.

## Evidence and diagnosis

- Instrument Inspection: approved 1280x720, 16:9 ReferencePlan and opening
  frame, 360 editorial frames at 24 fps, 362 native frames on the H3 temporal
  grid. Do not modify the opening candidate, canonical assets, Shot or timing.
- Repository Ref2VA API baseline: ResolutionSelector node 115, "16:9
  (Widescreen)", 0.20 MP, multiple 32. Node 136 takes width and height from
  outputs 0 and 1; latent goes into sampler, VAE decode, CreateVideo and
  SaveVideo. Node 144 consumes the unchanged guide at frame zero.
- Documented prior observations: 608x352 at 0.20 MP, 800x448 at 0.35 MP
  (see [Q3.1 reference conditioning](PHASE_Q3_1_H3_REFERENCE_CONDITIONING.md)
  and [H3 resolution benchmark](H3_RESOLUTION_QUALITY_TIME_BENCHMARK.md)).
  Historical 0.20 MP short test measured 15,700 MiB peak sampled usage; that
  does NOT qualify a 362-frame native render on the RTX 5060 Ti 16 GB.
- The previous temporal-only normalizer retained native spatial size. The
  assembled output could be accepted for its frame count without verifying
  the governed target dimensions. Fix the spatial contract without raising
  the native pixel budget or silently changing an approved composition.

## Bounded policy: h3-baseline-020mp-fit-pad-v1

For the existing observed 608x352 canvas and explicit even 16:9 output,
bind an independent resolution plan to each execution span and its
fingerprint. Do not infer another native canvas from requested megapixels:
reject altered selector settings or width/height/decode/save wiring. Historical
observations predict, but do not prove, actual output from the installed runtime.

For 1280x720 normalize to a 1244x720 raster (aspect-preserving fit to within
integer/chroma rounding), with 18 pixel symmetric black side pads. This is
intentionally visible and disclosed, not a hidden crop or stretch. A small
integer rounding error is unavoidable for square-pixel 4:2:0. No generated
pixels are discarded, no invented surroundings, no claim of native 720p
detail. Other native profiles/aspect ratios require a separate qualification;
quality optimization and a native exact-16:9 profile are not silently selected.
The user's approved opening/guide and canonical reference bytes remain unchanged.
Provider-internal guide fitting and visual/temporal fidelity require later
explicitly authorized visual qualification; CPU fitting cannot prove them.

Before normalization ffprobe verifies expected native width, height, pixel
aspect (square or unspecified/default square), display rotation, and exact
native frame count. Preserve the leading governed frames and use Lanczos scale,
centered pad, setsar=1, then independently verify final raster size and frame
count. Verify normalized and assembled geometry before manifest persistence;
current monolithic recovery also rejects a mismatched raster. Historical
evidence-only recovery remains distinct. Metadata records expected spatial
policy in the span, job and preflight and verified final dimensions in the
orchestration manifest. No automatic media approval or generation submission.

## Offline regression

Use genuine synthetic CPU-only FFmpeg media (not model-generated video) to
validate actual native 608x352 -> 1280x720, exact leading frame count,
source checksum preservation, both black side margins and intact red/blue
content. Reject unexpected native dimensions or non-square pixel aspect;
reject changed selector settings and latent/decode/save links before staging.
Preserve existing H3 temporal/reference/supersession regression coverage.

## Windows qualification (no provider execution)

After exact-head CI and local regression, reopen the existing Instrument
Inspection Production Tasks. No UPD, Planning, ReferencePlan, or task
recompilation is needed. Select the Current READY replacement and click
Verify H3 Readiness (No Generation). Expect one span, expected native 608x352,
governed 1280x720, fit 1244x720, 18px side padding each, and native size
unverified (no video generated). Confirm historical task still Historical.

The local synthetic FFmpeg tests require ffmpeg/ffprobe on PATH and run without
ComfyUI. Verify these tests actually execute, not skip. The resolution selector
specification is pinned to historical observed baseline data. Inspect installed
selector source read-only if the installation changed since earlier evidence;
if its mapping cannot be verified or differs from the expected 608x352, stop
before live approval. AP2-HW (centralized hardware observation and current
provider-specific preflight) remains a separate gate. Only after these offline
checks and explicit owner acceptance may the operator consider a separately
authorized bounded native GPU test. No video generation is authorized here.

## Owner acceptance

2026-12-16 — Owner formally accepted AP2-RES-01 after Windows UI confirmed
one governed span, expected native 608x352, governed output 1280x720,
1244x720 fit, 18px each side and no provider submission. This acceptance
does not promote actual runtime dimensions or GPU-fit evidence. Owner
authorized AP2-HW implementation as the independent next package.
