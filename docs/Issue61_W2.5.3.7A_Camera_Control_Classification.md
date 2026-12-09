# Issue #61 — W2.5.3.7A Camera-Control Capability Classification

## Verified workflow capability

The reviewed Qwen Image Edit 2511 multiple-angle workflow uses the
`CameraAngle` node to produce camera-related **text** for Qwen conditioning.
VSCS currently writes equivalent angle/LoRA guidance as a literal prompt
because its reviewed API graph has no prompt-concatenation node.

The compiled graph is classified as `prompt_guided_image_edit`, with
`geometric_transform=false`. A valid conditioning graph is **not** evidence
that the generated viewpoint satisfies a specified physical azimuth/elevation.

## Offline checks

Compilation fails closed unless:

- Camera preview and Qwen image inputs use the same locked MASTER loader.
- The requested horizontal/vertical settings are correctly recorded.
- The viewpoint prompt, including camera-specific tokens, reaches Qwen positive conditioning.
- Positive conditioning reaches the sampler through the reviewed route.
- The multiple-angle LoRA remains in the active model path.

Each proposed qualification job retains the capability classification and
the requested horizontal/vertical angles and zoom. No files are staged and no
GPU job is authorized by capability classification alone.

## Production governance

- Fast (4-step) versus Detailed (40-step) sampling is a rendering choice,
  not a geometric camera mode.
- Cardinal views remain Candidates until current SIEE viewpoint evidence and
  independent human review pass. Rear/side geometry requires independent evidence.
- A true deterministic elevation requires separately verified geometry and a
  real camera transform. The present single-image Qwen workflow cannot claim this.
- Provider execution remains separately authorized, one qualification at a time.
