"""Region packs: all region-specific data (sources, states, border countries...).

The REGION_PACK environment setting picks one; unset means "ner", so Rhino
Drishti behaves exactly as before. Sarva Drishti sets it per installation.
"""
import importlib
import os
import re

REGION = os.environ.get("REGION_PACK", "ner").strip().lower() or "ner"
if not re.fullmatch(r"[a-z_]+", REGION):
    raise ValueError(f"REGION_PACK must be letters/underscores, got {REGION!r}")

pack = importlib.import_module(f"region_packs.{REGION}")


def fill_slots(template: str, slots: dict[str, str]) -> str:
    """Put each region text into its <<NAME>> place; fail loudly if one is missing."""
    for name, text in slots.items():
        template = template.replace(f"<<{name}>>", text)
    if "<<" in template:
        missing = template[template.index("<<"):][:40]
        raise ValueError(f"region pack {REGION!r} is missing a slot: {missing}")
    return template
