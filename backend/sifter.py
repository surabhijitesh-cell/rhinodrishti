"""
Level 1 "Sifter" Agent — Lightweight pre-filter for high-priority intelligence triggers.

Quickly identifies items requiring deep Level 2 analysis vs routine classification.
Designed to be FAST with zero LLM calls — pure rule-based pattern matching.
"""
import re
import logging
from region_packs import pack

logger = logging.getLogger(__name__)

# ============================================================
# HIGH-PRIORITY TRIGGER CATEGORIES
# ============================================================

BORDER_INSTABILITY_TRIGGERS = pack.BORDER_INSTABILITY_TRIGGERS  # region data: region_packs/

INFRASTRUCTURE_TRIGGERS = pack.INFRASTRUCTURE_TRIGGERS  # region data: region_packs/

REFUGEE_MOVEMENT_TRIGGERS = pack.REFUGEE_MOVEMENT_TRIGGERS  # region data: region_packs/

MILITARY_TRIGGERS = pack.MILITARY_TRIGGERS  # region data: region_packs/

INSURGENCY_TRIGGERS = pack.INSURGENCY_TRIGGERS  # region data: region_packs/

CHINA_PAKISTAN_TRIGGERS = pack.CHINA_PAKISTAN_TRIGGERS  # region data: region_packs/

# Combine all triggers for fast lookup
ALL_TRIGGERS = {
    'border_instability': BORDER_INSTABILITY_TRIGGERS,
    'infrastructure': INFRASTRUCTURE_TRIGGERS,
    'refugee_movement': REFUGEE_MOVEMENT_TRIGGERS,
    'military_activity': MILITARY_TRIGGERS,
    'insurgency': INSURGENCY_TRIGGERS,
    'china_pakistan': CHINA_PAKISTAN_TRIGGERS,
}


def sift_article(article: dict) -> dict:
    """
    Level 1 Sifter: Fast rule-based pre-filter.
    
    Returns:
        {
            "level": 2 (deep analysis) or 1 (routine),
            "triggers": ["border_instability", ...],
            "matched_keywords": ["drone", "mizoram border", ...],
            "boost_score": int (added to priority_score)
        }
    """
    title = (article.get("title", "") or "").lower()
    content = (article.get("raw_content", "") or article.get("description", "") or "").lower()[:1000]
    source = (article.get("source", "") or "").lower()
    text = f"{title} {content}"
    
    triggers_found = []
    matched_keywords = []
    boost = 0
    
    for category, keywords in ALL_TRIGGERS.items():
        for kw in keywords:
            if kw in text:
                if category not in triggers_found:
                    triggers_found.append(category)
                if kw not in matched_keywords:
                    matched_keywords.append(kw)
    
    # Calculate boost score
    if 'china_pakistan' in triggers_found:
        boost += 15
    if 'military_activity' in triggers_found:
        boost += 10
    if 'border_instability' in triggers_found:
        boost += 12
    if 'refugee_movement' in triggers_found:
        boost += 8
    if 'insurgency' in triggers_found:
        boost += 10
    if 'infrastructure' in triggers_found:
        boost += 5
    
    # Multiple trigger categories = higher priority
    if len(triggers_found) >= 3:
        boost += 10
    elif len(triggers_found) >= 2:
        boost += 5
    
    # Grassroots source boost
    grassroots = ['ukhrul times', 'morung express', 'sangai express', 'northeast now',
                  'eastern mirror', 'nagaland post', 'shillong times', 'imphal free press']
    if any(g in source for g in grassroots):
        boost += 3
    
    level = 2 if triggers_found else 1
    
    if triggers_found:
        logger.info(f"Sifter L2: {title[:50]} — triggers={triggers_found}")
    
    return {
        "level": level,
        "triggers": triggers_found,
        "matched_keywords": matched_keywords[:10],
        "boost_score": boost,
    }
