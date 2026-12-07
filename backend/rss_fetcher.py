import feedparser
import httpx
import logging
import asyncio
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
from region_packs import pack

logger = logging.getLogger(__name__)

# ============================================================
# RSS SOURCES - Comprehensive list for NER intelligence monitoring
# ============================================================

RSS_SOURCES = pack.RSS_SOURCES  # region data: region_packs/

def get_sources_by_priority(priority: str) -> list:
    """Get RSS sources filtered by priority tier, including custom DB feeds."""
    import asyncio
    all_sources = list(RSS_SOURCES)
    try:
        from shared import db
        loop = asyncio.get_event_loop()
        if loop.is_running():
            # We're inside an async context — use the sync helper
            return [s for s in all_sources if s.get("priority") == priority]
        else:
            custom = loop.run_until_complete(db.custom_rss_feeds.find({"active": True}, {"_id": 0}).to_list(200))
            all_sources.extend(custom)
    except Exception:
        pass
    return [s for s in all_sources if s.get("priority") == priority]


async def get_all_sources_async() -> list:
    """Get all RSS sources including custom feeds from DB."""
    from shared import db
    all_sources = list(RSS_SOURCES)
    try:
        custom = await db.custom_rss_feeds.find({"active": True}, {"_id": 0}).to_list(200)
        all_sources.extend(custom)
    except Exception:
        pass
    return all_sources


# ============================================================
# NER + Border Keywords (English, Bengali, Assamese transliterated)
# ============================================================

NER_KEYWORDS_EN = pack.NER_KEYWORDS_EN  # region data: region_packs/

# Bengali/Assamese transliterated keywords for local language sources
NER_KEYWORDS_LOCAL = pack.NER_KEYWORDS_LOCAL  # region data: region_packs/

# Combine all keywords
ALL_KEYWORDS = NER_KEYWORDS_EN + NER_KEYWORDS_LOCAL

executor = ThreadPoolExecutor(max_workers=6)


FEED_DOWNLOAD_TIMEOUT = 20   # seconds to download one feed
FEED_OVERALL_TIMEOUT = 60    # hard cap per feed, however it hangs
_FEED_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept": "application/rss+xml, application/xml, text/xml, */*",
}


def parse_feed(source: dict) -> list:
    """Parse a single RSS feed (blocking operation). Raises on download failure."""
    # Download with a real timeout (feedparser.parse(url) has none), then parse the bytes.
    with httpx.Client(timeout=FEED_DOWNLOAD_TIMEOUT, follow_redirects=True,
                      headers=_FEED_HEADERS) as http:
        resp = http.get(source["url"])
        resp.raise_for_status()
        content = resp.content
    try:
        feed = feedparser.parse(content)
        articles = []

        for entry in feed.entries[:25]:
            title = entry.get("title", "")
            description = entry.get("description", "") or entry.get("summary", "")
            link = entry.get("link", "")

            # Parse published date
            published = entry.get("published_parsed") or entry.get("updated_parsed")
            if published:
                try:
                    pub_dt = datetime(*published[:6], tzinfo=timezone.utc)
                    published_at = pub_dt.isoformat()
                except (ValueError, TypeError):
                    published_at = datetime.now(timezone.utc).isoformat()
            else:
                published_at = datetime.now(timezone.utc).isoformat()

            articles.append({
                "title": title,
                "source": source["name"],
                "source_url": link,
                "published_at": published_at,
                "raw_content": description[:5000],
                "description": description[:2000],
                "language": source.get("language", "en"),
                "category": source.get("category", "general"),
                "region": source.get("region", "Unknown"),
            })

        logger.info(f"Parsed {len(articles)} articles from {source['name']}")
        return articles

    except Exception as e:
        logger.error(f"Failed to parse {source['name']} ({source['url']}): {e}")
        return []


def fetch_feed_outcome(source: dict) -> dict:
    """Blocking: {"articles": [...], "error": None | str} — never raises."""
    try:
        return {"articles": parse_feed(source), "error": None}
    except Exception as e:
        logger.error(f"Failed to download {source['name']} ({source['url']}): {e}")
        return {"articles": [], "error": f"{type(e).__name__}: {e}"[:300]}


def is_ner_relevant(article: dict, dynamic_keyword_weights: list = None) -> bool:
    """Check if article is relevant to NER intelligence monitoring.
    
    Uses dynamic keywords if available, falls back to static list.
    For Bangladesh/Myanmar-specific feeds, all content is considered relevant.
    For Indian national/international feeds, keyword matching is applied.
    """
    region = article.get("region", "")
    category = article.get("category", "")

    # All content from Bangladesh and Myanmar feeds is relevant
    if category in ("bangladesh", "myanmar") or region in ("Bangladesh", "Myanmar"):
        return True

    # All content from NER regional feeds is relevant
    if category == "regional" or region in ("NER", "Meghalaya", "Manipur", "Assam",
                                             "Nagaland", "Mizoram", "Tripura",
                                             "Arunachal Pradesh", "Sikkim"):
        return True

    # For national/international sources, apply keyword filtering
    text = f"{article.get('title', '')} {article.get('raw_content', '')}".lower()
    
    # Use dynamic keywords if available (weighted matching)
    if dynamic_keyword_weights:
        from keyword_engine import score_article_against_keywords
        score = score_article_against_keywords(article, dynamic_keyword_weights)
        if score > 5:
            return True
    
    # Fallback to static keywords
    from intelligence_filter import has_keyword
    return has_keyword(text, ALL_KEYWORDS)


async def fetch_all_feeds(progress_callback=None, sources=None, dynamic_keyword_weights=None, db=None) -> list:
    """Fetch and filter articles from RSS sources.
    If sources is provided, only those sources are fetched.
    If dynamic_keyword_weights is provided, uses them for relevance matching.
    If db is provided, each feed's success/error is recorded in source_health."""
    loop = asyncio.get_event_loop()
    all_articles = []
    if sources:
        active_sources = sources
    else:
        active_sources = await get_all_sources_async()

    source_summary = {}
    for i, source in enumerate(active_sources):
        source_name = source["name"]
        if progress_callback:
            await progress_callback(i, len(active_sources), source_name)
        
        try:
            outcome = await asyncio.wait_for(
                loop.run_in_executor(executor, fetch_feed_outcome, source), FEED_OVERALL_TIMEOUT)
        except Exception as e:
            err = f"{type(e).__name__}: {e}" if str(e) else type(e).__name__
            logger.error(f"Feed fetch error for {source_name}: {err}")
            outcome = {"articles": [], "error": err}
        if outcome["error"]:
            source_summary[source_name] = {"fetched": 0, "relevant": 0, "error": outcome["error"]}
            if db is not None:
                from source_health import record_error
                await record_error(db, "rss", source_name, outcome["error"])
            continue
        result = outcome["articles"]

        relevant = [a for a in result if is_ner_relevant(a, dynamic_keyword_weights)]
        all_articles.extend(relevant)
        source_summary[source_name] = {"fetched": len(result), "relevant": len(relevant)}
        if db is not None:
            from source_health import record_success
            await record_success(db, "rss", source_name, len(result))

    if progress_callback:
        await progress_callback(len(active_sources), len(active_sources), "Complete")

    logger.info("=== RSS Fetch Summary ===")
    for name, stats in source_summary.items():
        if "error" in stats:
            logger.info(f"  {name}: ERROR - {stats['error'][:80]}")
        else:
            logger.info(f"  {name}: {stats['fetched']} fetched, {stats['relevant']} relevant")
    logger.info(f"Total relevant articles: {len(all_articles)}")

    return all_articles
