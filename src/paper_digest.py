"""Unified lightweight CLI for the daily paper digest pipeline (v2).

Subcommands:
  fetch     Fetch unseen candidates into 3 buckets (core_top_venue, core_recent, frontier_signals) with Tier 1/2 tagging.
  verify    Pre-send dedup gate: fail if any selected paper/news item was already sent or duplicated.
  fulltext  Download PDFs / ar5iv HTML for selected paper IDs and extract readable full text.
  record    Record delivered papers & news into state/seen_papers.json and auto-delete temporary PDFs.
  cleanup   Manually delete cached fulltext PDFs and extracted text files.
  sync-gmail Sync previously emailed papers/news from Gmail Sent box into seen_papers.json.
  config    Print resolved runtime config (including recipient from config.local.yaml if present).
"""

from __future__ import annotations

import argparse
import asyncio
import difflib
import html
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import httpx
import yaml
from pypdf import PdfReader

from src.sources import (
    USER_AGENT,
    PaperCandidate,
    fetch_arxiv,
    fetch_crossref,
    fetch_github_trending_repos,
    fetch_hf_daily_papers,
    fetch_hn_stories,
    fetch_openalex,
    fetch_usenix_security,
    make_canonical_id,
    match_top_venue,
    normalize_arxiv_id,
    normalize_doi,
    normalize_title,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_UPLOAD_LOCAL_CONFIG = Path("/home/antigravity/upload/config.local.yaml")


def load_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def resolve_today(cfg: dict[str, Any]) -> date:
    """Resolve today's date in the configured profile timezone (default Asia/Shanghai)."""
    tz_name = str((cfg.get("profile") or {}).get("timezone") or "Asia/Shanghai").strip()
    if tz_name:
        try:
            return datetime.now(ZoneInfo(tz_name)).date()
        except ZoneInfoNotFoundError:
            pass
    return date.today()


def _env_tag_for_profile(profile_id: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", profile_id).strip("_").upper()


def load_config(config_path: Path | None = None, profile: str | None = None) -> dict[str, Any]:
    if config_path is not None:
        base_path = config_path
    elif profile and profile.strip() and profile.strip().lower() != "default":
        base_path = PROJECT_ROOT / "profiles" / profile.strip() / "config.yaml"
    else:
        base_path = PROJECT_ROOT / "config.yaml"

    cfg = load_yaml(base_path)
    profile_id = str((cfg.get("profile") or {}).get("id") or (profile or "")).strip()
    is_named_profile = bool(profile_id and profile_id.lower() != "default")
    env_tag = _env_tag_for_profile(profile_id) if is_named_profile else ""

    local_sources: list[str] = []
    local_cfg: dict[str, Any] = {}

    candidate_paths: list[Path] = []
    if is_named_profile:
        prof_env_path = os.environ.get(f"DIGEST_{env_tag}_LOCAL_CONFIG", "").strip()
        if prof_env_path:
            candidate_paths.append(Path(prof_env_path))
        env_local_path = os.environ.get("DIGEST_LOCAL_CONFIG", "").strip()
        if env_local_path:
            candidate_paths.append(Path(env_local_path))
        candidate_paths.append(base_path.parent / "config.local.yaml")
        candidate_paths.append(PROJECT_ROOT / f"config.{profile_id}.local.yaml")
        candidate_paths.append(DEFAULT_UPLOAD_LOCAL_CONFIG.parent / f"config.{profile_id}.local.yaml")
    else:
        env_local_path = os.environ.get("DIGEST_LOCAL_CONFIG", "").strip()
        if env_local_path:
            candidate_paths.append(Path(env_local_path))
        candidate_paths.append(base_path.parent / "config.local.yaml")
        candidate_paths.append(DEFAULT_UPLOAD_LOCAL_CONFIG)

    for cand in candidate_paths:
        if cand.is_file():
            loaded = load_yaml(cand)
            if isinstance(loaded, dict) and loaded:
                local_cfg = loaded
                local_sources.append(str(cand))
                break

    email_cfg = dict(local_cfg.get("email") or {})
    if is_named_profile:
        rec_var = f"DIGEST_{env_tag}_RECIPIENT"
        sub_var = f"DIGEST_{env_tag}_SUBJECT_PREFIX"
        acc_var = f"DIGEST_{env_tag}_GMAIL_ACCOUNT"
    else:
        rec_var = "DIGEST_RECIPIENT"
        sub_var = "DIGEST_SUBJECT_PREFIX"
        acc_var = "DIGEST_GMAIL_ACCOUNT"

    if os.environ.get(rec_var, "").strip():
        email_cfg["recipient"] = os.environ[rec_var].strip()
        local_sources.append(f"env:{rec_var}")
    if os.environ.get(sub_var, "").strip():
        email_cfg["subject_prefix"] = os.environ[sub_var].strip()
        local_sources.append(f"env:{sub_var}")
    if os.environ.get(acc_var, "").strip():
        email_cfg["gmail_account"] = os.environ[acc_var].strip()
        local_sources.append(f"env:{acc_var}")
    if email_cfg:
        local_cfg["email"] = email_cfg

    if os.environ.get("OPENALEX_API_KEY", "").strip():
        local_cfg["openalex_api_key"] = os.environ["OPENALEX_API_KEY"].strip()
        local_sources.append("env:OPENALEX_API_KEY")

    cfg["local"] = local_cfg
    cfg["local_sources"] = local_sources
    cfg["_config_path"] = str(base_path)
    return cfg


def load_seen_state(state_path: Path) -> dict[str, Any]:
    if not state_path.exists():
        return {"version": 1, "papers": []}
    with state_path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def normalize_main_title(title: str) -> str:
    """Normalize the part before ':' (or full title) to catch subtitle tweaks across versions."""
    head = (title or "").split(":", 1)[0]
    return normalize_title(head)


def normalize_url(url: str | None) -> str:
    if not url:
        return ""
    cleaned = url.strip().lower()
    cleaned = re.sub(r"^https?://(www\.)?", "", cleaned)
    return cleaned.rstrip("/")


SeenIndex = tuple[set[str], set[str], set[str], set[str], set[str], set[str]]


def build_seen_index(state: dict[str, Any]) -> SeenIndex:
    ids: set[str] = set()
    dois: set[str] = set()
    arxivs: set[str] = set()
    titles: set[str] = set()
    main_titles: set[str] = set()
    urls: set[str] = set()
    for p in state.get("papers", []):
        if p.get("id"):
            ids.add(str(p["id"]).lower())
        doi = normalize_doi(p.get("doi"))
        if doi:
            dois.add(doi)
        aid = normalize_arxiv_id(p.get("arxiv_id") or p.get("id"))
        if aid:
            arxivs.add(aid)
        nt = normalize_title(p.get("title", ""))
        if nt:
            titles.add(nt)
        mt = normalize_main_title(p.get("title", ""))
        if len(mt) >= 18:
            main_titles.add(mt)
        nu = normalize_url(p.get("url"))
        if nu:
            urls.add(nu)
    return ids, dois, arxivs, titles, main_titles, urls


def is_seen(paper: PaperCandidate, seen_index: SeenIndex) -> bool:
    ids, dois, arxivs, titles, main_titles, urls = seen_index
    if paper.id and paper.id.lower() in ids:
        return True
    if paper.doi and normalize_doi(paper.doi) in dois:
        return True
    if paper.arxiv_id and normalize_arxiv_id(paper.arxiv_id) in arxivs:
        return True
    nu = normalize_url(paper.url)
    if nu and nu in urls:
        return True
    nt = normalize_title(paper.title)
    if nt:
        if nt in titles:
            return True
        mt = normalize_main_title(paper.title)
        if len(mt) >= 18 and mt in main_titles:
            return True
        for seen_t in titles:
            shorter = min(len(nt), len(seen_t))
            longer = max(len(nt), len(seen_t))
            if shorter >= 36 and (nt.startswith(seen_t) or seen_t.startswith(nt)):
                return True
            if abs(len(nt) - len(seen_t)) <= max(16, int(longer * 0.25)):
                if difflib.SequenceMatcher(None, nt, seen_t).ratio() >= 0.86:
                    return True
    return False


def _clean_digest_heading(raw_title: str) -> str:
    text = html.unescape(re.sub(r"<[^>]+>", "", raw_title or ""))
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"^(?:【方法迁移】|\[方法迁移\])\s*", "", text)
    # Strip trailing parenthetical short alias like "（R2D2）" or "(SLaFE)" so canonical title matches Crossref/arXiv
    text = re.sub(r"\s*(?:（[^）]{1,24}）|\([A-Za-z0-9_\-]{2,18}\))\s*$", "", text).strip()
    return text


def parse_gmail_digest_messages(raw_output: str) -> list[dict[str, str]]:
    """Extract delivered paper cards and frontier news items from `gmail readonly read` output."""
    if not raw_output:
        return []

    blocks = re.split(r"(?=^--- Message \d+ ---$)", raw_output, flags=re.M)
    items: list[dict[str, str]] = []

    card_re = re.compile(
        r"<h3[^>]*>\s*\d+\.\s*(.*?)</h3>(.*?)(?=<h[23]\b|^--- Message \d+ ---|\Z)",
        re.S | re.I | re.M,
    )
    meta_li_re = re.compile(r"<li[^>]*>(.*?)</li>", re.S | re.I)
    href_re = re.compile(r'<a[^>]+href="(https?://[^"]+)"[^>]*>(.*?)</a>', re.S | re.I)
    news_re = re.compile(
        r"<li[^>]*>\s*<strong[^>]*>\s*<a[^>]+href=\"(https?://[^\"]+)\"[^>]*>(.*?)</a>\s*</strong>",
        re.S | re.I,
    )
    doi_url_re = re.compile(r"doi\.org/(10\.\d{4,9}/[^\s\"<>&#?]+)", re.I)

    for block in blocks:
        if not block.strip():
            continue
        date_match = re.search(r"Subject:.*?\b(20\d{2}-\d{2}-\d{2})\b", block)
        if not date_match:
            date_match = re.search(r"<h1[^>]*>.*?\b(20\d{2}-\d{2}-\d{2})\b", block)
        digest_date = date_match.group(1) if date_match else ""

        for raw_heading, card_body in card_re.findall(block):
            title = _clean_digest_heading(raw_heading)
            if not title:
                continue

            meta_match = meta_li_re.search(card_body)
            meta_html = meta_match.group(1) if meta_match else card_body[:600]
            links = href_re.findall(meta_html)

            doi = ""
            arxiv_id = ""
            primary_url = ""
            for url, label in links:
                clean_url = html.unescape(url).strip()
                label_txt = html.unescape(re.sub(r"<[^>]+>", "", label)).strip()
                if not primary_url and ("论文" in label_txt or not primary_url):
                    primary_url = clean_url
                if "论文" in label_txt:
                    primary_url = clean_url
                if not doi:
                    dm = doi_url_re.search(clean_url)
                    if dm:
                        doi = normalize_doi(dm.group(1))
                if not arxiv_id and "arxiv.org" in clean_url.lower():
                    arxiv_id = normalize_arxiv_id(clean_url)

            cid = make_canonical_id(title, doi=doi, arxiv_id=arxiv_id, fallback_prefix="gmail")
            items.append(
                {
                    "id": cid,
                    "title": title,
                    "doi": doi,
                    "arxiv_id": arxiv_id,
                    "url": primary_url,
                    "venue": "Gmail Sent Sync",
                    "role": "gmail_sent_paper",
                    "digest_date": digest_date,
                    "digest_file": f"gmail:sent:{digest_date or 'unknown'}",
                }
            )

        for raw_url, raw_news_title in news_re.findall(block):
            clean_url = html.unescape(raw_url).strip()
            news_title = html.unescape(re.sub(r"<[^>]+>", "", raw_news_title)).strip()
            if not news_title or not clean_url:
                continue
            arxiv_id = normalize_arxiv_id(clean_url) if "arxiv.org" in clean_url.lower() else ""
            dm = doi_url_re.search(clean_url)
            doi = normalize_doi(dm.group(1)) if dm else ""
            cid = make_canonical_id(news_title, doi=doi, arxiv_id=arxiv_id, fallback_prefix="news")
            items.append(
                {
                    "id": cid,
                    "title": news_title,
                    "doi": doi,
                    "arxiv_id": arxiv_id,
                    "url": clean_url,
                    "venue": "Gmail Sent Sync",
                    "role": "gmail_sent_news",
                    "digest_date": digest_date,
                    "digest_file": f"gmail:sent:{digest_date or 'unknown'}",
                }
            )

    return items


def _resolve_gmail_subject_marker(cfg: dict[str, Any]) -> str:
    local_email = (cfg.get("local") or {}).get("email") or {}
    raw_prefix = str(local_email.get("subject_prefix") or "").strip()
    if not raw_prefix:
        profile_id = str((cfg.get("profile") or {}).get("id") or "").strip().lower()
        raw_prefix = "[电磁频谱精读]" if profile_id == "em-spectrum" else "[论文精读]"
    cleaned = raw_prefix.strip("[]【】 ").strip()
    return cleaned or "论文精读"


def sync_seen_from_gmail(
    cfg: dict[str, Any],
    persist: bool = True,
    max_messages: int = 20,
) -> dict[str, Any]:
    """Read-only backfill from Gmail Sent folder so dedup still holds even if git push failed."""
    if os.environ.get("DIGEST_DISABLE_GMAIL_SYNC", "").strip() == "1":
        return {"synced": False, "reason": "disabled_by_env", "added": 0}
    if os.environ.get("PYTEST_CURRENT_TEST"):
        return {"synced": False, "reason": "skipped_in_pytest", "added": 0}
    gmail_bin = shutil.which("gmail")
    if not gmail_bin:
        return {"synced": False, "reason": "gmail_cli_not_found", "added": 0}

    marker = _resolve_gmail_subject_marker(cfg)
    query = f'in:sent subject:"{marker}"'
    try:
        proc = subprocess.run(
            [gmail_bin, "readonly", "read", query, "--max", str(max_messages)],
            capture_output=True,
            text=True,
            timeout=25,
            check=False,
        )
    except Exception as exc:
        return {"synced": False, "reason": f"exec_error: {exc}", "added": 0}

    if proc.returncode != 0:
        err_msg = (proc.stderr or proc.stdout or "").strip()[:180]
        return {"synced": False, "reason": f"gmail_exit_{proc.returncode}: {err_msg}", "added": 0}

    parsed = parse_gmail_digest_messages(proc.stdout)
    paths_cfg = cfg.get("paths", {})
    state_path = PROJECT_ROOT / paths_cfg.get("state_file", "state/seen_papers.json")
    state = load_seen_state(state_path)
    seen_index = build_seen_index(state)

    added = 0
    for item in parsed:
        cand = PaperCandidate(
            id=item["id"],
            title=item["title"],
            doi=item["doi"],
            arxiv_id=item["arxiv_id"],
            url=item["url"],
        )
        if is_seen(cand, seen_index):
            continue
        state.setdefault("papers", []).append(item)
        seen_index = build_seen_index(state)
        added += 1

    if persist and added > 0:
        state_path.parent.mkdir(parents=True, exist_ok=True)
        state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    return {
        "synced": True,
        "query": query,
        "parsed": len(parsed),
        "added": added,
        "total_seen": len(state.get("papers", [])),
        "state_path": str(state_path),
    }


def classify_tier(paper: PaperCandidate, scoring_cfg: dict[str, Any]) -> str:
    haystack = f"{paper.title} {paper.abstract} {paper.venue}".lower()
    tier1_terms = scoring_cfg.get("tier1_target_terms", [])
    if any(t.lower() in haystack for t in tier1_terms):
        return "tier1"
    return "tier2"


def score_candidate(
    paper: PaperCandidate,
    scoring_cfg: dict[str, Any],
    today: date | None = None,
) -> float:
    today = today or date.today()
    haystack = f"{paper.title} {paper.abstract} {paper.venue}".lower()
    score = 0.0

    tier1_bonus = float(scoring_cfg.get("tier1_bonus", 14.0))
    core_focus_bonus = float(
        scoring_cfg.get("core_focus_bonus", scoring_cfg.get("core_ros2_dds_bonus", 12.0))
    )
    fuzzing_focus_bonus = float(scoring_cfg.get("fuzzing_focus_bonus", 10.0))
    tier2_penalty = float(scoring_cfg.get("tier2_penalty", 10.0))
    missing_signal_penalty = float(
        scoring_cfg.get(
            "missing_domain_signal_penalty",
            scoring_cfg.get("missing_security_signal_penalty", 35.0),
        )
    )
    negative_penalty = float(scoring_cfg.get("negative_term_penalty", 18.0))

    # Hard required domain signal gate (drops off-topic pure engineering/vision noise)
    required_terms = scoring_cfg.get("required_domain_signal_terms") or scoring_cfg.get("security_bug_terms", [])
    has_required_signal = (not required_terms) or any(t.lower() in haystack for t in required_terms)

    # Tier 1 exact domain match bonus; heavily demote Tier 2
    if paper.tier == "tier1":
        if has_required_signal:
            score += tier1_bonus
            core_terms = scoring_cfg.get("core_focus_terms") or scoring_cfg.get("core_ros2_dds_terms", [])
            if core_terms and any(t.lower() in haystack for t in core_terms):
                score += core_focus_bonus
    elif paper.tier == "tier2":
        score -= tier2_penalty

    if has_required_signal:
        fuzz_terms = scoring_cfg.get("fuzzing_focus_terms", [])
        if fuzz_terms and any(t.lower() in haystack for t in fuzz_terms):
            score += fuzzing_focus_bonus
    else:
        score -= missing_signal_penalty

    for term in scoring_cfg.get("high_priority_terms", []):
        if term.lower() in haystack:
            score += 4.0
    for term in scoring_cfg.get("medium_priority_terms", []):
        if term.lower() in haystack:
            score += 1.5
    for term in scoring_cfg.get("negative_terms", []):
        if term.lower() in haystack:
            score -= negative_penalty

    if paper.is_top_venue:
        score += 5.0
    if paper.code_url:
        score += 2.0
    if paper.pdf_url:
        score += 0.8
    if paper.citations > 0:
        score += min(paper.citations, 50) * 0.12
    if paper.upvotes > 0:
        score += min(paper.upvotes, 300) * 0.08

    if paper.published_date:
        try:
            pub_dt = date.fromisoformat(paper.published_date[:10])
            age_days = max((today - pub_dt).days, 0)
            if age_days <= 30:
                score += 5.0
            elif age_days <= 60:
                score += 3.5
            elif age_days <= 90:
                score += 2.0
            elif age_days <= 365:
                score += 1.0
        except ValueError:
            pass

    return round(score, 2)


def merge_and_dedupe(
    candidates: list[PaperCandidate],
    seen_index: SeenIndex,
    scoring_cfg: dict[str, Any],
    limit: int,
    today: date | None = None,
    tag_tiers: bool = True,
    max_tier2_fallback: int | None = None,
    tier1_sufficient_count: int = 8,
) -> list[PaperCandidate]:
    by_key: dict[str, PaperCandidate] = {}

    for cand in candidates:
        if is_seen(cand, seen_index):
            continue
        key = normalize_title(cand.title) or cand.id.lower()
        existing = by_key.get(key)
        if existing is None:
            by_key[key] = cand
        else:
            if not existing.abstract and cand.abstract:
                existing.abstract = cand.abstract
            if not existing.pdf_url and cand.pdf_url:
                existing.pdf_url = cand.pdf_url
            if not existing.code_url and cand.code_url:
                existing.code_url = cand.code_url
            if not existing.doi and cand.doi:
                existing.doi = cand.doi
            if not existing.arxiv_id and cand.arxiv_id:
                existing.arxiv_id = cand.arxiv_id
            if not existing.affiliations and cand.affiliations:
                existing.affiliations = cand.affiliations
            if cand.is_top_venue and not existing.is_top_venue:
                existing.is_top_venue = True
                existing.venue = cand.venue
            existing.citations = max(existing.citations, cand.citations)
            existing.upvotes = max(existing.upvotes, cand.upvotes)
            if cand.published_date and (
                not existing.published_date or len(cand.published_date) > len(existing.published_date)
            ):
                existing.published_date = cand.published_date

    merged = list(by_key.values())
    for p in merged:
        if tag_tiers:
            p.tier = classify_tier(p, scoring_cfg)
        p.score = score_candidate(p, scoring_cfg, today=today)

    # Drop heavily negative pure-defense / non-security papers
    merged = [p for p in merged if p.score > -2.0]
    if tag_tiers:
        # Strictly sort all Tier 1 candidates ahead of any Tier 2 method-transfer fallback
        merged.sort(
            key=lambda x: (1 if x.tier == "tier1" else 0, x.score, x.upvotes, x.citations, x.published_date),
            reverse=True,
        )
        if max_tier2_fallback is not None:
            tier1_items = [p for p in merged if p.tier == "tier1"]
            tier2_items = [p for p in merged if p.tier != "tier1" and p.score >= 2.0]
            tier2_cap = 0 if len(tier1_items) >= tier1_sufficient_count else max_tier2_fallback
            combined = tier1_items[:limit] + tier2_items[:tier2_cap]
            return combined[:limit]
        return merged[:limit]

    merged.sort(key=lambda x: (x.score, x.upvotes, x.citations, x.published_date), reverse=True)
    return merged[:limit]


def _parse_lookback_stages(
    bucket_cfg: dict[str, Any],
    default_initial: int,
    default_relaxed: int,
) -> list[int]:
    raw_stages = bucket_cfg.get("lookback_stages_days")
    if isinstance(raw_stages, list) and raw_stages:
        stages = sorted({int(x) for x in raw_stages if int(x) > 0})
        if stages:
            return stages
    initial = int(bucket_cfg.get("lookback_days", default_initial))
    relaxed = int(bucket_cfg.get("relaxed_lookback_days", default_relaxed))
    return sorted({initial, relaxed})


async def run_fetch(cfg: dict[str, Any], output_path: Path, sync_gmail: bool = True) -> dict[str, Any]:
    today = resolve_today(cfg)
    gmail_sync = sync_seen_from_gmail(cfg, persist=True) if sync_gmail else {"synced": False, "reason": "skipped"}
    paths_cfg = cfg.get("paths", {})
    state_path = PROJECT_ROOT / paths_cfg.get("state_file", "state/seen_papers.json")
    seen_state = load_seen_state(state_path)
    seen_index = build_seen_index(seen_state)

    quotas = cfg.get("quotas", {})
    per_bucket = int(quotas.get("candidates_per_bucket", 28))
    max_tier2_fallback = int(quotas.get("max_tier2_fallback", 3))
    tier1_sufficient = int(quotas.get("tier1_sufficient_count", 8))
    scoring_cfg = cfg.get("scoring", {})

    top_cfg = cfg.get("core_top_venue", {})
    top_venues = top_cfg.get("top_venues", [])
    top_stages = _parse_lookback_stages(top_cfg, 365, 730)
    top_days = top_stages[0]
    min_tier1_top_relax = int(
        top_cfg.get("min_tier1_before_relax", top_cfg.get("min_candidates_before_relax", 5))
    )
    top_tier1_queries = top_cfg.get("tier1_queries", [])
    top_queries = top_tier1_queries + top_cfg.get("tier2_queries", [])

    rec_cfg = cfg.get("core_recent", {})
    rec_stages = _parse_lookback_stages(rec_cfg, 90, 180)
    rec_days = rec_stages[0]
    min_tier1_rec_relax = int(rec_cfg.get("min_tier1_before_relax", 6))
    rec_tier1_arxiv_queries = rec_cfg.get("tier1_arxiv_queries", [])
    rec_tier2_arxiv_queries = rec_cfg.get("tier2_arxiv_queries", [])
    rec_tier1_oa_queries = rec_cfg.get("tier1_openalex_queries", [])
    rec_oa_queries = rec_tier1_oa_queries + rec_cfg.get("tier2_openalex_queries", [])

    fb_cfg = cfg.get("frontier_briefing", {})
    fb_days = int(fb_cfg.get("lookback_days", 7))
    fb_keywords = fb_cfg.get("embodied_keywords", []) + fb_cfg.get("llm_keywords", [])

    errors: list[str] = []
    headers = {"User-Agent": USER_AGENT}
    oa_api_key = str(((cfg.get("local") or {}).get("openalex_api_key") or "")).strip()

    async with httpx.AsyncClient(headers=headers, follow_redirects=True) as client:
        # 1) Bucket A: Core Top Venue (near 1 year — Tier 1 heavily prioritized)
        top_since = today - timedelta(days=top_days)
        oa_top_task = fetch_openalex(
            client,
            top_queries,
            since_date=top_since,
            bucket="core_top_venue",
            top_venues=top_venues,
            per_query=20,
            require_top_venue=True,
            api_key=oa_api_key,
        )
        cr_top_task = fetch_crossref(
            client,
            top_cfg.get("crossref_queries", []),
            since_date=top_since,
            bucket="core_top_venue",
            top_venues=top_venues,
            per_query=25,
            require_top_venue=True,
        )
        # Single Tier 1 arXiv fetch over top_since (1y) reused for both top-venue promotion and recent bucket slicing
        arxiv_tier1_task = fetch_arxiv(
            client,
            rec_tier1_arxiv_queries,
            categories=rec_cfg.get("arxiv_categories", []),
            since_date=top_since,
            bucket="core_recent",
            max_results=50,
        )
        usenix_keywords = top_cfg.get("usenix_keywords") or []

        async def _empty_source() -> tuple[list[PaperCandidate], list[str]]:
            return [], []

        usenix_years = sorted({today.year, top_since.year})
        usenix_top_task = (
            fetch_usenix_security(
                client,
                years=usenix_years,
                domain_keywords=usenix_keywords,
                since_date=top_since,
                bucket="core_top_venue",
            )
            if usenix_keywords
            else _empty_source()
        )

        # 2) Bucket B: Core Recent (last 90 days — Tier 1 sliced from arxiv_tier1_task, Tier 2 tiny fallback)
        rec_since = today - timedelta(days=rec_days)
        arxiv_rec_t2_task = fetch_arxiv(
            client,
            rec_tier2_arxiv_queries,
            categories=rec_cfg.get("arxiv_categories", []),
            since_date=rec_since,
            bucket="core_recent",
            max_results=10,
        )
        oa_rec_task = fetch_openalex(
            client,
            rec_oa_queries,
            since_date=rec_since,
            bucket="core_recent",
            top_venues=top_venues,
            per_query=20,
            require_top_venue=False,
            api_key=oa_api_key,
        )

        # 3) Bucket C: Non-paper + Paper Frontier Signals (HN + GitHub + HF Daily Papers)
        hn_task = fetch_hn_stories(
            client,
            queries=fb_cfg.get("hn_queries", []),
            lookback_days=fb_days,
            min_points=40,
            bucket="frontier_signals",
            today=today,
        )
        gh_task = fetch_github_trending_repos(
            client,
            queries=fb_cfg.get("github_queries", []),
            lookback_days=max(fb_days, 14),
            min_stars=80,
            bucket="frontier_signals",
            today=today,
        )
        hf_task = fetch_hf_daily_papers(
            client,
            lookback_days=fb_days,
            topic_keywords=fb_keywords,
            min_upvotes=int(fb_cfg.get("hf_min_upvotes", 15)),
            bucket="frontier_signals",
            today=today,
        )

        (
            (oa_top, err1),
            (cr_top, err2),
            (arxiv_tier1_1y, err_at),
            (usenix_top, err_usx),
            (arxiv_rec_t2, err3b),
            (oa_rec, err4),
            (hn_sig, err_hn),
            (gh_sig, err_gh),
            (hf_sig, err_hf),
        ) = await asyncio.gather(
            oa_top_task,
            cr_top_task,
            arxiv_tier1_task,
            usenix_top_task,
            arxiv_rec_t2_task,
            oa_rec_task,
            hn_task,
            gh_task,
            hf_task,
        )

        def _filter_since(papers: list[PaperCandidate], cutoff: date) -> list[PaperCandidate]:
            out: list[PaperCandidate] = []
            for p in papers:
                try:
                    if p.published_date and date.fromisoformat(p.published_date[:10]) >= cutoff:
                        out.append(p)
                except ValueError:
                    out.append(p)
            return out

        arxiv_rec_t1 = _filter_since(arxiv_tier1_1y, rec_since)
        arxiv_rec = arxiv_rec_t1 + arxiv_rec_t2
        errors.extend(err1 + err2 + err_at + err_usx + err3b + err4 + err_hn + err_gh + err_hf)

        def _extract_promoted_top(papers: list[PaperCandidate]) -> list[PaperCandidate]:
            promoted: list[PaperCandidate] = []
            for p in papers:
                comment = str((p.extra or {}).get("comment", ""))
                comment_lower = comment.lower()
                if (
                    comment
                    and "submitted to" not in comment_lower
                    and "under review" not in comment_lower
                    and "workshop" not in comment_lower
                    and match_top_venue(comment, top_venues)
                ):
                    p_copy = PaperCandidate(**p.to_dict())
                    p_copy.bucket = "core_top_venue"
                    p_copy.is_top_venue = True
                    p_copy.venue = f"{p.venue} [{comment[:90]}]"
                    promoted.append(p_copy)
            return promoted

        promoted_top = _extract_promoted_top(arxiv_tier1_1y)

        top_pool = list(oa_top + cr_top + usenix_top + promoted_top)
        top_candidates = merge_and_dedupe(
            top_pool,
            seen_index=seen_index,
            scoring_cfg=scoring_cfg,
            limit=per_bucket,
            today=today,
            tag_tiers=True,
            max_tier2_fallback=max_tier2_fallback,
            tier1_sufficient_count=tier1_sufficient,
        )

        # Multi-stage vertical relaxation for Bucket A (e.g. 1y -> 2y -> 3y) on Tier 1 count before touching Tier 2
        top_window_days = top_days
        window_relaxed = False
        for stage_days in top_stages[1:]:
            if sum(1 for p in top_candidates if p.tier == "tier1") >= min_tier1_top_relax:
                break
            window_relaxed = True
            top_window_days = stage_days
            relaxed_since = today - timedelta(days=stage_days)
            oa_relax_task = fetch_openalex(
                client,
                top_tier1_queries,
                since_date=relaxed_since,
                bucket="core_top_venue",
                top_venues=top_venues,
                per_query=20,
                require_top_venue=True,
                api_key=oa_api_key,
            )
            cr_relax_task = fetch_crossref(
                client,
                top_cfg.get("crossref_queries", []),
                since_date=relaxed_since,
                bucket="core_top_venue",
                top_venues=top_venues,
                per_query=25,
                require_top_venue=True,
            )
            usenix_relax_task = (
                fetch_usenix_security(
                    client,
                    years=list(range(relaxed_since.year, today.year + 1)),
                    domain_keywords=usenix_keywords,
                    since_date=relaxed_since,
                    bucket="core_top_venue",
                )
                if usenix_keywords
                else _empty_source()
            )
            arxiv_relax_top_task = fetch_arxiv(
                client,
                rec_tier1_arxiv_queries,
                categories=rec_cfg.get("arxiv_categories", []),
                since_date=relaxed_since,
                bucket="core_top_venue",
                max_results=50,
            )
            (
                (oa_relax, err_r1),
                (cr_relax, err_r2),
                (usenix_relax, err_r3),
                (arxiv_relax_top, err_r4),
            ) = await asyncio.gather(
                oa_relax_task,
                cr_relax_task,
                usenix_relax_task,
                arxiv_relax_top_task,
            )
            errors.extend(err_r1 + err_r2 + err_r3 + err_r4)
            promoted_relax = _extract_promoted_top(arxiv_relax_top)
            top_pool.extend(oa_relax + cr_relax + usenix_relax + promoted_relax)
            top_candidates = merge_and_dedupe(
                top_pool,
                seen_index=seen_index,
                scoring_cfg=scoring_cfg,
                limit=per_bucket,
                today=today,
                tag_tiers=True,
                max_tier2_fallback=max_tier2_fallback,
                tier1_sufficient_count=tier1_sufficient,
            )

        rec_pool = list(arxiv_rec + oa_rec)
        recent_candidates = merge_and_dedupe(
            rec_pool,
            seen_index=seen_index,
            scoring_cfg=scoring_cfg,
            limit=per_bucket,
            today=today,
            tag_tiers=True,
            max_tier2_fallback=max_tier2_fallback,
            tier1_sufficient_count=tier1_sufficient,
        )

        # Multi-stage vertical relaxation for Bucket B (e.g. 90d -> 180d -> 365d) on Tier 1 count
        recent_window_days = rec_days
        recent_window_relaxed = False
        for stage_days in rec_stages[1:]:
            if sum(1 for p in recent_candidates if p.tier == "tier1") >= min_tier1_rec_relax:
                break
            recent_window_relaxed = True
            recent_window_days = stage_days
            rec_relaxed_since = today - timedelta(days=stage_days)
            if stage_days <= top_days:
                arxiv_rec_relax = _filter_since(arxiv_tier1_1y, rec_relaxed_since)
                err_rr1: list[str] = []
            else:
                arxiv_rec_relax, err_rr1 = await fetch_arxiv(
                    client,
                    rec_tier1_arxiv_queries,
                    categories=rec_cfg.get("arxiv_categories", []),
                    since_date=rec_relaxed_since,
                    bucket="core_recent",
                    max_results=60,
                )
            oa_rec_relax, err_rr2 = await fetch_openalex(
                client,
                rec_tier1_oa_queries,
                since_date=rec_relaxed_since,
                bucket="core_recent",
                top_venues=top_venues,
                per_query=20,
                require_top_venue=False,
                api_key=oa_api_key,
            )
            errors.extend(err_rr1 + err_rr2)
            rec_pool.extend(arxiv_rec_relax + oa_rec_relax)
            recent_candidates = merge_and_dedupe(
                rec_pool,
                seen_index=seen_index,
                scoring_cfg=scoring_cfg,
                limit=per_bucket,
                today=today,
                tag_tiers=True,
                max_tier2_fallback=max_tier2_fallback,
                tier1_sufficient_count=tier1_sufficient,
            )

    fb_scoring = {
        "high_priority_terms": fb_keywords,
        "medium_priority_terms": [],
        "negative_terms": ["survey", "systematic review"],
    }
    hn_kept = merge_and_dedupe(hn_sig, seen_index=seen_index, scoring_cfg=fb_scoring, limit=6, today=today, tag_tiers=False)
    gh_kept = merge_and_dedupe(gh_sig, seen_index=seen_index, scoring_cfg=fb_scoring, limit=6, today=today, tag_tiers=False)
    hf_kept = merge_and_dedupe(hf_sig, seen_index=seen_index, scoring_cfg=fb_scoring, limit=6, today=today, tag_tiers=False)
    frontier_signals = hn_kept + gh_kept + hf_kept

    payload = {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "date": today.isoformat(),
        "seen_count": len(seen_state.get("papers", [])),
        "gmail_sync": gmail_sync,
        "core_top_venue_window_relaxed": window_relaxed,
        "core_top_venue_window_days": top_window_days,
        "core_recent_window_relaxed": recent_window_relaxed,
        "core_recent_window_days": recent_window_days,
        "counts": {
            "core_top_venue": len(top_candidates),
            "core_top_venue_tier1": sum(1 for p in top_candidates if p.tier == "tier1"),
            "core_recent": len(recent_candidates),
            "core_recent_tier1": sum(1 for p in recent_candidates if p.tier == "tier1"),
            "frontier_signals": len(frontier_signals),
        },
        "buckets": {
            "core_top_venue": [p.to_dict() for p in top_candidates],
            "core_recent": [p.to_dict() for p in recent_candidates],
            "frontier_signals": [p.to_dict() for p in frontier_signals],
        },
        "errors": errors,
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
    return payload


def extract_pdf_text(pdf_path: Path, max_pages: int = 24, max_chars: int = 90000) -> str:
    reader = PdfReader(str(pdf_path))
    chunks: list[str] = []
    total_chars = 0
    for idx, page in enumerate(reader.pages[:max_pages], start=1):
        try:
            text = (page.extract_text() or "").strip()
        except Exception:
            text = ""
        if not text:
            continue
        block = f"\n--- PAGE {idx} / {len(reader.pages)} ---\n{text}\n"
        if total_chars + len(block) > max_chars:
            chunks.append(block[: max(0, max_chars - total_chars)])
            break
        chunks.append(block)
        total_chars += len(block)
    return "".join(chunks).strip()


def strip_html_to_text(raw_html: str, max_chars: int = 90000) -> str:
    cleaned = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw_html, flags=re.S | re.I)
    cleaned = re.sub(r"<[^>]+>", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:max_chars]


async def run_fulltext(
    paper_ids: list[str],
    candidates_path: Path,
    out_dir: Path,
) -> list[dict[str, Any]]:
    out_dir.mkdir(parents=True, exist_ok=True)
    lookup: dict[str, dict[str, Any]] = {}
    if candidates_path.exists():
        data = json.loads(candidates_path.read_text(encoding="utf-8"))
        for bucket_papers in (data.get("buckets") or {}).values():
            for p in bucket_papers:
                lookup[str(p.get("id", "")).lower()] = p

    headers = {"User-Agent": USER_AGENT}
    reports: list[dict[str, Any]] = []

    async with httpx.AsyncClient(headers=headers, follow_redirects=True) as client:
        for pid in paper_ids:
            meta = lookup.get(pid.lower(), {"id": pid})
            arxiv_id = normalize_arxiv_id(meta.get("arxiv_id") or pid)
            pdf_urls: list[str] = []
            if meta.get("pdf_url"):
                pdf_urls.append(str(meta["pdf_url"]))
            landing_url = str(meta.get("url") or "")
            if not pdf_urls and "usenix.org/conference/" in landing_url.lower():
                try:
                    page_resp = await client.get(landing_url, timeout=20.0)
                    page_resp.raise_for_status()
                    m_pdf = re.search(
                        r'href="(https?://www\.usenix\.org/system/files/[^"]+\.pdf|/system/files/[^"]+\.pdf)"',
                        page_resp.text,
                        re.I,
                    )
                    if m_pdf:
                        raw_pdf = m_pdf.group(1)
                        pdf_urls.append(
                            raw_pdf if raw_pdf.startswith("http") else f"https://www.usenix.org{raw_pdf}"
                        )
                except Exception:
                    pass
            if arxiv_id:
                cand_arxiv_pdf = f"https://arxiv.org/pdf/{arxiv_id}.pdf"
                if cand_arxiv_pdf not in pdf_urls:
                    pdf_urls.append(cand_arxiv_pdf)

            safe_name = re.sub(r"[^A-Za-z0-9_.\-]+", "_", pid)[:80]
            pdf_path = out_dir / f"{safe_name}.pdf"
            txt_path = out_dir / f"{safe_name}.txt"

            downloaded = False
            last_err = ""
            for url in pdf_urls:
                try:
                    resp = await client.get(url, timeout=45.0)
                    resp.raise_for_status()
                    content = resp.content
                    if content.startswith(b"%PDF") or "application/pdf" in resp.headers.get(
                        "content-type", ""
                    ).lower():
                        pdf_path.write_bytes(content)
                        text = extract_pdf_text(pdf_path)
                        txt_path.write_text(text, encoding="utf-8")
                        reports.append(
                            {
                                "id": pid,
                                "title": meta.get("title", ""),
                                "status": "ok_pdf",
                                "pdf_path": str(pdf_path),
                                "text_path": str(txt_path),
                                "chars": len(text),
                                "source_url": url,
                            }
                        )
                        downloaded = True
                        break
                    last_err = f"Non-PDF response from {url}"
                except Exception as exc:
                    last_err = f"{url}: {exc}"

            if not downloaded and arxiv_id:
                ar5iv_url = f"https://ar5iv.labs.arxiv.org/html/{arxiv_id}"
                try:
                    resp = await client.get(ar5iv_url, timeout=35.0)
                    resp.raise_for_status()
                    text = strip_html_to_text(resp.text)
                    if len(text) > 1000:
                        txt_path.write_text(text, encoding="utf-8")
                        reports.append(
                            {
                                "id": pid,
                                "title": meta.get("title", ""),
                                "status": "ok_ar5iv_html",
                                "text_path": str(txt_path),
                                "chars": len(text),
                                "source_url": ar5iv_url,
                            }
                        )
                        downloaded = True
                except Exception as exc:
                    last_err = f"{ar5iv_url}: {exc}"

            if not downloaded:
                reports.append(
                    {
                        "id": pid,
                        "title": meta.get("title", ""),
                        "venue": meta.get("venue", ""),
                        "url": meta.get("url", ""),
                        "status": "manual_search_needed",
                        "error": last_err or "No open PDF URL available",
                    }
                )

    return reports


def run_cleanup(cfg: dict[str, Any]) -> dict[str, Any]:
    """Delete cached PDFs and extracted fulltext files to prevent disk bloat."""
    paths_cfg = cfg.get("paths", {})
    fulltext_dir = PROJECT_ROOT / paths_cfg.get("cache_dir", "cache") / "fulltext"
    removed_files = 0
    freed_bytes = 0
    if fulltext_dir.exists():
        for fp in fulltext_dir.iterdir():
            if fp.is_file() and fp.suffix.lower() in {".pdf", ".txt", ".html"}:
                try:
                    freed_bytes += fp.stat().st_size
                    fp.unlink()
                    removed_files += 1
                except OSError:
                    pass
    return {
        "fulltext_dir": str(fulltext_dir),
        "removed_files": removed_files,
        "freed_kb": round(freed_bytes / 1024, 1),
    }


def run_verify(cfg: dict[str, Any], meta_json_path: Path, sync_gmail: bool = True) -> dict[str, Any]:
    """Pre-send gate: verify none of today's selected papers/news were previously sent or duplicated."""
    if sync_gmail:
        sync_seen_from_gmail(cfg, persist=True)
    paths_cfg = cfg.get("paths", {})
    state_path = PROJECT_ROOT / paths_cfg.get("state_file", "state/seen_papers.json")
    state = load_seen_state(state_path)
    seen_index = build_seen_index(state)

    incoming = json.loads(meta_json_path.read_text(encoding="utf-8"))
    papers_in = incoming if isinstance(incoming, list) else incoming.get("papers", [])

    duplicates_in_history: list[dict[str, str]] = []
    duplicates_within_batch: list[dict[str, str]] = []
    batch_index: SeenIndex = (set(), set(), set(), set(), set(), set())

    for item in papers_in:
        cand = PaperCandidate(
            id=str(item.get("id") or normalize_title(item.get("title", ""))[:48]),
            title=str(item.get("title", "")).strip(),
            doi=normalize_doi(item.get("doi")),
            arxiv_id=normalize_arxiv_id(item.get("arxiv_id") or item.get("id")),
            url=str(item.get("url") or "").strip(),
        )
        if not cand.title:
            continue
        if is_seen(cand, seen_index):
            duplicates_in_history.append({"id": cand.id, "title": cand.title})
        if is_seen(cand, batch_index):
            duplicates_within_batch.append({"id": cand.id, "title": cand.title})
        else:
            batch_index[0].add(cand.id.lower())
            if cand.doi:
                batch_index[1].add(cand.doi)
            if cand.arxiv_id:
                batch_index[2].add(cand.arxiv_id)
            nt = normalize_title(cand.title)
            if nt:
                batch_index[3].add(nt)
            mt = normalize_main_title(cand.title)
            if len(mt) >= 18:
                batch_index[4].add(mt)
            nu = normalize_url(cand.url)
            if nu:
                batch_index[5].add(nu)

    ok = not duplicates_in_history and not duplicates_within_batch
    return {
        "ok": ok,
        "checked": len(papers_in),
        "duplicates_in_history": duplicates_in_history,
        "duplicates_within_batch": duplicates_within_batch,
    }


def run_record(
    cfg: dict[str, Any],
    meta_json_path: Path,
    digest_file: str,
    auto_cleanup: bool = True,
) -> dict[str, Any]:
    paths_cfg = cfg.get("paths", {})
    state_path = PROJECT_ROOT / paths_cfg.get("state_file", "state/seen_papers.json")
    state = load_seen_state(state_path)
    seen_index = build_seen_index(state)

    incoming = json.loads(meta_json_path.read_text(encoding="utf-8"))
    papers_in = incoming if isinstance(incoming, list) else incoming.get("papers", [])
    today_str = resolve_today(cfg).isoformat()
    added = 0

    for item in papers_in:
        cand = PaperCandidate(
            id=str(item.get("id") or normalize_title(item.get("title", ""))[:48]),
            title=str(item.get("title", "")).strip(),
            doi=normalize_doi(item.get("doi")),
            arxiv_id=normalize_arxiv_id(item.get("arxiv_id") or item.get("id")),
            url=str(item.get("url") or "").strip(),
        )
        if not cand.title or is_seen(cand, seen_index):
            continue
        record_entry = {
            "id": cand.id,
            "title": cand.title,
            "doi": cand.doi,
            "arxiv_id": cand.arxiv_id,
            "url": cand.url,
            "venue": item.get("venue", ""),
            "role": item.get("role", "digest"),
            "digest_date": item.get("digest_date", today_str),
            "digest_file": digest_file,
        }
        state.setdefault("papers", []).append(record_entry)
        seen_index = build_seen_index(state)
        added += 1

    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    result: dict[str, Any] = {
        "added": added,
        "total_seen": len(state.get("papers", [])),
        "state_path": str(state_path),
    }
    if auto_cleanup:
        result["cleanup"] = run_cleanup(cfg)
    return result


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Daily Paper Digest lightweight CLI (v2.3)")
    parser.add_argument("--config", type=Path, default=None, help="Optional path to config.yaml")
    parser.add_argument(
        "--profile",
        type=str,
        default=None,
        help="Optional named profile under profiles/<name>/config.yaml",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_fetch = sub.add_parser("fetch", help="Fetch and rank unseen candidates into JSON")
    p_fetch.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Output JSON path (defaults to <cache_dir>/candidates.json)",
    )
    p_fetch.add_argument(
        "--no-gmail-sync",
        action="store_true",
        help="Skip read-only Gmail Sent box dedup sync before fetching",
    )

    p_ft = sub.add_parser("fulltext", help="Download PDF/HTML fulltext for selected paper IDs")
    p_ft.add_argument("--paper-ids", required=True, help="Comma-separated paper IDs")
    p_ft.add_argument(
        "--candidates",
        type=Path,
        default=None,
        help="Candidates JSON path (defaults to <cache_dir>/candidates.json)",
    )
    p_ft.add_argument(
        "--out-dir",
        type=Path,
        default=None,
        help="Directory to store temporary PDF and text files (defaults to <cache_dir>/fulltext)",
    )

    p_ver = sub.add_parser("verify", help="Pre-send check: fail if any selected item was already sent")
    p_ver.add_argument("--meta-json", type=Path, required=True, help="JSON list of selected items")
    p_ver.add_argument(
        "--no-gmail-sync",
        action="store_true",
        help="Skip read-only Gmail Sent box dedup sync before verifying",
    )

    p_rec = sub.add_parser(
        "record",
        help="Record delivered papers/news into seen_papers.json and auto-delete cached PDFs",
    )
    p_rec.add_argument("--meta-json", type=Path, required=True, help="JSON list of selected items")
    p_rec.add_argument("--digest-file", required=True, help="Path to generated digest markdown")
    p_rec.add_argument("--keep-cache", action="store_true", help="Do not auto-delete cached PDFs")

    p_sync = sub.add_parser(
        "sync-gmail",
        help="Backfill previously emailed papers/news from Gmail Sent folder into seen_papers.json",
    )
    p_sync.add_argument("--max", type=int, default=20, help="Max sent digest emails to scan (default 20)")

    sub.add_parser("cleanup", help="Delete cached PDFs and extracted text in cache/fulltext")
    sub.add_parser("config", help="Print resolved runtime config summary")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    cfg = load_config(args.config, profile=args.profile)
    paths_cfg = cfg.get("paths", {})
    cache_dir = PROJECT_ROOT / paths_cfg.get("cache_dir", "cache")

    if args.command == "fetch":
        output_path = args.output or (cache_dir / "candidates.json")
        payload = asyncio.run(run_fetch(cfg, output_path, sync_gmail=not args.no_gmail_sync))
        print(
            json.dumps(
                {
                    "output": str(output_path),
                    "gmail_sync": payload["gmail_sync"],
                    "counts": payload["counts"],
                    "core_top_venue_window_relaxed": payload["core_top_venue_window_relaxed"],
                    "core_top_venue_window_days": payload["core_top_venue_window_days"],
                    "core_recent_window_relaxed": payload["core_recent_window_relaxed"],
                    "core_recent_window_days": payload["core_recent_window_days"],
                    "errors": payload["errors"],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    if args.command == "fulltext":
        ids = [x.strip() for x in args.paper_ids.split(",") if x.strip()]
        candidates_path = args.candidates or (cache_dir / "candidates.json")
        out_dir = args.out_dir or (cache_dir / "fulltext")
        reports = asyncio.run(run_fulltext(ids, candidates_path, out_dir))
        print(json.dumps({"results": reports}, ensure_ascii=False, indent=2))
        return 0

    if args.command == "verify":
        res = run_verify(cfg, args.meta_json, sync_gmail=not args.no_gmail_sync)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["ok"] else 2

    if args.command == "sync-gmail":
        res = sync_seen_from_gmail(cfg, persist=True, max_messages=args.max)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.command == "record":
        res = run_record(cfg, args.meta_json, args.digest_file, auto_cleanup=not args.keep_cache)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.command == "cleanup":
        res = run_cleanup(cfg)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.command == "config":
        local_cfg = cfg.get("local") or {}
        local_email = local_cfg.get("email") or {}
        print(
            json.dumps(
                {
                    "today": resolve_today(cfg).isoformat(),
                    "project_root": str(PROJECT_ROOT),
                    "config_path": cfg.get("_config_path", ""),
                    "paths": paths_cfg,
                    "profile": cfg.get("profile", {}),
                    "quotas": cfg.get("quotas", {}),
                    "local_sources": cfg.get("local_sources", []),
                    "openalex_api_key_configured": bool(str(local_cfg.get("openalex_api_key") or "").strip()),
                    "email": {
                        "recipient_configured": bool(local_email.get("recipient")),
                        "recipient": local_email.get("recipient", ""),
                        "subject_prefix": local_email.get("subject_prefix", "[论文精读]"),
                        "gmail_account": local_email.get("gmail_account", ""),
                    },
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
