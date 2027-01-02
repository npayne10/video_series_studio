"""Bounded 24 fps orbital tracking for a reviewed two-span formation."""

from __future__ import annotations

import hashlib
import json
import subprocess
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

from vscs.application.cinematic_reveal import formation_end, reviewed_reveal_plan

from .h3_adaptive_tracking import offset_at, projected_offset
from .h3_resolution import H3ResolutionPlan
from .h3_tracking_guides import Box

LEGACY = "orbital-join-v1"
POLICY = "orbital-join-v2"


def direction(c: Any) -> int:
    authority = getattr(c, "production_authority", None) or {}
    camera = authority.get("camera") or {}
    if (
        not isinstance(camera, dict)
        or camera.get("movement") != "track"
        or camera.get("camera_height_frame") != "ship_relative"
    ):
        return 0
    plan = reviewed_reveal_plan(getattr(c, "timed_asset_presence", None))
    if not plan or not any(formation_end(row) is not None for row in plan.presences):
        return 0
    if (c.width, c.height, c.frame_count, c.frames_per_second) != (1280, 720, 360, 24):
        return 0
    d = camera.get("screen_direction")
    if d in (None, "", "preserve_previous"):
        d = (authority.get("continuity") or {}).get("screen_direction")
    return {"right_to_left": -1, "left_to_right": 1}.get(str(d), 0)


def checksum(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def current(project: Path, c: Any) -> Path:
    token = hashlib.sha256(c.task_id.encode()).hexdigest()[:24]
    base = project / ".vscs" / "h3_introduction" / token
    root = base
    visited = set()
    while True:
        if root in visited:
            raise ValueError("Circular spatial attempt history")
        visited.add(root)
        if root.resolve() != root or not root.is_relative_to(project):
            raise ValueError("Unsafe H3 attempt directory")
        record = root / "rejected.json"
        if not record.exists():
            return root
        prior = json.loads(record.read_text(encoding="utf8"))
        if (
            prior.get("task") != c.task_id
            or prior.get("package") != c.package_fingerprint
            or not prior.get("reviewer")
            or prior.get("verified") != checksum(root / "verified.json")
        ):
            raise ValueError("H3 rejection history changed. Inspect prior evidence.")
        root = base / ("retry-" + checksum(record)[:24])


def reject(root: Path, c: Any, actor: str, reason: str) -> None:
    if not actor.strip() or not reason.strip():
        raise ValueError("Provide a reviewer and rejection reason")
    verified = checksum(root / "verified.json")
    with (root / "rejected.json").open("x", encoding="utf8") as f:
        json.dump(
            {
                "task": c.task_id,
                "package": c.package_fingerprint,
                "reviewer": actor.strip(),
                "reason": reason.strip(),
                "verified": verified,
                "at": datetime.now(UTC).isoformat(),
            },
            f,
        )


def attempt(project: Path, c: Any) -> str | None:
    sign = direction(c)
    if not sign:
        return None
    root = current(project, c)
    identity = f"{POLICY}/{sign}/{root.name}"
    claim = root / "launch.json"
    if claim.exists():
        saved = json.loads(claim.read_text(encoding="utf8")).get("spatial")
        if saved is None and not root.name.startswith("retry-"):
            return None  # Preserve the exact pre-upgrade job for review and rejection.
        if saved == f"{LEGACY}/{sign}/{root.name}":
            return str(saved)
        if saved != identity:
            raise ValueError("Spatial launch identity changed")
    return identity


def native(image: Image.Image) -> Image.Image:
    plan = H3ResolutionPlan(1280, 720)
    if image.size != (1280, 720):
        raise ValueError("Expected the governed 1280 by 720 guide")
    return (
        image.convert("RGB")
        .crop((plan.pad_left, 0, 1280 - plan.pad_left, 720))
        .resize((608, 352), Image.Resampling.LANCZOS)
    )


def boxes(image: Image.Image, sign: int) -> tuple[Box, Box]:
    """Separate connected silhouettes even when the bow projects below the disc."""
    view = ImageOps.mirror(image) if sign < 0 else image
    mask = (
        view.convert("L")
        .point([0] * 28 + [255] * 228)
        .filter(ImageFilter.MinFilter(5))
        .resize((152, 88), Image.Resampling.NEAREST)
    )
    objects: list[Box] = []
    for _ in range(128):
        if not mask.getbbox():
            break
        index = mask.tobytes().index(255)
        ImageDraw.floodfill(mask, (index % 152, index // 152), 120)
        box = mask.point([255 if v == 120 else 0 for v in range(256)]).getbbox()
        if box and box[2] - box[0] >= 9:
            objects.append(box)
        mask = mask.point([0] * 255 + [255])
        if len(objects) > 8:
            raise ValueError("Ambiguous orbital composition")
    else:
        raise ValueError("Too many bright regions for orbital screening")
    objects.sort(key=lambda b: b[0] - b[2])
    # Allow only a narrow, aligned stern fragment one sample behind the hull.
    # Never join the planet, a detached ship or a fragment ahead of the bow.
    if len(objects) == 3:
        hull, disc, stern = objects
        if (
            0 <= hull[0] - stern[2] <= 1
            and stern[2] - stern[0] <= min(16, (hull[2] - hull[0]) // 4)
            and hull[1] - 2 <= stern[1] < hull[3]
            and hull[1] < stern[3] <= hull[3] + 3
            and min(stern[3], hull[3]) - max(stern[1], hull[1]) >= 5
        ):
            # Require visible connections in the native image, before erosion.
            bridge = view.convert("L").crop(
                (
                    4 * stern[2] - 4,
                    4 * max(stern[1], hull[1]),
                    4 * hull[0] + 4,
                    4 * min(stern[3], hull[3]),
                )
            )
            if (
                sum(
                    min(bridge.crop((0, y, bridge.width, y + 1)).tobytes()) >= 28
                    for y in range(bridge.height)
                )
                < 3
            ):
                raise ValueError("Detached stern region. Check for an additional subject.")
            objects = [(stern[0], min(hull[1], stern[1]), hull[2], max(hull[3], stern[3])), disc]
    if len(objects) != 2:
        raise ValueError("Cannot separate the carrier and planet. Check overlap or cropping.")
    ship, planet = objects
    w, h = planet[2] - planet[0], planet[3] - planet[1]
    if not (
        ship[2] - ship[0] >= 45
        and ship[2] - ship[0] > 2 * (ship[3] - ship[1])
        and 9 <= w <= 46
        and 0.7 * h <= w <= 1.3 * h
        and planet[0] + planet[2] > 2 * ship[2]
        and ship[2] <= 126
        and min(ship[0], ship[1], planet[1], 152 - planet[2], 88 - planet[3], 88 - ship[3]) >= 1
    ):
        raise ValueError("Planet must remain ahead and fully framed with space beyond the bow.")
    return ship, planet


def compare(reference: tuple[Box, Box], observed: tuple[Box, Box]) -> None:
    for label, a, b, tolerance in zip(
        ("Carrier", "Planet"), reference, observed, (0.10, 0.18), strict=True
    ):
        if abs((b[2] - b[0]) / (a[2] - a[0]) - 1) > tolerance:
            raise ValueError(f"{label} apparent width drift")
        if max(abs(a[i] + a[i + 2] - b[i] - b[i + 2]) for i in (0, 1)) > 16:
            raise ValueError(f"{label} position drift")


def screen(path: Path, guide: Path, sign: int, count: int) -> str:
    with Image.open(guide) as im:
        expected = boxes(native(im), sign)
    frames = sorted({*range(0, count, 12), count - 1})
    select = "+".join(f"eq(n\\,{f})" for f in frames)
    result = subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-i",
            str(path),
            "-vf",
            f"select={select},crop=1244:720:18:0,scale=608:352:flags=lanczos",
            "-vsync",
            "0",
            "-pix_fmt",
            "rgb24",
            "-f",
            "rawvideo",
            "-",
        ],
        capture_output=True,
        timeout=90,
    )
    size = 608 * 352 * 3
    if result.returncode or len(result.stdout) != len(frames) * size:
        raise ValueError("Cannot decode spatial checkpoints")
    for i, frame in enumerate(frames):
        image = Image.frombytes("RGB", (608, 352), result.stdout[i * size : (i + 1) * size])
        try:
            compare(expected, boxes(image, sign))
        except ValueError as exc:
            raise ValueError(f"Spatial review failed at local frame {frame}. {exc}") from exc
    return f"{len(frames)} spatial checkpoints passed. Inspect motion and formation clearance."


def _track(view: Image.Image, hull: Box, travel: int) -> tuple[Image.Image, int]:
    """Isolate a bright carrier on black space. Check every swept pixel before moving."""
    left, top, right, bottom = (v * 4 for v in hull)
    light = view.convert("L").point([0] * 10 + [255] * 246).filter(ImageFilter.MedianFilter(3))
    # Recover the connected silhouette at native scale, before detector erosion.
    region = (left + 8, top, right - 8, bottom)
    core = light.crop(region)
    seed = core.tobytes().find(255)
    if seed < 0:
        raise ValueError("Cannot isolate carrier for tracking")
    marked = light.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.MinFilter(5))
    ImageDraw.floodfill(marked, (region[0] + seed % core.width, top + seed // core.width), 120)
    moving = marked.point([255 if i == 120 else 0 for i in range(256)])
    bounds = moving.getbbox()
    if not bounds or any(
        abs(a - b) > pad
        for a, b, pad in zip(bounds, (left, top, right, bottom), (32, 18, 10, 18), strict=True)
    ):
        raise ValueError("Carrier mask is incomplete or touches another subject")
    # Fill internal shadows without extending the bow into the planet.
    for y in range(bounds[1], bounds[3]):
        row = moving.crop((0, y, view.width, y + 1)).getbbox()
        if row:
            moving.paste(255, (row[0], y, row[2], y + 1))
    moving = moving.filter(ImageFilter.MaxFilter(5))
    protected = ImageChops.subtract(light, moving).filter(ImageFilter.MaxFilter(9))
    for dx in range(1, travel + 1):
        shifted = Image.new("L", view.size)
        shifted.paste(moving, (dx, 0))
        if bounds[2] + dx + 2 >= view.width or ImageChops.multiply(shifted, protected).getbbox():
            travel = dx - 1
            break
    if travel < 2:
        raise ValueError("Insufficient carrier travel. Check formation and planet clearance.")
    return moving, travel


def anchors(execution: Any, source: Path) -> list[tuple[int, bytes]]:
    policy, raw_sign, _ = execution.spatial_attempt.split("/")
    sign = int(raw_sign)
    start = execution.global_start_frame
    last = execution.governed_frame_count - 1
    if (
        policy not in (LEGACY, POLICY)
        or start < 0
        or last < 2
        or start + last > 359
        or sign not in (-1, 1)
        or checksum(source) != execution.guide_image_sha256
    ):
        raise ValueError("Invalid spatial guide authority")
    with Image.open(source) as im:
        origin = native(im)
    expected = boxes(origin, sign)
    view = origin if sign == 1 else ImageOps.mirror(origin)
    moving = None
    if policy == POLICY:
        # Use the same shot clock across spans. Limit movement to available room.
        budget = projected_offset(start + last, 24) - projected_offset(start, 24)
        moving, safe = _track(view, expected[0], round(budget))
        base = view.copy()
        base.paste((0, 0, 0), mask=moving)
    result = []
    for frame in sorted({min(12, last), *range(48, last, 48), last}):
        if moving is None:
            dx = sign * (offset_at(start + frame, 16) - offset_at(start, 16))
            projected = Image.new("RGB", origin.size)
            projected.paste(origin, (dx, 0))
        else:
            dx = round(
                (projected_offset(start + frame, 24) - projected_offset(start, 24)) * safe / budget
            )
            projected = base.copy()
            projected.paste(view, (dx, 0), moving)
            if sign == -1:
                projected = ImageOps.mirror(projected)
        compare(expected, boxes(projected, sign))
        buf = BytesIO()
        projected.save(buf, format="PNG")
        result.append((frame, buf.getvalue()))
    return result


def clearance(before: Image.Image, after: Image.Image, sign: int) -> None:
    ship, disc = boxes(native(before), sign)
    if before.size != after.size:
        raise ValueError("Keep the exact boundary dimensions.")
    delta = ImageChops.difference(native(before), native(after))
    if sign < 0:
        delta = ImageOps.mirror(delta)
    change = delta.convert("L").point([0] * 5 + [255] * 251)
    rect = change.getbbox()
    if not rect or rect[0] < ship[2] * 4 + 4 or rect[2] > 586:
        raise ValueError("Place the entire formation ahead of the bow with room to travel.")
    if change.crop((4 * disc[0], 4 * disc[1], 4 * disc[2], 4 * disc[3])).getbbox():
        raise ValueError("Keep formation silhouettes clear of the planet.")
    compare((ship, disc), boxes(native(after), sign))


def bind(workflow: dict[str, object], execution: Any, guide: Path, inputs: Path) -> list[str]:
    """Extend only the approved BasicGuider chain. Bind each staged PNG by content."""

    def node(key: str, kind: str) -> dict[str, Any]:
        item = workflow[key]
        if (
            not isinstance(item, dict)
            or item.get("class_type") != kind
            or not isinstance(item.get("inputs"), dict)
        ):
            raise ValueError("Unexpected H3 spatial node")
        return dict(item["inputs"])

    guide_inputs = node("144", "MiniMaxH3AddGuide")
    guider = node("126", "BasicGuider")
    sampler = node("125", "SamplerCustomAdvanced")
    if (
        guide_inputs
        != {
            "frame_idx": 0,
            "positive": ["136", 0],
            "latent": ["136", 1],
            "vae": ["119", 0],
            "image": ["145", 0],
        }
        or guider.get("conditioning") != ["144", 0]
        or sampler.get("guider") != ["126", 0]
        or sampler.get("latent_image") != ["136", 1]
        or any(
            isinstance(n, dict) and n.get("class_type") == "MiniMaxH3AddGuide"
            for k, n in workflow.items()
            if k != "144"
        )
    ):
        raise ValueError("Unexpected H3 guide route")
    previous = "144"
    paths = []
    for i, (frame, png) in enumerate(anchors(execution, guide)):
        loader, add = str(200 + i * 2), str(201 + i * 2)
        if loader in workflow or add in workflow:
            raise ValueError("Spatial node conflict")
        name = f"vscs_h3/{execution.job_id}/track-{frame}-{hashlib.sha256(png).hexdigest()}.png"
        target = inputs / name
        if target.resolve() != target or not target.is_relative_to(inputs):
            raise ValueError("Unsafe guide path")
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            with target.open("xb") as stream:
                stream.write(png)
        if target.read_bytes() != png:
            raise ValueError("Spatial guide changed")
        paths.append(name)
        workflow[loader] = {"class_type": "LoadImage", "inputs": {"image": name}}
        workflow[add] = {
            "class_type": "MiniMaxH3AddGuide",
            "inputs": {
                **guide_inputs,
                "frame_idx": frame,
                "positive": [previous, 0],
                "image": [loader, 0],
            },
        }
        previous = add
    guider["conditioning"] = [previous, 0]
    workflow["126"] = {"class_type": "BasicGuider", "inputs": guider}
    return paths
