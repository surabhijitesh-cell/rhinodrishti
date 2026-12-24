"""Source Credibility score and Go-Quiet check: pure logic only, no DB or AI."""
from datetime import datetime, timedelta, timezone

import source_signals as ss

NOW = datetime(2026, 12, 25, 12, tzinfo=timezone.utc)


# ── Credibility ──────────────────────────────────────────────────────────────

def test_many_ratings_but_few_stories_gives_no_score():
    assert ss.credibility_score(n_ratings=50, rating_sum=250, kept=5, corroborated=5)[0] is None
    assert ss.credibility_score(n_ratings=7, rating_sum=40, kept=50, corroborated=30)[0] is None


def test_too_little_data_gives_no_score():
    score, avg, rate = ss.credibility_score(n_ratings=3, rating_sum=15, kept=4, corroborated=4)
    assert score is None and avg == 5 and rate == 1
    assert ss.band_for(score) == "insufficient"


def test_well_rated_and_confirmed_source_scores_high():
    score, _, _ = ss.credibility_score(n_ratings=200, rating_sum=1100, kept=100, corroborated=60)
    assert score >= 85 and ss.band_for(score) == "high"


def test_badly_rated_unconfirmed_source_scores_low():
    score, _, _ = ss.credibility_score(n_ratings=200, rating_sum=260, kept=100, corroborated=2)
    assert score < 40 and ss.band_for(score) == "low"


def test_few_ratings_are_pulled_towards_neutral():
    few, _, _ = ss.credibility_score(n_ratings=10, rating_sum=55, kept=20, corroborated=5)
    many, _, _ = ss.credibility_score(n_ratings=500, rating_sum=2750, kept=20, corroborated=5)
    assert few < many


def test_score_stays_within_0_to_100():
    for args in [(1000, 6000, 1000, 1000), (1000, 1000, 1000, 0), (10, 10, 10, 0)]:
        score, _, _ = ss.credibility_score(*args)
        assert 0 <= score <= 100


# ── Go-Quiet ─────────────────────────────────────────────────────────────────

def _stamps(per_day: list[int]):
    """per_day[0] = last 24 h. Spreads each day's stories inside its window."""
    out = []
    for day, n in enumerate(per_day):
        for i in range(n):
            out.append(NOW - timedelta(days=day, hours=1 + i * 20 / max(n, 1)))
    return out


def test_day_counts_bucket_by_rolling_24h():
    counts = ss.day_counts(_stamps([2, 5, 0, 7]), NOW, 3)
    assert counts == [2, 5, 0, 7]


def test_busy_source_that_drops_is_quiet():
    counts = [1] + [20] * 14
    assert ss.quiet_verdict(counts) == (20, 1)


def test_normal_day_is_not_quiet():
    assert ss.quiet_verdict([12] + [20] * 14) is None


def test_small_source_never_alerts():
    assert ss.quiet_verdict([0] + [3] * 14) is None


def test_one_busy_day_does_not_make_a_source_busy():
    # usual is the median, so a single spike does not inflate it
    assert ss.quiet_verdict([0] + [100] + [1] * 13) is None


def test_too_little_history_never_alerts():
    assert ss.quiet_verdict([0] + [20] * 5) is None


def test_health_key_mapping():
    tg = {"meghupdates": "Megh Updates"}
    assert ss.health_key_for("t.me/MeghUpdates", tg) == ["telegram:Megh Updates"]
    assert ss.health_key_for("t.me/unknown", tg) == []
    assert ss.health_key_for("X/Twitter - @abc", tg) == ["apify:twitter"]
    assert ss.health_key_for("NE Now", tg)[0] == "rss:NE Now"


def test_our_own_fetch_failure_is_not_silence():
    ok = {"kind": "rss", "last_success": (NOW - timedelta(hours=1)).isoformat()}
    assert ss.collection_ok(ok, NOW)
    recent_error = {**ok, "last_error_at": (NOW - timedelta(hours=3)).isoformat()}
    assert not ss.collection_ok(recent_error, NOW)
    stale = {"kind": "rss", "last_success": (NOW - timedelta(hours=30)).isoformat()}
    assert not ss.collection_ok(stale, NOW)
    assert not ss.collection_ok(None, NOW)
