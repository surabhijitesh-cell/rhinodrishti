import re
import functools
import logging
from datetime import datetime, timezone

from llm_client import get_client, MODEL
from region_packs import pack

logger = logging.getLogger(__name__)

# ============================================================
# STAGE 1: HARD FILTER (Rule-based noise rejection)
# ============================================================

# Keywords that need WORD BOUNDARY matching (short/ambiguous terms)
# These use regex \b...\b to avoid matching inside other words
REJECT_WORD_BOUNDARY = [
    r'\bipl\b', r'\bodi\b', r'\bt20\b', r'\bicc\b', r'\bisl\b',
    r'\bf1\b', r'\blbw\b',
]

# Keywords that use simple substring matching (long enough to be unambiguous)
REJECT_SUBSTRING = [
    # Cricket
    'cricket', 'cricketer', 'bcci', 'test match', 'wicket', 'batsman',
    'bowler', 'batting average', 'bowling figures', 'innings defeat',
    'world cup cricket', 'indian premier league',
    # IPL teams (full names only)
    'mumbai indians', 'chennai super kings', 'royal challengers bengaluru',
    'royal challengers bangalore', 'kolkata knight riders',
    'sunrisers hyderabad', 'rajasthan royals', 'delhi capitals',
    'punjab kings', 'lucknow super giants', 'gujarat titans',
    # Football
    'premier league', 'la liga', 'champions league', 'goalkeeper',
    'midfielder', 'striker', 'chelsea', 'real madrid',
    'liverpool fc', 'tottenham', 'serie a football',
    'fc barcelona', 'barcelona fc',
    # Other Sports
    'tennis', 'wimbledon', 'olympics', 'badminton championship',
    'kabaddi', 'hockey league', 'pro kabaddi', 'asian games medal',
    'commonwealth games', 'formula 1', 'grand prix', 'boxing match',
    'wrestling championship',
    # Entertainment
    'bollywood', 'tollywood', 'kollywood', 'movie review', 'box office',
    'film review', 'celebrity gossip', 'trailer launch', 'ott release',
    'bigg boss', 'reality show', 'tv serial', 'web series review',
    # Lifestyle
    'recipe', 'fashion week', 'beauty tips', 'skincare routine',
    'makeup tutorial', 'horoscope', 'astrology', 'zodiac',
    'lottery result', 'lottery winner', 'teer result',
    'divorce settlement', 'dating app',
    # Education spam
    'upsc coaching', 'coaching institute', 'admission open',
    # General irrelevant
    'game show', 'quiz show', 'crossword puzzle', 'sudoku',
    'stock market tip', 'mutual fund', 'crypto price', 'bitcoin price',
]

# Security signals for any region; region_packs add their own (REGION_ACCEPT_KEYWORDS).
COMMON_ACCEPT_KEYWORDS = [
    # ============================================================
    # A. INSURGENCY / MILITANCY
    # ============================================================
    'insurgent', 'insurgency', 'militant', 'militancy', 'separatist', 'rebel', 'extremist',
    'pla',
    'cadre', 'underground outfit',
    'ambush', 'encounter', 'gunfight', 'firing', 'ied', 'landmine', 'bomb blast',
    'grenade', 'explosive recovered', 'arms cache', 'arms recovery',
    'ceasefire', 'surrender', 'recruitment drive', 'extortion', 'abduct', 'kidnap',
    'terror', 'terrorist', 'terror attack', 'sleeper cell',

    # ============================================================
    # B. MILITARY / SECURITY FORCES
    # ============================================================
    'military', 'army', 'navy', 'air force', 'defence', 'defense', 'weapon', 'ammunition',
    'missile', 'artillery', 'tank', 'warship', 'fighter jet', 'helicopter gunship',
    'bsf', 'crpf', 'itbp', 'ssb', 'nsg', 'marcos', 'para sf', 'cobra',
    'pla army',
    'security forces', 'paramilitary', 'special forces',

    # ============================================================
    # C. BORDER / CROSS-BORDER
    # ============================================================
    'border', 'infiltration', 'cross-border', 'smuggling', 'trafficking', 'narcotics',
    'drug bust', 'heroin', 'methamphetamine', 'opium', 'poppy cultivation',
    'arms haul', 'weapon seizure', 'illegal immigration', 'illegal immigrant',
    'deportation', 'refugee', 'fencing', 'border outpost',
    'chinese incursion', 'lac',

    # ============================================================
    # D. COMMUNAL / ETHNIC TENSION
    # ============================================================
    'communal', 'communal tension', 'riot', 'mob lynch', 'lynching', 'curfew',
    'section 144', 'prohibitory order', 'ethnic clash', 'tribal clash',
    'inter-community', 'land dispute', 'caa', 'nrc',
    'mob attack',

    # ============================================================
    # E. POLITICAL UNREST
    # ============================================================
    'protest', 'bandh', 'hartal', 'blockade', 'agitation', 'rally',
    'gherao', 'dharna', 'self-immolation', 'sit-in', 'stone pelting',
    'lathi charge', 'tear gas', 'police firing', 'election violence',
    'booth capture', 'no-confidence', 'defection', 'coalition crisis',
    'governor rule', "president's rule",

    # ============================================================
    # F. NATURAL DISASTERS
    # ============================================================
    'earthquake', 'tremor', 'seismic', 'landslide', 'landslip', 'mudslide',
    'flood', 'flash flood', 'deluge', 'inundation', 'inundated', 'cloudburst',
    'cyclone', 'storm surge', 'hailstorm', 'thunderstorm', 'lightning strike',
    'avalanche', 'glacial lake', 'glof', 'glacial lake outburst',
    'river breach', 'embankment breach', 'erosion', 'displacement',
    'relief camp', 'evacuation', 'disaster',

    # ============================================================
    # G. EXTREME WEATHER
    # ============================================================
    'heatwave', 'cold wave', 'drought', 'monsoon failure', 'excess rain',
    'deficit rain', 'snowfall heavy', 'hailstorm', 'squall', 'depression weather',
    'low pressure', 'imd warning', 'red alert', 'orange alert',
    "nor'wester", 'kalbaisakhi', 'extreme weather',

    # ============================================================
    # H. INFRASTRUCTURE IMPACT
    # ============================================================
    'bridge collapse', 'road cave', 'tunnel collapse', 'highway block',
    'national highway block',
    'railway derail', 'train derail', 'track damage', 'station closed',
    'airport closure', 'flight cancel', 'power outage', 'blackout',
    'grid failure', 'water supply', 'pipeline burst',
    'internet shutdown', 'mobile network down', 'tower attack',
    'dam release', 'hydroelectric',

    # ============================================================
    # I. FINANCIAL / ECONOMIC
    # ============================================================
    'gst evasion', 'revenue loss', 'budget cut', 'bank fraud', 'scam crore',
    'ponzi', 'chit fund', 'npa', 'loan default', 'msme crisis',
    'industrial shutdown', 'factory close', 'mass layoff',
    'oil refinery',
    'plantation crisis', 'gi tag', 'export ban', 'fuel price hike',
    'illegal mining', 'coal mining', 'sand mafia', 'stone quarry',

    # ============================================================
    # J. HEALTH / BIOSECURITY
    # ============================================================
    'outbreak', 'epidemic', 'pandemic', 'h5n1', 'bird flu', 'swine flu',
    'encephalitis', 'malaria outbreak', 'dengue', 'cholera', 'measles',
    'african swine fever', 'asf outbreak', 'foot and mouth', 'anthrax',
    'zoonotic', 'quarantine', 'hospital overflow', 'health emergency',

    # ============================================================
    # K. CYBER / INFO OPS
    # ============================================================
    'cyber attack', 'cyberattack', 'ransomware', 'data breach', 'phishing',
    'deepfake', 'disinformation', 'fake news', 'propaganda', 'misinformation',
    'social media ban', 'vpn ban', 'dark web', 'crypto fraud', 'cyber espionage',
    'espionage', 'intelligence agency',

    # ============================================================
    # L. WILDLIFE / ENVIRONMENT
    # ============================================================
    'poaching', 'tiger poach', 'elephant poach',
    'man-animal conflict', 'illegal logging', 'timber smuggling',
    'oil spill', 'gas leak',

    # ============================================================
    # M. CHINA / GEOPOLITICAL
    # ============================================================
    'china', 'pla china', 'beijing', 'xi jinping', 'tibet', 'lhasa',
    'cpec', 'bri belt road', 'galwan',
    'pangong', 'g20', 'quad',
    'asean', 'bimstec',

    # ============================================================
    # N. STRATEGIC / GENERAL SECURITY
    # ============================================================
    'nuclear', 'submarine', 'aircraft carrier', 'radar', 'surveillance',
    'drone', 'uav', 'diplomatic', 'sanctions', 'treaty',
]
HARD_ACCEPT_KEYWORDS = COMMON_ACCEPT_KEYWORDS + pack.REGION_ACCEPT_KEYWORDS

GEO_RELEVANT = pack.GEO_RELEVANT  # region data: region_packs/

# Pre-compile word-boundary patterns for efficiency
_COMPILED_WB_PATTERNS = [re.compile(p, re.IGNORECASE) for p in REJECT_WORD_BOUNDARY]


_KW_CACHE = {}


def _kw_matcher(keywords):
    """(whole-word regex or None, non-ASCII keyword list) per keyword list; compiled once."""
    hit = _KW_CACHE.get(id(keywords))
    if hit and hit[0] is keywords:
        return hit[1], hit[2]
    ascii_kws, other = [], []
    for kw in keywords:
        k = kw.lower()
        (ascii_kws if re.fullmatch(r"[a-z0-9 -]+", k) else other).append(k)
    rx = None
    if ascii_kws:
        alts = "|".join(re.escape(k) for k in sorted(set(ascii_kws), key=len, reverse=True))
        rx = re.compile(r"\b(?:" + alts + r")\b", re.IGNORECASE)
    _KW_CACHE[id(keywords)] = (keywords, rx, other)
    return rx, other


def keyword_hits(text_lower: str, keywords) -> list:
    """Keywords found in text: whole-word for ASCII keywords (so 'pla' won't hit 'place'),
    plain substring for non-ASCII scripts where word boundaries are unreliable."""
    rx, other = _kw_matcher(keywords)
    hits = list(dict.fromkeys(m.group(0).lower() for m in rx.finditer(text_lower))) if rx else []
    hits.extend(k for k in other if k in text_lower)
    return hits


@functools.lru_cache(maxsize=4096)
def _single_matcher(kw):
    k = kw.lower()
    if re.fullmatch(r"[a-z0-9 -]+", k):
        return re.compile(chr(92) + "b" + re.escape(k) + chr(92) + "b", re.IGNORECASE)
    return None


def word_in(text_lower: str, kw: str) -> bool:
    """One keyword, same rules as keyword_hits (for dynamic keyword lists)."""
    rx = _single_matcher(kw)
    return bool(rx.search(text_lower)) if rx else kw.lower() in text_lower


def has_keyword(text_lower: str, keywords) -> bool:
    return bool(keyword_hits(text_lower, keywords))


def _check_reject(text: str) -> str:
    """Check if text matches any reject pattern. Returns matched keyword or empty string."""
    text_lower = text.lower()
    # Substring matches (long, unambiguous keywords)
    hits = keyword_hits(text_lower, REJECT_SUBSTRING)
    if hits:
        return hits[0]
    # Word-boundary matches (short, ambiguous keywords)
    for pattern in _COMPILED_WB_PATTERNS:
        if pattern.search(text):
            return pattern.pattern
    return ""


def hard_filter(article: dict) -> tuple:
    """
    STAGE 1: Rule-based hard filter.
    Returns: (pass: bool, reason: str)
    
    REJECT runs on BOTH title AND content, and runs FIRST before any accept logic.
    This ensures sports/entertainment/lifestyle never leaks through regardless of source.
    """
    title = (article.get("title", "") or "").lower()
    content = (article.get("raw_content", "") or article.get("description", "") or "").lower()
    source_region = (article.get("region", "") or "").lower()
    text = f"{title} {content[:500]}"

    # RULE 1: Hard reject on title OR content — runs FIRST, no exceptions
    reject_match = _check_reject(title)
    if reject_match:
        return False, f"hard_reject_title:{reject_match}"
    reject_match = _check_reject(content[:800])
    if reject_match:
        return False, f"hard_reject_content:{reject_match}"

    # RULE 2: Bangladesh/Myanmar feeds always accepted (after reject check)
    if source_region in pack.ALWAYS_ACCEPT_SOURCE_REGIONS:
        return True, "source_region_relevant"

    # RULE 3: Hard accept on security signals
    hits = keyword_hits(text, HARD_ACCEPT_KEYWORDS)
    if hits:
        return True, f"hard_accept:{hits[0]}"

    # RULE 4: Geographic relevance
    hits = keyword_hits(text, GEO_RELEVANT)
    if hits:
        return True, f"geo_relevant:{hits[0]}"

    # RULE 5: NER sources accepted by default (only after passing reject check)
    if source_region in pack.HOME_SOURCE_REGIONS:
        return True, "ner_source"

    # RULE 6: National/international with no signals -> reject
    if source_region in ("india", "international"):
        return False, "no_relevance_signal"

    # RULE 7: Unknown/empty region (bulk backlog items without region metadata).
    # Fail-open: pass to Stage 1 Gemini which can judge relevance semantically.
    # Only pure-reject items (sports/entertainment) are already dead at RULE 1.
    if not source_region:
        return True, "no_region_failopen"

    return False, "no_match"


# ============================================================
# LANGUAGE DETECTION
# ============================================================

def detect_language(text: str) -> str:
    """Detect language via character analysis."""
    if not text:
        return "en"
    bengali_chars = len(re.findall(r'[\u0980-\u09FF]', text))
    hindi_chars = len(re.findall(r'[\u0900-\u097F]', text))
    assamese_chars = len(re.findall(r'[\u09F0\u09F1]', text))
    total_chars = len(text)
    if total_chars == 0:
        return "en"
    if assamese_chars > 0 and bengali_chars > total_chars * 0.15:
        return "as"
    elif bengali_chars > total_chars * 0.15:
        return "bn"
    elif hindi_chars > total_chars * 0.15:
        return "hi"
    return "en"


async def translate_to_english(text: str, source_lang: str, emergent_key: str = "") -> tuple:
    """
    Translate non-English text to English using Claude.
    Returns: (translated_text, confidence_score 0-100)
    Note: emergent_key parameter kept for backward compatibility but is no longer used.
    """
    if source_lang == "en" or not text or len(text.strip()) < 10:
        return text, 100

    lang_names = {"bn": "Bengali", "hi": "Hindi", "as": "Assamese"}
    lang_name = lang_names.get(source_lang, "Unknown")
    system_prompt = (
        f"You are a precise translator. Translate the following {lang_name} text to English. "
        f"Preserve all proper nouns, place names, organization names, and military terms. "
        f"Return ONLY the translation, nothing else. If text is already English, return as-is."
    )

    try:
        client = get_client()
        response = await client.chat.completions.create(
            model=MODEL,
            max_tokens=800,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": text[:3000]},
            ],
        )
        translated = response.choices[0].message.content.strip()

        english_ratio = len(re.findall(r'[a-zA-Z]', translated)) / max(len(translated), 1)
        confidence = min(100, int(english_ratio * 120))

        if confidence < 50:
            logger.warning(f"Low translation confidence ({confidence}), retrying...")
            response2 = await client.chat.completions.create(
                model=MODEL,
                max_tokens=800,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": text[:3000]},
                    {"role": "assistant", "content": translated},
                    {
                        "role": "user",
                        "content": f"Please translate this {lang_name} text to clear English. Output ONLY the English translation:\n\n{text[:2000]}",
                    },
                ],
            )
            translated = response2.choices[0].message.content.strip()
            english_ratio = len(re.findall(r'[a-zA-Z]', translated)) / max(len(translated), 1)
            confidence = min(100, int(english_ratio * 120))

        return translated, confidence

    except Exception as e:
        logger.error(f"Translation failed for {lang_name}: {e}")
        return text, 0


# ============================================================
# FULL FILTER PIPELINE
# ============================================================

async def run_filter_pipeline(article: dict, emergent_key: str = "") -> dict:
    """
    Run the complete 2-stage filter pipeline on an article.
    
    Returns dict with:
      - passed: bool
      - reason: str
      - language: str
      - translated_title: str (if translated)
      - translated_content: str (if translated)
    """
    result = {
        "passed": False,
        "reason": "",
        "language": "en",
        "translated_title": None,
        "translated_content": None,
    }

    # Stage 1: Hard filter
    passed, reason = hard_filter(article)
    result["reason"] = reason

    if not passed:
        result["passed"] = False
        return result

    result["passed"] = True

    # Language detection & translation (pre-process before AI)
    title = article.get("title", "") or ""
    content = article.get("raw_content", "") or article.get("description", "") or ""
    combined = f"{title} {content[:200]}"
    lang = detect_language(combined)
    result["language"] = lang

    if lang != "en" and emergent_key:
        # Translate title
        translated_title, t_conf = await translate_to_english(title, lang, emergent_key)
        if t_conf >= 40:
            result["translated_title"] = translated_title

        # Translate content snippet for AI classification
        translated_content, c_conf = await translate_to_english(content[:2000], lang, emergent_key)
        if c_conf >= 40:
            result["translated_content"] = translated_content

    return result
