"""AP3-01A-05C. Inspect actual provider parameters without network access."""

import base64
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PIL import Image

from vscs.application.caps.openai_master_candidates import (
    ImageInput,
    ImageSettings,
    MasterImageRequest,
)
from vscs.application.caps.openai_master_preparation import MasterPreparation, RelatedMaster
from vscs.application.caps.visual_prompt import compile_visual_prompt
from vscs.domain.assets.models import AssetCategory
from vscs.infrastructure.ai.openai_master_image import OpenAIMasterImageProvider

ORBIT = (
    (
        "atmosphere",
        "Atmosphere:\nEnvironmental Conditions\nVacuum.\nExceptional orbital clarity.\n"
        "Stable orbital mechanics.\nNo significant radiation hazards.\nAtmospheric Colours\nLight Azure",
    ),
    (
        "geography",
        "Geography:\nAssociated Planet\nCAP-PLN-002 — Xorix\n\nGeography:\nVisual Composition\n"
        "Typical orbital views include:\n• Brilliant blue oceans\n• Emerald continents\n• Thin atmospheric limb",
    ),
    (
        "illumination",
        "Illumination:\nLighting Design\nDay Orbit (Canonical)\nBright sunlight.\n"
        "Soft cloud reflections.\nIllumination:\nTerminator Orbit\nWarm golden rim.\n"
        "Illumination:\nNight Orbit\nOnly moonlight.",
    ),
)


@pytest.mark.parametrize("inherited", [True, False])
def test_images_payload_matches_offline_text_and_keeps_metadata_local(inherited):
    compiled = compile_visual_prompt(
        AssetCategory.ENVIRONMENT, "CAP-ENV-004 — Xorix Orbit", ORBIT, inherited=inherited
    )
    assert not compiled.blockers
    related = (
        (RelatedMaster("CAP-PLN-002", "CAP-PLN-002-REF-0002", "1.0", "a" * 64),)
        if inherited
        else ()
    )
    plan = MasterPreparation(
        "",
        "CAP-ENV-004",
        "",
        "context",
        "spec",
        "review",
        ORBIT,
        ("registry",),
        related,
        "audit only",
        compiled.positive,
        compiled.negative,
        (),
    )
    request = MasterImageRequest("offline", plan, ImageSettings("test", "medium", 2), "1536x1024")
    data = BytesIO()
    Image.new("RGB", (16, 16), "blue").save(data, format="PNG")
    raw = data.getvalue()
    client = Mock()
    endpoint = client.images.edit if inherited else client.images.generate
    endpoint.return_value = SimpleNamespace(data=[SimpleNamespace(b64_json=base64.b64encode(raw))])
    inputs = (ImageInput("CAP-PLN-002.png", raw),) if inherited else ()
    OpenAIMasterImageProvider(client).generate(request, inputs)
    endpoint.assert_called_once()
    args = endpoint.call_args.kwargs
    assert args["n"] == 1 and args["prompt"] == plan.provider_prompt
    if inherited:
        assert args["image"] == [("input-1.png", raw)]
        assert "coastlines" in plan.prompt
        client.images.generate.assert_not_called()
    else:
        client.images.edit.assert_not_called()
    prose = args["prompt"].casefold()
    for term in (
        "single camera position",
        "daylight",
        "bright sunlight",
        "emerald continents",
        "thin atmospheric limb",
        "soft cloud reflections",
        "inset images",
    ):
        assert term in prose
    for term in (
        "cap-",
        "registry",
        "audit only",
        "geography",
        "illumination:",
        "negative constraints",
        "orbital mechanics",
        "radiation",
        "moonlight",
        "terminator",
        "golden rim",
        "night orbit",
        "•",
        "\n",
    ):
        assert term not in prose
    assert "Night Orbit" in dict(plan.accepted_fields)["illumination"]
    assert plan.related == related


@pytest.mark.parametrize(
    ("category", "key", "value"),
    [
        (AssetCategory.PLANET, "geography", "Blue oceans"),
        (AssetCategory.CHARACTER, "hair", "Copper curls"),
        (AssetCategory.PROP, "components", "Three buttons"),
        (AssetCategory.TECHNOLOGY, "geometry", "Tapered shell"),
        (AssetCategory.SHIP, "silhouette", "Elongated wedge"),
        (AssetCategory.VEHICLE, "hull", "Recessed vents"),
        (AssetCategory.UNIFORM, "fabric", "Woven wool"),
        (AssetCategory.LOCATION, "layout", "Curved gallery"),
    ],
)
def test_reviewed_visible_fields_only(category, key, value):
    fields = (
        (key, f"## {key.title()}:\n• {value}"),
        ("mission_role", "Fleet command"),
        ("registry", "CAP-SHP-006"),
        ("source_reference_requests", "Front and rear"),
        ("defensive_systems", "Energy shielding"),
        ("interior_relationships", "Fleet bridge"),
    )
    result = compile_visual_prompt(category, "Subject", fields)
    assert not result.blockers and value in result.positive
    assert result == compile_visual_prompt(category, "Subject", tuple(reversed(fields)))
    assert all(content not in result.positive for _, content in fields[1:])
    assert "#" not in result.positive and "•" not in result.positive


@pytest.mark.parametrize(
    ("text", "keep", "omit"),
    [
        ("Daytime:\nSunlight\nEvening:\nRed haze\nNight:\nStars", "Sunlight", "Red haze"),
        ("Day Orbit: Sunlight\nNight Orbit (Canonical): Moonlight", "Moonlight", "Sunlight"),
        ("Canonical\nAmber light\nNight Side\nCity lights", "Amber light", "City lights"),
        ("Night: Stars; Day: Blue sky", "Blue sky", "Stars"),
    ],
)
def test_one_lighting_state(text, keep, omit):
    plan = compile_visual_prompt(
        AssetCategory.PLANET, "Planet", (("geography", "Clouds"), ("illumination", text))
    )
    assert keep in plan.positive and omit not in plan.positive


def test_no_generic_generation_from_metadata_alone():
    result = compile_visual_prompt(
        AssetCategory.ENVIRONMENT,
        "Orbit",
        (
            ("geography", "Associated Planet\nCAP-PLN-002 — Xorix"),
            ("atmosphere", "Vacuum."),
            ("source_design_intent", "Make a reference sheet"),
            ("illumination", "Daytime: Bright"),
        ),
    )
    assert result.blockers


def test_dimensions_and_prohibitions_keep_their_meaning():
    fields = (
        ("dimensions", "Overall Length\n980 metres\nBeam:\n310 metres\nHeight:\n165 metres"),
        (
            "silhouette",
            "Tapered bow.\nDo not introduce:\n- External gun turrets\n- Decorative spikes",
        ),
    )
    prose = compile_visual_prompt(AssetCategory.SHIP, "Cruiser", fields).positive
    assert "980 metres in length" in prose and "310 metres in beam" in prose
    assert "Exclude External gun turrets" in prose and "Exclude Decorative spikes" in prose
