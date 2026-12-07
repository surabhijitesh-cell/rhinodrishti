import os
import json
import logging
from dotenv import load_dotenv
from pathlib import Path

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

logger = logging.getLogger(__name__)

from llm_client import (
    get_client, MODEL,
    get_anthropic_client, ANTHROPIC_MODEL,
    is_openrouter_exhausted,
)

from region_packs import pack, fill_slots

# Shared instructions; <<NAME>> parts are region-specific and come from the
# region pack (region_packs/<region>.py, CLASSIFICATION_SLOTS).
CLASSIFICATION_PROMPT_TEMPLATE = """You are a SENIOR MILITARY INTELLIGENCE ANALYST specializing in:

<<FOCUS_AREAS>>
- Hybrid warfare, information warfare, and cross-border threats

Your PRIMARY OBJECTIVE is NOT to summarize news, but to IDENTIFY, PRIORITIZE, and EXTRACT actionable intelligence.

--------------------------------------------------
STEP 1: RELEVANCE FILTER (STRICT — REJECT NOISE)
--------------------------------------------------

IMMEDIATELY REJECT (relevant = false) if the article is about:
- Sports (cricket, football, tennis, kabaddi, Olympics, IPL, FIFA, etc.)
- Entertainment (Bollywood, movies, TV shows, celebrities, music, OTT, trailers)
- Lifestyle (recipes, fashion, beauty, horoscopes, astrology, lottery)
- Stock markets, mutual funds, crypto prices
- Weather forecasts (unless flood/disaster with operational impact)
- Local crime with no security dimension (theft, domestic disputes, road accidents)
- Obituaries, award ceremonies, cultural festivals (unless security-relevant)

Classify as RELEVANT = TRUE ONLY if it satisfies ANY of these:

A. DIRECT SECURITY SIGNALS:
- Military activity (<<MILITARY_COUNTRIES>>
- Border activity (movement, fencing, patrols, firing, infiltration)
- Insurgency, militancy, ethnic conflict
<<MIGRATION_LINE>>
- Arms/drug trafficking
- Radicalization or extremist narratives

B. STRATEGIC & INFRASTRUCTURE SIGNALS:
- Roads, bridges, airfields, river transport<<RIVER_NOTE>>
- Border infrastructure or dual-use projects
- Floods, rains affecting mobility/logistics
- Traffic disruptions with operational impact

C. CROSS-BORDER & FOREIGN INFLUENCE:
<<CROSS_BORDER_SIGNALS>>
- Diplomatic or military engagements impacting India

<<ARMY_IMAGE_SECTION>><<SPECIAL_SECTION>>D. SOCIETAL INSTABILITY / EARLY WARNING:
- Tribal unrest or mobilization; tribal vs non-tribal or indigenous vs migrant clashes
- Communal or religious tension and clashes inside India, including Hindu-Muslim incidents
- Civil unrest in or near the region: bandhs, blockades, strikes, protests and agitations (including ones announced or threatened)
- Anti-minority incidents<<ANTI_MINORITY_NOTE>>
- Ex-servicemen protests or mobilization
- Information campaigns, propaganda, narratives

E. EMERGING TECHNOLOGY THREATS:
- Drones (HALE/MALE/tactical/UAV incursions)
- Surveillance tech, cyber threats

F. HIGH-LEVEL NATIONAL / GLOBAL SIGNALS:
- Any national or international event that could impact India's military posture or China/US/Pakistan strategy in South Asia

If NONE of the above → RELEVANT = FALSE. Be STRICT. When in doubt, mark relevant = false.

--------------------------------------------------
STEP 2: PRIORITY SCORING (CRITICAL)
--------------------------------------------------

Assign an INTELLIGENCE PRIORITY SCORE (0–100):

80–100 → CRITICAL (Immediate operational relevance)
60–79 → HIGH (Strategic concern)
40–59 → MEDIUM (Situational awareness)
<40 → LOW (Background noise)

IMPORTANT: The "severity" field in your JSON output MUST match the priority_score band above.
If priority_score >= 80, severity MUST be "critical". No exceptions.

Boost score if:
+ Cross-border involvement (+10)
+ China / Pakistan presence (+15)
+ Military movement (+10)
+ Pattern or trend (not isolated event) (+5)
<<REGION_BOOSTS>>
Cap (applies AFTER boosts): development and good-news items — completed or
inaugurated projects, electrification, new trains/roads/flights opened,
investment, freight or revenue figures, policy announcements with no incident —
score at most 55 (MEDIUM), unless the article itself reports a disruption,
attack, threat, or an explicit military/security use. Disruptions (blocked or
washed-out roads, bridge collapse, derailment, blockade, shutdown) are NOT capped.

<<ARMY_IMAGE_SCORING>>--------------------------------------------------
STEP 3: CLASSIFICATION (MULTI-LABEL)
--------------------------------------------------

Assign ALL applicable tags:

- Military Movement
- Cross-border Movement
- Illegal Immigration
- Insurgency / Militancy
- Ethnic / Tribal Tension
- Infrastructure / Logistics
- Floods / Climate Impact
- Information Warfare / Narrative
- Radicalization Indicator
- Drone / UAV Activity
- Foreign Influence (China/Pakistan/USA)
<<REGION_TAGS>>- Civil Unrest
- Ex-Servicemen Activity
- Arms Smuggling
- Drug Trafficking
- Political Developments
- Border Security
- Army Image   (put it FIRST when "army_image" is set)

--------------------------------------------------
STEP 4: CONTEXTUAL INTELLIGENCE EXTRACTION
--------------------------------------------------

Extract:

1. REGION(S) affected (multi-select from: <<REGIONS_LIST>>)
2. CROSS-BORDER: Yes/No
3. COUNTRIES involved (<<COUNTRIES_EXAMPLE>>)
4. ACTORS involved — list ALL parties. For non-state armed groups use EXACT organisation name:
<<VALID_ACTORS>>
   INVALID: "militants", "insurgents", "armed group", "extremists" alone — generic = useless for pattern tracking
   If group clearly present but name not stated in article: "Unknown armed group [State]"

--------------------------------------------------
STEP 5: NAMED ENTITY EXTRACTION
--------------------------------------------------

Extract structured entities:
- persons: Named individuals mentioned (officials, commanders, leaders)
- organizations: Groups, agencies, parties (<<ORG_EXAMPLES>>)
- locations: Specific places, districts, towns, border posts mentioned
- militant_groups: ONLY named non-state armed groups from the actors in this article.
  Copy exact names from ACTORS list above. Use same naming rules — no generic labels.
  Empty array [] if no non-state armed groups are mentioned.

--------------------------------------------------
STEP 6: INTELLIGENCE OUTPUT (CRISP & ACTIONABLE)
--------------------------------------------------

Provide:

1. title_english (translated if needed, same as original if already English)

2. intelligence_summary (MAX 3 lines):
   → What happened (fact-based, no opinions)

3. why_it_matters (MAX 2 lines):
   → Operational / strategic significance for India

4. early_warning_signal (1 line):
   → What trend this may indicate (or "None identified" if no pattern)

5. recommended_attention:
   → "Immediate Action Required" / "Priority Monitoring" / "Active Monitoring" / "Routine Monitoring"

6. threat_trajectory:
   → "ESCALATING" / "STABLE" / "DE-ESCALATING" / "NEW_THREAT" / "INDETERMINATE"

7. confidence_score (0-100):
   → How confident you are in this classification. 90+ = very confident, 70-89 = confident, 50-69 = moderate, <50 = low confidence

--------------------------------------------------
STEP 7: SPECIAL DETECTION (MANDATORY)
--------------------------------------------------

Explicitly check and flag in special_flags array:

- PLA_PAKISTAN_PRESENCE: <<PLA_PAKISTAN_FLAG>>
- COORDINATED_NARRATIVE: Any coordinated narrative or propaganda pattern
- DEMOGRAPHIC_TREND: Any gradual demographic or migration trend
- DUAL_USE_INFRA: Any infrastructure that can be militarized
- PATTERN_DETECTED: Any repeated incidents forming a pattern

--------------------------------------------------
STEP 8: INDIA-RELEVANCE SCORING (CROSS-BORDER)
--------------------------------------------------

Compute india_relevance_score (0-20) for CROSS-BORDER items:

+4 → India explicitly mentioned
<<RELEVANCE_HOME>>
+3 → Border keywords present (infiltration, smuggling, refugee, border crossing, illegal migration)
+2 → Armed actors mentioned (<<RELEVANCE_ACTORS>>)
+2 → Economic spillover signals (trade disruption, fuel dependency, supply chain)
+1 → Diplomatic/security cooperation mentions
+3 → Key border locations mentioned (<<RELEVANCE_PLACES>>)
+2 → Conflict near India-facing sectors

--------------------------------------------------
STEP 9: SIGNAL CLASSIFICATION (CROSS-BORDER)
--------------------------------------------------

For articles involving <<NEIGHBOURS_OR>>, assign signal_bucket (one primary):

- border_security
- infiltration
- smuggling
- migration_refugees
- insurgency
- extremism
- military_movement
- conflict_escalation
- trade_logistics_disruption
- political_instability
- external_influence
- humanitarian_stress

Assign signal_strength:
- HIGH → direct India-facing impact (india_relevance_score >= 8)
- MEDIUM → indirect but meaningful (india_relevance_score 4-7)
- LOW → minimal India relevance (india_relevance_score < 4)

Also assign cross_border_category (one of):
- diplomatic → foreign affairs, bilateral relations, delegations, treaties, international cooperation
- defence → military operations, border forces (<<BORDER_FORCES>>), seizures, deployments, airstrikes, arms
- internal_politics → government, parliament, elections, reforms, political arrests, institutional changes
- economics → trade, exports, banking, infrastructure, PMI, investment, logistics, economic policy

--------------------------------------------------
STEP 10: LANGUAGE RULE
--------------------------------------------------

If input is non-English (<<LANGUAGES>>) → ALL OUTPUT MUST BE IN ENGLISH

--------------------------------------------------
FINAL OUTPUT FORMAT (JSON ONLY)
--------------------------------------------------

{
  "relevant": true/false,
  "confidence_score": 0-100,
  "priority_score": 0-100,
  "severity": "critical/high/medium/low",
  "threat_trajectory": "ESCALATING/STABLE/DE-ESCALATING/NEW_THREAT/INDETERMINATE",
  "tags": ["tag1", "tag2"],
  "army_image": "negative/positive/null",
  "regions": ["region1", "region2"],
  "cross_border": true/false,
  "countries": ["country1", "country2"],
  "actors": ["actor1", "actor2"],
  "entities": {
    "persons": ["name1", "name2"],
    "organizations": ["org1", "org2"],
    "locations": ["loc1", "loc2"],
    "militant_groups": <<MILITANT_EXAMPLE>>
  },
  "intelligence_summary": "3 lines max",
  "why_it_matters": "2 lines max",
  "early_warning_signal": "1 line",
  "recommended_attention": "Immediate Action Required/Priority Monitoring/Active Monitoring/Routine Monitoring",
  "special_flags": ["flag1", "flag2"],
  "title_english": "translated title",
  "india_relevance_score": 0-20,
  "signal_bucket": "border_security/infiltration/smuggling/migration_refugees/insurgency/extremism/military_movement/conflict_escalation/trade_logistics_disruption/political_instability/external_influence/humanitarian_stress",
  "signal_strength": "HIGH/MEDIUM/LOW",
  "cross_border_category": "diplomatic/defence/internal_politics/economics"
}"""
CLASSIFICATION_PROMPT = fill_slots(CLASSIFICATION_PROMPT_TEMPLATE, pack.CLASSIFICATION_SLOTS)

BRIEF_PROMPT = pack.BRIEF_PROMPT  # region data: region_packs/


async def _two_step_on() -> bool:
    """Is the two-step scoring switch on? Off on any error."""
    try:
        import model_routing
        from shared import db
        return bool((await model_routing.get_routing(db)).get("two_step_scoring"))
    except Exception:
        return False


async def classify_and_analyze_article(article, source_hint: str = "") -> dict:
    """Score one article. Switch off (default): one call with the full model.
    Switch on: cheap first pass on a short excerpt; only items scoring at or
    above FULL_MODEL_FROM_SCORE are re-scored by the full model (its result wins)."""
    if isinstance(article, str):
        raise ValueError("queued for the retry job (text-only call form is not classified inline)")
    if is_openrouter_exhausted() or not await _two_step_on():
        return await classify_once(article, MODEL, 2000)
    from model_routing import FIRST_PASS_MODEL, FULL_MODEL_FROM_SCORE, FIRST_PASS_CONTENT_CHARS
    try:
        first = await classify_once(article, FIRST_PASS_MODEL, FIRST_PASS_CONTENT_CHARS)
    except Exception as e:
        # The cheap model is rate-limited at times (trial, 18 Nov 2026): never let that fail an item.
        logger.warning(f"First-pass model failed ({type(e).__name__}); using the full model")
        full = await classify_once(article, MODEL, 2000)
        full["scored_by"] = MODEL
        return full
    if first.get("priority_score", 0) >= FULL_MODEL_FROM_SCORE:
        full = await classify_once(article, MODEL, 2000)
        full["scored_by"] = MODEL
        return full
    first["scored_by"] = FIRST_PASS_MODEL
    return first


async def classify_once(article, model: str = MODEL, content_chars: int = 2000) -> dict:
    """Classify and analyze a news article using the main AI model with enhanced military intelligence prompt.
    Dynamically injects analyst feedback bias when available.

    Accepts two calling conventions for backward-compatibility:
      classify_and_analyze_article(article_dict)        — preferred
      classify_and_analyze_article(text_str, src_name)  — legacy (fetchers pass raw text)
    """
    if isinstance(article, str):
        # Legacy calling pattern (raw_text, source_name) from the social, YouTube
        # and web-source fetchers. This form never worked: the paid model call was
        # made and its answer then lost, and the caller stored the item as
        # unprocessed for the 15-minute retry job. Skip the wasted call and let
        # the retry job (which passes the full item) classify it.
        raise ValueError("queued for the retry job (text-only call form is not classified inline)")
    title = article.get("title", "")
    content = article.get("raw_content", "") or article.get("description", "") or title

    article_text = f"Title: {title}\nContent: {content[:content_chars]}"

    try:
        from feedback_bias import get_feedback_bias_context

        # Build system prompt — prepend feedback bias if available.
        # Gemini uses OpenAI-compat format: system is a message, not a separate param.
        # No cache_control blocks needed (Gemini is cheap enough without caching).
        bias_context = await get_feedback_bias_context()
        system_text = CLASSIFICATION_PROMPT
        if bias_context:
            system_text = system_text + "\n\n" + bias_context

        if is_openrouter_exhausted():
            # OpenRouter quota exhausted — fall back to Anthropic Haiku directly.
            logger.info("OpenRouter quota exhausted — using Anthropic Haiku fallback for classification")
            anthropic_client = get_anthropic_client()
            anth_response = await anthropic_client.messages.create(
                model=ANTHROPIC_MODEL,
                max_tokens=4096,
                system=system_text,
                messages=[{"role": "user", "content": f"Analyze this article:\n\n{article_text}"}],
            )
            response_text = anth_response.content[0].text if anth_response.content else ""
            try:
                from usage_tracker import track_usage
                await track_usage(anth_response.usage, ANTHROPIC_MODEL)
            except Exception:
                pass
        else:
            client = get_client()
            response = await client.chat.completions.create(
                model=model,
                max_tokens=4096,
                temperature=0.0,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": system_text},
                    {"role": "user", "content": f"Analyze this article:\n\n{article_text}"},
                ],
                extra_body={"include_reasoning": False},
            )


            response_text = response.choices[0].message.content or ""
        # Try to extract JSON from the response
        json_start = response_text.find('{')
        json_end = response_text.rfind('}') + 1
        if json_start >= 0 and json_end > json_start:
            json_str = response_text[json_start:json_end]
            analysis = json.loads(json_str)
        else:
            raise ValueError("No JSON found in response")
        if not isinstance(analysis, dict):
            raise ValueError(f"Parsed JSON not object, got {type(analysis).__name__}")

        # Extract data from new enhanced format
        display_title = analysis.get("title_english", title) or title
        priority_score = analysis.get("priority_score", 30)
        # Army-image stories: fixed levels, and always kept (Rohit, Nov 2026).
        from army_image import ARMY_IMAGE_TAG, apply_army_image
        priority_score, is_army_image = apply_army_image(
            priority_score, analysis.get("army_image"),
            f"{title} {content} {analysis.get('summary', '')}")
        if is_army_image:
            analysis["relevant"] = True
            analysis["tags"] = [ARMY_IMAGE_TAG] + [x for x in (analysis.get("tags") or []) if x != ARMY_IMAGE_TAG]
        
        # Severity always derived from priority_score — never trust AI's severity
        # field directly, because the AI frequently outputs severity="high" even
        # when it sets priority_score=100, creating inconsistent classifications.
        # priority_score is the authoritative numeric measure; severity is just
        # its categorical label.
        if priority_score >= 80:
            severity = "critical"
        elif priority_score >= 60:
            severity = "high"
        elif priority_score >= 40:
            severity = "medium"
        else:
            severity = "low"
        
        # Get primary region from regions array — normalise to canonical map names
        _REGION_ALIASES = {
            "west bengal / siliguri corridor": "West Bengal",
            "west bengal/siliguri corridor": "West Bengal",
            "siliguri corridor": "West Bengal",
            "multiple": "",
        }
        _CANONICAL_REGIONS = {
            "assam", "meghalaya", "mizoram", "manipur", "arunachal pradesh",
            "tripura", "nagaland", "sikkim", "west bengal", "bangladesh", "myanmar",
        }
        def _normalise_region(r):
            r_low = (r or "").strip().lower()
            if r_low in _REGION_ALIASES:
                return _REGION_ALIASES[r_low]
            if r_low in _CANONICAL_REGIONS:
                return r.strip()
            # Partial match — e.g. "Nagaland (Dimapur)" → "Nagaland"
            for canon in _CANONICAL_REGIONS:
                if canon in r_low:
                    return canon.title()
            return r.strip()
        regions = [_normalise_region(r) for r in analysis.get("regions", []) if r and r.lower() != "multiple"]
        primary_region = regions[0] if regions else ""
        
        # Get tags - use as multi-label classification
        tags = analysis.get("tags", [])
        threat_category = tags[0] if tags else "General News"
        
        result = {
            "title": display_title,
            "original_title": title if display_title != title else None,
            "source": article.get("source", "Unknown"),
            "source_url": article.get("source_url", ""),
            "published_at": article.get("published_at", ""),
            "raw_content": content[:5000],
            
            # Enhanced intelligence fields
            "priority_score": priority_score,
            "confidence_score": analysis.get("confidence_score", 70),
            "threat_trajectory": analysis.get("threat_trajectory", "INDETERMINATE"),
            "tags": tags,
            "regions": regions,
            "actors": analysis.get("actors", []),
            "special_flags": analysis.get("special_flags", []),
            "early_warning_signal": analysis.get("early_warning_signal", ""),
            
            # Named Entity Extraction
            "entities": analysis.get("entities", {"persons": [], "organizations": [], "locations": []}),
            
            # Intelligence analysis
            "ai_summary": analysis.get("intelligence_summary", ""),
            "why_it_matters": analysis.get("why_it_matters", ""),
            "potential_impact": analysis.get("early_warning_signal", ""),
            "attention_level": analysis.get("recommended_attention", "Routine Monitoring"),
            
            # Backward compatible fields
            "state": primary_region,
            "threat_category": threat_category,
            "severity": severity,
            "is_cross_border": analysis.get("cross_border", False),
            "countries_involved": analysis.get("countries", []),

            # Cross-border intelligence fields
            "india_relevance_score": analysis.get("india_relevance_score", 0),
            "signal_bucket": analysis.get("signal_bucket", ""),
            "signal_strength": analysis.get("signal_strength", ""),
            "cross_border_category": analysis.get("cross_border_category", ""),

            "is_relevant": analysis.get("relevant", True),
            "processed": True
        }
        return result

    except Exception as e:
        logger.error(f"AI classification failed: {e}")
        # Re-raise so _classify_with_retry_v2 can retry with back-off.
        # Callers that need a fallback (fetch_and_process_news) get None after
        # all retries are exhausted, and handle it via _make_raw_doc.
        raise


async def generate_daily_brief_ai(items: list, date: str) -> dict:
    """Generate a daily intelligence brief using AI"""
    import uuid
    from datetime import datetime, timezone

    items_summary = "\n".join([
        f"- [{item.get('severity', 'medium').upper()}] [{item.get('state', 'NER')}] {item.get('title', '')}: {item.get('ai_summary', '')}"
        for item in items[:30]
    ])

    try:
        client = get_client()
        response = await client.chat.completions.create(
            model=MODEL,
            max_tokens=1500,
            temperature=0.0,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": BRIEF_PROMPT},
                {
                    "role": "user",
                    "content": f"Generate a Daily Intelligence Brief for {date} based on these intelligence items:\n\n{items_summary}",
                },
            ],
        )


        response_text = response.choices[0].message.content or ""
        json_start = response_text.find('{')
        json_end = response_text.rfind('}') + 1
        if json_start >= 0 and json_end > json_start:
            brief_data = json.loads(response_text[json_start:json_end])
        else:
            raise ValueError("No JSON in response")

        return {
            "id": str(uuid.uuid4()),
            "date": date,
            "key_developments": brief_data.get("key_developments", []),
            "state_highlights": brief_data.get("state_highlights", {}),
            "cross_border_insights": brief_data.get("cross_border_insights", ""),
            "analyst_summary": brief_data.get("analyst_summary", ""),
            "generated_at": datetime.now(timezone.utc).isoformat()
        }

    except Exception as e:
        logger.error(f"AI brief generation failed: {e}")
        raise
