# AP2-PROG-01 — Centralised Provider Execution Progress Monitoring

Owner implementation approval: 2026-12-17. No GPU generation, new provider
submission, task completion, or media approval is authorized by this change.

## Operator functionality

* **Tools → Settings → Production Renderer → ComfyUI feedback window →
  Automatically show live feedback.** Save to apply immediately, no restart
  required. This is an opt-in application setting, persisted in settings.yaml
  as workspace.comfyui_feedback_enabled, default OFF for existing users.
* **Tools → ComfyUI Live Feedback** opens one modeless, separate feedback
  window when enabled, including while the endpoint is idle. Active queue
  observations automatically show the window for newly detected prompt IDs.
  Closing hides it; it reopens for a newly detected job, not every polling
  cycle for the same job. Disable the setting to stop requests and hide it.
* Each distinct valid configured ComfyUI endpoint has its own tab: configured
  renderer, environment, VSCS_COMFYUI_URL and VSCS_H3_COMFYUI_ENDPOINT.
  Existing settings, provider credentials, and production scopes are not
  modified. H3, LTX, Qwen and other ComfyUI workflows on these endpoints
  share the display without needing changes to their provider adapters.
* The central monitor asynchronously reads GET /queue, GET /system_stats,
  GET /internal/logs/raw and GET /history/{prompt_id}. Queue and raw log
  buffer are refreshed at approximately one-second intervals, system stats
  at approximately two-second intervals, subject to response latency. No
  overlapping request for the same route; requests time out, and errors
  indicate unavailable/unknown observations rather than fabricated progress.
* The terminal pane displays actual bounded server log buffer (including
  provider model messages, sampling lines, errors and completion messages
  when present), not a synthetic transcript or separate local process STDOUT.
  ANSI control sequences are removed, text rendered literally, old content
  bounded and never saved by this monitor. The latest newly observed sampler
  line is shown as provider-reported step progress, not a whole-job percent.
  Server-provided step ETA may appear verbatim in the terminal pane. No
  invented step counts, overall percentage, or wall-clock ETA.
* Running/pending prompt IDs, queue-observed elapsed time, current endpoint
  GPU/VRAM and RAM are shown separately. Queue disappearance alone does not
  establish completion: check recent history records for terminal status;
  absent/unavailable history stays unconfirmed. Terminal state is not visual
  QC, task reconciliation, or media approval.
* H3 controlled qualification dialog independently shows an indeterminate
  activity indicator, observed phase and elapsed time even with feedback OFF.
  Actual phase callbacks cover authority revalidation, exclusive claim,
  provider execution/normalization, media verification, Generated Media
  registration and evidence finalization. Observer failures do not block or
  reauthorize a governed run. No change to prompt/model/resolution, claim,
  one-use phrase, submission, retry or approval checks.

## Provider API limits and confidentiality

ComfyUI's frontend terminal uses the internal log-buffer endpoint
(GitHub Comfy-Org/ComfyUI, api_server/routes/internal/internal_routes.py,
GET /internal/logs/raw). This is a frontend/internal route, not a guaranteed
stable public API, and the installed ComfyUI 0.48.0 endpoint must be verified
on Windows. If unavailable, retain queue/system monitoring and show a clear
terminal-unavailable message; the genuine ComfyUI console remains the fallback.
No new ComfyUI extension, dependency or server modification is required.

The buffer is server-wide and may include other jobs, filenames, paths or
sensitive provider log lines. It is opt-in, local display only; never send
logs to an AI provider. Polling is near-real-time rather than a lossless
terminal stream: very short jobs entirely between observations or rotated
buffer entries may be missed. Feedback updates while the Qt event loop
remains responsive, including the controlled H3 worker and other background
provider workflows. Legacy synchronous GUI routes may delay presentation;
their worker migration is a separate task if encountered. The monitor
does not subscribe to another client's scoped WebSocket, claim per-node
telemetry not emitted by the server, send stdin, intercept a user's shell,
or issue POST/PATCH /prompt, /interrupt, /free or any queue mutation.

## Qualification steps — no new generation

1. Exact-head GitHub CI, then local Windows Ruff, mypy and pytest.
2. Start the existing ComfyUI, with no queued job. Open Settings and enable
   the feedback window, Save. Go to Tools → ComfyUI Live Feedback.
3. Verify configured endpoint (H3 actual D:\ComfyUI installation uses
   http://127.0.0.1:8188), idle queue, actual GPU/RAM, refreshed terminal
   timestamp and retained real ComfyUI messages. It may show historical
   terminal output; it does not recover/approve historical jobs.
4. Close the window. Enable survives restarting VSCS. Disable in Settings,
   Save; window hides, menu action disabled and polling stops.
5. Re-enable if desired and leave active for the next separately authorized
   production workload; verify automatic display, fresh sampler lines,
   elapsed time and real terminal history. Do not submit a GPU job merely
   to test the optional monitor. An automated fake-local-provider test
   already exercises idle→running→completion→new job, logs unavailable,
   closure, disabled and GET-only behavior. Live auto-show/streaming on
   installed Windows ComfyUI remains to be verified during authorized work.

## Acceptance boundaries

AP2-EXEC-01 first live result: technical PASS, visual FAIL. Preserve its
Generated Media and launch claim. AP2-PROG-01 is operational feedback, not
a visual fidelity correction, render-capacity promotion or retry mechanism.
On 2026-12-19 the owner supplied Windows screenshot showing the real ComfyUI
0.48.0 endpoint at 127.0.0.1:8188, idle queue, NVIDIA RTX 5060 Ti/VRAM and RAM,
and actual historical terminal model/sampler/completion messages. Owner
confirmed disabling Settings closes the window and re-enabling restores
access, then authorized AP2-MOTION-01. Windows idle/manual/toggle qualification
PASS; automatic opening and fresh log updates during actual execution remain
explicitly deferred to the next separately authorized workload. No new GPU
job was submitted for this qualification. See [motion qualification](AP2_MOTION_01_Governed_Camera_Motion_and_Temporal_Consistency_Qualification.md).
