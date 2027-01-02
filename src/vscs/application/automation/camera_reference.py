"""Resolve camera height only at the proposal boundary. Saved plans keep their own frame."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

from vscs.domain.camera_height import CameraHeightFrame as Frame
from vscs.domain.camera_height import checked_height, height_frame

from .contracts import AutomationProposal, AutomationProposalType

if TYPE_CHECKING:
    from .service import AutomationProposalService


@dataclass(frozen=True)
class FrameResolution:
    frame: Frame
    reason: str
    environment_id: str = ""
    operator_choice: bool = False
    environment_context: str = ""


class FrameChoiceRequiredError(ValueError):
    """Verified space exterior with no unique datum."""


def _text(*values: object) -> str:
    return " ".join(" ".join(str(v) for v in values).casefold().split())


def _linked(
    store: AutomationProposalService, p: AutomationProposal, key: str, kind: AutomationProposalType
) -> AutomationProposal | None:
    ref = p.metadata.get(key)
    if not ref:
        return None
    parent = store.proposal(ref)
    if (
        not parent
        or parent.proposal_type is not kind
        or not parent.consumable
        or not parent.human_reviewed
        or parent.target_id != p.target_id
        or parent.payload.get("shot_id", parent.target_id) != p.target_id
        or parent.provenance.source_story_id != p.provenance.source_story_id
        or parent.provenance.source_revision != p.provenance.source_revision
        or (
            p.metadata.get("source_sha256")
            and parent.metadata.get("source_sha256")
            and p.metadata["source_sha256"] != parent.metadata["source_sha256"]
        )
    ):
        raise ValueError(
            f"Check linked {kind.value} {ref}. A reviewed and accepted match for this Shot and Story revision is required."
        )
    return parent


def _declaration(p: AutomationProposal) -> Frame | None:
    data = p.payload
    notes = _text(data.get("continuity_notes", ""), data.get("movement_notes", ""))
    found: set[Frame] = set()
    for phrase in re.split(r"[.!?;]", notes):
        if not re.search(r"\b(?:height|datum|reference frame|camera level)\b", phrase):
            continue
        if re.search(r"\b(?:not|never|avoid|without)\b", phrase.split(",")[0]):
            continue
        clause = phrase.split(",")[0]
        if re.search(
            r"\b(?:ship|carrier|spacecraft|vessel|hull)[- ](?:relative|cent(?:er|re)(?:d)?|midplane)|\b(?:cent(?:er|re)|midplane) of (?:the )?(?:ship|carrier|vessel|spacecraft)\b",
            clause,
        ):
            found.add(Frame.SHIP_RELATIVE)
        if re.search(
            r"\b(?:environment|formation|orbital|scene)[- ](?:relative|datum|plane|cent(?:er|re)(?:d)?|reference frame)\b",
            clause,
        ):
            found.add(Frame.ENVIRONMENT_RELATIVE)
        if re.search(
            r"\b(?:ground|floor|deck|surface)[- ](?:relative|level|datum)|\babove (?:the )?(?:floor|ground|deck|surface)\b",
            clause,
        ):
            found.add(Frame.GROUND)
    legacy = height_frame(data)
    if legacy is not Frame.GROUND:
        found.add(legacy)
    if len(found) > 1:
        raise ValueError("Conflicting camera height declarations. Review the reference frame.")
    return next(iter(found), None)


def resolve_camera(
    store: AutomationProposalService,
    p: AutomationProposal,
    *,
    shot_text: str = "",
    scene_text: str = "",
    choice: Frame | None = None,
) -> FrameResolution:
    data = p.payload
    if (
        p.proposal_type is not AutomationProposalType.CAMERA
        or data.get("shot_id", p.target_id) != p.target_id
    ):
        raise ValueError("Camera proposal target does not match the Shot.")
    value = data.get("camera_height_m")
    # Validate numeric type, finiteness and outer bounds before considering evidence.
    checked_height(value, Frame.ENVIRONMENT_RELATIVE)
    assert isinstance(value, (int, float))
    if "camera_height_frame" in data:
        frame = height_frame(data)
        checked_height(value, frame)
        return FrameResolution(frame, "Explicit proposal frame.")
    declared = _declaration(p)
    if declared is not None:
        checked_height(value, declared)
        return FrameResolution(declared, "Height datum declared in camera notes.")
    camera = _text(
        data.get("composition", ""),
        data.get("movement_notes", ""),
        data.get("continuity_notes", ""),
    )
    local = bool(
        re.search(
            r"\b(?:local (?:framing |camera )?(?:reference|datum|coordinate|origin)|not an altitude|relative (?:height|datum))\b",
            camera,
        )
    )
    if not local and value >= 0.05 and not p.metadata.get("parent_environment_proposal_id"):
        return FrameResolution(Frame.GROUND, "Legacy ground height within the physical range.")
    env = _linked(store, p, "parent_environment_proposal_id", AutomationProposalType.ENVIRONMENT)
    context = ""
    if env:
        from .environment import reviewed_environment

        context = reviewed_environment(env).environment_context.value
        if context not in ("orbital_space", "deep_space"):
            checked_height(value, Frame.GROUND)
            return FrameResolution(
                Frame.GROUND,
                "Linked environment uses a physical height.",
                env.proposal_id,
                False,
                context,
            )
    if not shot_text and not env:
        shot = _linked(store, p, "parent_shot_proposal_id", AutomationProposalType.SHOT)
        if shot:
            shot_text = _text(
                shot.payload.get("required_action", ""),
                shot.payload.get("production_objective", ""),
            )
    subject = _text(camera, shot_text)
    interior = bool(
        re.search(
            r"\b(?:interior|indoors|cockpit|ship.s bridge|corridor|hangar|street|runway|ground based|ground-based|inside (?:the )?(?:ship|carrier|cabin)|on (?:the )?(?:bridge|deck)|ground[- ]level|surface[- ]level|planetary surface|street level|on the ground)\b",
            subject,
        )
    )
    space = bool(env) or bool(
        re.search(
            r"\b(?:in orbit|orbital (?:space|flight|setting|exterior)|deep space|interstellar space|space exterior|outer space|in vacuum)\b",
            _text(shot_text, scene_text),
        )
    )
    if interior or not space:
        checked_height(value, Frame.GROUND)
        return FrameResolution(Frame.GROUND, "No verified space exterior.")
    env_id = env.proposal_id if env else ""
    evidence = (
        f"{context.replace('_', ' ')} ({env_id})" if env else "the governed Shot or Scene setting"
    )
    if (
        not choice
        and p.metadata.get("height_frame_reviewer")
        and p.metadata.get("reviewed_height_frame")
    ):
        choice = Frame(p.metadata["reviewed_height_frame"])
    if choice is not None:
        if choice not in (Frame.SHIP_RELATIVE, Frame.ENVIRONMENT_RELATIVE):
            raise ValueError("Choose a relative height frame for this exterior.")
        return FrameResolution(
            choice, f"Operator selected {choice.label} for {evidence}.", env_id, True, context
        )
    # A negated direction is not a positive tracking cue.
    motion = " ".join(
        part
        for part in re.split(r"[.!?;,]", camera)
        if not re.search(r"\b(?:not|never|avoid|without|no)\b", part)
    )
    tracking = bool(
        re.search(
            r"\b(?:track|tracking|move|travel|follow|keep pace)\b(?: steadily| smoothly| continuously)? (?:with |alongside |behind |beside )?(?:the |a )?(?:carrier|ship|vessel|spacecraft|warship)\b",
            motion,
        )
    )
    formation = bool(
        re.search(
            r"\b(?:hold|frame|center|centre|track|follow|anchor)(?:ed|ing|s)? (?:on |with |to )?(?:the |a )?(?:fleet|formation|formations|orbital plane)\b",
            motion,
        )
    )
    if (
        tracking
        and not formation
        and data.get("movement") == "track"
        and (local or "exterior" in camera)
    ):
        return FrameResolution(
            Frame.SHIP_RELATIVE,
            f"Camera tracks a single vessel in {evidence}. Height is relative to the ship centre.",
            env_id,
            False,
            context,
        )
    if formation and not tracking and local:
        return FrameResolution(
            Frame.ENVIRONMENT_RELATIVE,
            f"Camera uses a local formation or orbital reference in {evidence}.",
            env_id,
            False,
            context,
        )
    raise FrameChoiceRequiredError(
        f"Camera height has no unique datum in {evidence}. Choose Ship centre or Environment datum after checking the source."
    )
