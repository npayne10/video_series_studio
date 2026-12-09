"""Offline prompt provenance and fingerprint tests for Issue #67-A."""

import json
from dataclasses import replace

from vscs.application.caps.openai_master_preparation import (
    MasterPreparation,
    RelatedMaster,
    review_context_blockers,
)


def test_current_review_context_required():
    audit = json.dumps(
        {
            "story_fingerprint": "story",
            "context_fingerprint": "context",
            "fields": [{"field": "geometry"}],
        }
    )
    assert not review_context_blockers(audit, "story", "context")
    assert review_context_blockers(audit, "new-story", "context")
    assert review_context_blockers(audit, "story", "new-context")
    assert review_context_blockers(audit, "", "")
    assert review_context_blockers("{}", "story", "context")
    assert review_context_blockers("[]", "story", "context")
    assert review_context_blockers("invalid", "story", "context")


def test_related_image_and_prompt_change_invalidate_fingerprint():
    plan = MasterPreparation(
        "STORY-001",
        "CAP-LOC-001",
        "story",
        "context",
        "spec",
        "review",
        (("layout", "Reviewed layout"),),
        ("scale",),
        (RelatedMaster("CAP-PRP-001", "REF-001", "1.0", "sha"),),
        "{}",
        "Prompt",
        "Negative",
        (),
    )
    assert plan.ready
    assert plan.fingerprint == replace(plan).fingerprint
    assert plan.fingerprint != replace(plan, prompt="Changed").fingerprint
    assert (
        plan.fingerprint
        != replace(plan, related=(replace(plan.related[0], sha256="changed"),)).fingerprint
    )
    assert not replace(plan, blockers=("Missing evidence",)).ready
