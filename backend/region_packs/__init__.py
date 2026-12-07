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
