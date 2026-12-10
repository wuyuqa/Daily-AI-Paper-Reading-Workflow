"""Free, zero-API-key fetchers: OpenAlex, Crossref, USENIX Security, arXiv, HuggingFace, HackerNews, GitHub."""

from __future__ import annotations

import asyncio
import html
import re
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Any
from urllib.parse import quote_plus

import httpx

USER_AGENT = "DailyPaperDigest/0.1 (mailto:research-digest@local.invalid)"
ARXIV_NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "arxiv": "http://arxiv.org/schemas/atom",
}
WORKSHOP_MARKERS = ("workshop", "workshops", "companion", "poster", "demos", "doctoral symposium")


@dataclass
class PaperCandidate:
    id: str
    title: str
    authors: list[str] = field(default_factory=list)
    affiliations: list[str] = field(default_factory=list)
    venue: str = ""
    published_date: str = ""
    year: int | None = None
    bucket: str = ""
    source: str = ""
    citations: int = 0
    upvotes: int = 0
    abstract: str = ""
    url: str = ""
    pdf_url: str = ""
    code_url: str = ""
    doi: str = ""
    arxiv_id: str = ""
    is_top_venue: bool = False
    tier: str = ""
    score: float = 0.0
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def normalize_title(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (title or "").lower())


def normalize_doi(doi: str | None) -> str:
    if not doi:
        return ""
    cleaned = doi.strip().lower()
    cleaned = re.sub(r"^https?://(dx\.)?doi\.org/", "", cleaned)
    return cleaned


def normalize_arxiv_id(raw: str | None) -> str:
    if not raw:
        return ""
    text = raw.strip()
    m = re.search(r"(\d{4}\.\d{4,5})(v\d+)?", text)
    if m:
        return m.group(1)
    m_old = re.search(r"([a-z\-]+/\d{7})(v\d+)?", text, re.IGNORECASE)
    if m_old:
        return m_old.group(1).lower()
    return ""


def make_canonical_id(
    title: str,
    doi: str = "",
    arxiv_id: str = "",
    fallback_prefix: str = "paper",
) -> str:
    norm_arxiv = normalize_arxiv_id(arxiv_id)
    if norm_arxiv:
        return f"arxiv:{norm_arxiv}"
    norm_doi = normalize_doi(doi)
    if norm_doi:
        return f"doi:{norm_doi}"
    norm_t = normalize_title(title)[:48]
    return f"{fallback_prefix}:{norm_t}"


def reconstruct_openalex_abstract(inverted_index: dict[str, list[int]] | None) -> str:
    if not inverted_index:
        return ""
    max_pos = 0
    for positions in inverted_index.values():
        if positions:
            max_pos = max(max_pos, max(positions))
    words = [""] * (max_pos + 1)
    for word, positions in inverted_index.items():
        for pos in positions:
            if 0 <= pos < len(words):
                words[pos] = word
    return " ".join(w for w in words if w).strip()


def extract_code_url(text: str) -> str:
    if not text:
        return ""
    m = re.search(
        r"https?://(?:github\.com|gitlab\.com|huggingface\.co)/[A-Za-z0-9_.\-]+/[A-Za-z0-9_.\-]+",
        text,
    )
    if not m:
        return ""
    return m.group(0).rstrip(".,);]")


def match_top_venue(venue: str, top_venues: list[str], exclude_workshops: bool = True) -> bool:
    if not venue:
        return False
    v_lower = venue.lower()
    if exclude_workshops and any(marker in v_lower for marker in WORKSHOP_MARKERS):
        return False
    for target in top_venues:
        t = target.strip().lower()
        if not t:
            continue
        if len(t) <= 5 and re.fullmatch(r"[a-z0-9&\-/]+", t):
            pattern = rf"(?<![a-z0-9]){re.escape(t)}(?![a-z0-9])"
            if re.search(pattern, v_lower):
                return True
        else:
            if t in v_lower:
                return True
    return False


async def fetch_openalex(
    client: httpx.AsyncClient,
    queries: list[str],
    since_date: date,
    bucket: str,
    top_venues: list[str],
    per_query: int = 25,
    require_top_venue: bool = False,
    api_key: str = "",
) -> tuple[list[PaperCandidate], list[str]]:
    """Query OpenAlex works API without requiring an API key."""
    results: list[PaperCandidate] = []
    errors: list[str] = []
    from_str = since_date.isoformat()

    async def _one(q: str) -> None:
        params: dict[str, str] = {
            "search": q,
            "filter": f"from_publication_date:{from_str},type:article|conference-paper|preprint",
            "sort": "relevance_score:desc",
            "per-page": str(per_query),
        }
        if api_key:
            params["api_key"] = api_key
        try:
            resp = await client.get(
                "https://api.openalex.org/works",
                params=params,
                timeout=25.0,
            )
            resp.raise_for_status()
            data = resp.json()
        except Exception as exc:
            errors.append(f"openalex({q[:32]}): {exc}")
            return

        for item in data.get("results", []):
            title = (item.get("title") or "").strip()
            if not title:
                continue

            primary_loc = item.get("primary_location") or {}
            source_obj = primary_loc.get("source") or {}
            venue = (source_obj.get("display_name") or "").strip()

            is_top = match_top_venue(venue, top_venues)
            if not is_top:
                for loc in item.get("locations") or []:
                    alt_venue = ((loc.get("source") or {}).get("display_name") or "").strip()
                    if alt_venue and match_top_venue(alt_venue, top_venues):
                        venue = alt_venue
                        is_top = True
                        break

            if require_top_venue and not is_top:
                continue

            doi = normalize_doi(item.get("doi"))
            pub_date = (item.get("publication_date") or "").strip()
            year = item.get("publication_year")

            authors: list[str] = []
            affiliations_set: list[str] = []
            for auth in (item.get("authorships") or [])[:8]:
                name = ((auth.get("author") or {}).get("display_name") or "").strip()
                if name:
                    authors.append(name)
                for inst in auth.get("institutions") or []:
                    inst_name = (inst.get("display_name") or "").strip()
                    if inst_name and inst_name not in affiliations_set:
                        affiliations_set.append(inst_name)

            abstract = reconstruct_openalex_abstract(item.get("abstract_inverted_index"))
            oa = item.get("open_access") or {}
            pdf_url = (primary_loc.get("pdf_url") or oa.get("oa_url") or "").strip()
            landing_url = (
                primary_loc.get("landing_page_url")
                or (f"https://doi.org/{doi}" if doi else "")
                or item.get("id")
                or ""
            ).strip()

            arxiv_id = ""
            for cand_url in [pdf_url, landing_url] + [
                (loc.get("landing_page_url") or "") for loc in (item.get("locations") or [])
            ]:
                if "arxiv.org" in cand_url.lower():
                    arxiv_id = normalize_arxiv_id(cand_url)
                    if arxiv_id:
                        if not pdf_url:
                            pdf_url = f"https://arxiv.org/pdf/{arxiv_id}.pdf"
                        break

            code_url = extract_code_url(abstract)
            cid = make_canonical_id(title, doi=doi, arxiv_id=arxiv_id, fallback_prefix="oa")
            results.append(
                PaperCandidate(
                    id=cid,
                    title=title,
                    authors=authors,
                    affiliations=affiliations_set[:4],
                    venue=venue,
                    published_date=pub_date,
                    year=year,
                    bucket=bucket,
                    source="openalex",
                    citations=int(item.get("cited_by_count") or 0),
                    abstract=abstract[:2000],
                    url=landing_url,
                    pdf_url=pdf_url,
                    code_url=code_url,
                    doi=doi,
                    arxiv_id=arxiv_id,
                    is_top_venue=is_top,
                )
            )

    for idx, q in enumerate(queries):
        if idx > 0:
            await asyncio.sleep(0.15)
        await _one(q)
    return results, errors


def _parse_crossref_date(item: dict[str, Any]) -> tuple[str, int | None]:
    for key in ("published-print", "published-online", "issued", "created"):
        parts = ((item.get(key) or {}).get("date-parts") or [[]])[0]
        if parts and parts[0]:
            y = int(parts[0])
            m = int(parts[1]) if len(parts) > 1 else 1
            d = int(parts[2]) if len(parts) > 2 else 1
            return f"{y:04d}-{m:02d}-{d:02d}", y
    return "", None


async def fetch_crossref(
    client: httpx.AsyncClient,
    queries: list[str],
    since_date: date,
    bucket: str,
    top_venues: list[str],
    per_query: int = 25,
    require_top_venue: bool = True,
) -> tuple[list[PaperCandidate], list[str]]:
    """Query Crossref Works API (free, no key) for IEEE/ACM/NDSS/Robotics top-venue papers."""
    results: list[PaperCandidate] = []
    errors: list[str] = []
    from_str = since_date.isoformat()

    async def _one(q: str) -> None:
        params = {
            "query": q,
            "filter": f"from-pub-date:{from_str},type:proceedings-article,type:journal-article",
            "rows": str(per_query),
            "sort": "relevance",
        }
        try:
            resp = await client.get(
                "https://api.crossref.org/works",
                params=params,
                timeout=25.0,
            )
            resp.raise_for_status()
            data = resp.json()
        except Exception as exc:
            errors.append(f"crossref({q[:32]}): {exc}")
            return

        for item in (data.get("message") or {}).get("items") or []:
            titles = item.get("title") or []
            title = html.unescape(str(titles[0]).strip()) if titles else ""
            if not title:
                continue

            containers = item.get("container-title") or []
            event_name = ((item.get("event") or {}).get("name") or "").strip()
            venue_candidates = [str(c).strip() for c in containers if c]
            if event_name:
                venue_candidates.append(event_name)
            venue = " / ".join(dict.fromkeys(venue_candidates))

            is_top = match_top_venue(venue, top_venues)
            if require_top_venue and not is_top:
                continue

            pub_date, year = _parse_crossref_date(item)
            authors: list[str] = []
            affiliations_set: list[str] = []
            for a in (item.get("author") or [])[:8]:
                full = " ".join(p for p in [a.get("given", ""), a.get("family", "")] if p).strip()
                if full:
                    authors.append(full)
                for aff in a.get("affiliation") or []:
                    aff_name = (aff.get("name") or "").strip()
                    if aff_name and aff_name not in affiliations_set:
                        affiliations_set.append(aff_name)

            raw_abs = item.get("abstract") or ""
            abstract = re.sub(r"<[^>]+>", " ", raw_abs)
            abstract = html.unescape(re.sub(r"\s+", " ", abstract).strip())

            doi = normalize_doi(item.get("DOI"))
            url = (item.get("URL") or (f"https://doi.org/{doi}" if doi else "")).strip()
            pdf_url = ""
            for link in item.get("link") or []:
                if "pdf" in str(link.get("content-type", "")).lower() and link.get("URL"):
                    pdf_url = str(link["URL"]).strip()
                    break

            cid = make_canonical_id(title, doi=doi, fallback_prefix="cr")
            results.append(
                PaperCandidate(
                    id=cid,
                    title=title,
                    authors=authors,
                    affiliations=affiliations_set[:4],
                    venue=venue[:160],
                    published_date=pub_date,
                    year=year,
                    bucket=bucket,
                    source="crossref",
                    citations=int(item.get("is-referenced-by-count") or 0),
                    abstract=abstract[:2000],
                    url=url,
                    pdf_url=pdf_url,
                    code_url=extract_code_url(abstract),
                    doi=doi,
                    is_top_venue=is_top,
                )
            )

    for idx, q in enumerate(queries):
        if idx > 0:
            await asyncio.sleep(0.35)
        await _one(q)
    return results, errors


async def fetch_arxiv(
    client: httpx.AsyncClient,
    queries: list[str],
    categories: list[str],
    since_date: date,
    bucket: str,
    max_results: int = 25,
) -> tuple[list[PaperCandidate], list[str]]:
    """Query arXiv Atom API for recent preprints."""
    results: list[PaperCandidate] = []
    errors: list[str] = []
    cat_clause = " OR ".join(f"cat:{c}" for c in categories) if categories else ""

    async def _one(q: str) -> None:
        search_q = f"({q}) AND ({cat_clause})" if cat_clause else q
        url = (
            "https://export.arxiv.org/api/query"
            f"?search_query={quote_plus(search_q)}"
            f"&sortBy=submittedDate&sortOrder=descending&max_results={max_results}"
        )
        try:
            resp = await client.get(url, timeout=35.0)
            resp.raise_for_status()
            root = ET.fromstring(resp.text)
        except Exception as exc:
            errors.append(f"arxiv({q[:32]}): {type(exc).__name__}: {exc}")
            return

        for entry in root.findall("atom:entry", ARXIV_NS):
            title_el = entry.find("atom:title", ARXIV_NS)
            summary_el = entry.find("atom:summary", ARXIV_NS)
            pub_el = entry.find("atom:published", ARXIV_NS)
            id_el = entry.find("atom:id", ARXIV_NS)
            comment_el = entry.find("arxiv:comment", ARXIV_NS)

            title = re.sub(r"\s+", " ", (title_el.text or "").strip()) if title_el is not None else ""
            if not title:
                continue

            pub_raw = (pub_el.text or "").strip() if pub_el is not None else ""
            pub_date_str = pub_raw[:10]
            try:
                pub_dt = date.fromisoformat(pub_date_str)
            except ValueError:
                pub_dt = None
            if pub_dt and pub_dt < since_date:
                continue

            abstract = (
                re.sub(r"\s+", " ", (summary_el.text or "").strip())
                if summary_el is not None
                else ""
            )
            comment = (
                re.sub(r"\s+", " ", (comment_el.text or "").strip())
                if comment_el is not None
                else ""
            )
            raw_id = (id_el.text or "").strip() if id_el is not None else ""
            arxiv_id = normalize_arxiv_id(raw_id)
            if not arxiv_id:
                continue

            authors = [
                (a.findtext("atom:name", default="", namespaces=ARXIV_NS) or "").strip()
                for a in entry.findall("atom:author", ARXIV_NS)
            ]
            authors = [a for a in authors if a][:8]

            primary_cat = ""
            pcat_el = entry.find("arxiv:primary_category", ARXIV_NS)
            if pcat_el is not None:
                primary_cat = pcat_el.attrib.get("term", "")

            code_url = extract_code_url(f"{abstract} {comment}")
            cid = make_canonical_id(title, arxiv_id=arxiv_id)
            results.append(
                PaperCandidate(
                    id=cid,
                    title=title,
                    authors=authors,
                    venue=f"arXiv ({primary_cat})" if primary_cat else "arXiv",
                    published_date=pub_date_str,
                    year=pub_dt.year if pub_dt else None,
                    bucket=bucket,
                    source="arxiv",
                    abstract=abstract[:2000],
                    url=f"https://arxiv.org/abs/{arxiv_id}",
                    pdf_url=f"https://arxiv.org/pdf/{arxiv_id}.pdf",
                    code_url=code_url,
                    arxiv_id=arxiv_id,
                    extra={"comment": comment} if comment else {},
                )
            )

    for idx, q in enumerate(queries):
        if idx > 0:
            await asyncio.sleep(0.8)
        await _one(q)
    return results, errors


async def fetch_hf_daily_papers(
    client: httpx.AsyncClient,
    lookback_days: int,
    topic_keywords: list[str],
    min_upvotes: int = 10,
    bucket: str = "frontier_hot",
    today: date | None = None,
) -> tuple[list[PaperCandidate], list[str]]:
    """Fetch recent hot papers from HuggingFace Daily Papers API (free, no key)."""
    results: list[PaperCandidate] = []
    errors: list[str] = []

    try:
        resp = await client.get(
            "https://huggingface.co/api/daily_papers",
            params={"limit": "100"},
            timeout=20.0,
        )
        resp.raise_for_status()
        items = resp.json()
    except Exception as exc:
        errors.append(f"hf_daily_papers: {exc}")
        return results, errors

    ref_today = today or date.today()
    cutoff = ref_today - timedelta(days=max(lookback_days, 14))
    kw_lower = [k.lower() for k in topic_keywords]

    for row in items if isinstance(items, list) else []:
        paper = row.get("paper") or {}
        title = (paper.get("title") or row.get("title") or "").strip()
        if not title:
            continue
        upvotes = int(paper.get("upvotes") or row.get("upvotes") or 0)
        if upvotes < min_upvotes:
            continue

        pub_raw = (row.get("publishedAt") or paper.get("publishedAt") or "").strip()
        pub_date_str = pub_raw[:10]
        try:
            pub_dt = date.fromisoformat(pub_date_str)
        except ValueError:
            pub_dt = None
        if pub_dt and pub_dt < cutoff:
            continue

        abstract = (paper.get("summary") or row.get("summary") or "").strip()
        ai_summary = (paper.get("ai_summary") or "").strip()
        haystack = f"{title} {abstract} {ai_summary}".lower()
        matched_kws = [k for k in kw_lower if k in haystack]
        if kw_lower and not matched_kws:
            continue

        arxiv_id = normalize_arxiv_id(paper.get("id") or "")
        authors = [
            (a.get("name") or "").strip()
            for a in (paper.get("authors") or [])
            if isinstance(a, dict) and a.get("name")
        ][:8]
        code_url = (paper.get("githubRepo") or extract_code_url(abstract) or "").strip()
        cid = make_canonical_id(title, arxiv_id=arxiv_id, fallback_prefix="hf")
        results.append(
            PaperCandidate(
                id=cid,
                title=title,
                authors=authors,
                venue="HuggingFace Daily Papers",
                published_date=pub_date_str,
                year=pub_dt.year if pub_dt else None,
                bucket=bucket,
                source="hf_daily",
                upvotes=upvotes,
                abstract=(abstract or ai_summary)[:2000],
                url=f"https://huggingface.co/papers/{arxiv_id}" if arxiv_id else "",
                pdf_url=f"https://arxiv.org/pdf/{arxiv_id}.pdf" if arxiv_id else "",
                code_url=code_url,
                arxiv_id=arxiv_id,
                extra={
                    "ai_summary": ai_summary[:500] if ai_summary else "",
                    "matched_keywords": matched_kws[:6],
                },
            )
        )

    return results, errors


async def fetch_usenix_security(
    client: httpx.AsyncClient,
    years: list[int],
    domain_keywords: list[str],
    since_date: date | None = None,
    bucket: str = "core_top_venue",
) -> tuple[list[PaperCandidate], list[str]]:
    """Fetch accepted papers directly from official USENIX Security technical sessions pages."""
    results: list[PaperCandidate] = []
    errors: list[str] = []
    kw_lower = [k.lower() for k in domain_keywords if k.strip()]

    article_re = re.compile(
        r'<article\b[^>]*class="[^"]*node-paper[^"]*"[^>]*>(.*?)</article>',
        re.S | re.I,
    )
    title_re = re.compile(
        r'<h2[^>]*>\s*<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>',
        re.S | re.I,
    )
    people_re = re.compile(
        r'field-name-field-paper-people-text.*?<p>(.*?)</p>',
        re.S | re.I,
    )
    desc_re = re.compile(
        r'field-name-field-paper-description-long[^>]*>(.*?)</div>',
        re.S | re.I,
    )

    for yr in sorted(set(years), reverse=True):
        if since_date and date(yr, 8, 15) < since_date:
            continue
        short_yr = str(yr)[-2:]
        page_url = f"https://www.usenix.org/conference/usenixsecurity{short_yr}/technical-sessions"
        try:
            resp = await client.get(page_url, timeout=25.0)
            if resp.status_code == 404:
                continue
            resp.raise_for_status()
            page_html = resp.text
        except Exception as exc:
            errors.append(f"usenix_security({yr}): {exc}")
            continue

        for block in article_re.findall(page_html):
            tm = title_re.search(block)
            if not tm:
                continue
            rel_url, raw_title = tm.group(1).strip(), tm.group(2)
            title = html.unescape(re.sub(r"<[^>]+>", "", raw_title))
            title = re.sub(r"\s+", " ", title).strip()
            if not title:
                continue

            dm = desc_re.search(block)
            abstract = ""
            if dm:
                abstract = html.unescape(re.sub(r"<[^>]+>", " ", dm.group(1)))
                abstract = re.sub(r"\s+", " ", abstract).strip()

            haystack = f"{title} {abstract}".lower()
            matched = [k for k in kw_lower if k in haystack]
            if kw_lower and not matched:
                continue

            authors: list[str] = []
            pm = people_re.search(block)
            if pm:
                clean_people = re.sub(r"<em[^>]*>.*?</em>", "", pm.group(1), flags=re.S | re.I)
                clean_people = html.unescape(re.sub(r"<[^>]+>", "", clean_people))
                for part in re.split(r"[;,]|\band\b", clean_people):
                    name = part.strip(" .;")
                    if len(name) >= 3:
                        authors.append(name)

            full_url = (
                rel_url if rel_url.startswith("http") else f"https://www.usenix.org{rel_url}"
            )
            cid = make_canonical_id(title, fallback_prefix=f"usenix{short_yr}")
            results.append(
                PaperCandidate(
                    id=cid,
                    title=title,
                    authors=authors[:8],
                    venue=f"USENIX Security {yr}",
                    published_date=f"{yr}-08-01",
                    year=yr,
                    bucket=bucket,
                    source="usenix",
                    abstract=abstract[:2000],
                    url=full_url,
                    code_url=extract_code_url(abstract),
                    is_top_venue=True,
                    extra={"matched_keywords": matched[:6]},
                )
            )

    return results, errors


async def fetch_hn_stories(
    client: httpx.AsyncClient,
    queries: list[str],
    lookback_days: int = 7,
    min_points: int = 40,
    bucket: str = "frontier_news",
    today: date | None = None,
) -> tuple[list[PaperCandidate], list[str]]:
    """Fetch recent high-signal AI / Embodied / Robotics news from HackerNews Algolia API (free, no key)."""
    results: list[PaperCandidate] = []
    errors: list[str] = []
    ref_today = today or date.today()
    since_dt = datetime(ref_today.year, ref_today.month, ref_today.day, tzinfo=timezone.utc) - timedelta(
        days=lookback_days
    )
    since_ts = int(since_dt.timestamp())

    for idx, q in enumerate(queries):
        if idx > 0:
            await asyncio.sleep(0.2)
        params = {
            "query": q,
            "tags": "story",
            "numericFilters": f"created_at_i>{since_ts},points>{min_points}",
            "hitsPerPage": "20",
        }
        try:
            resp = await client.get(
                "https://hn.algolia.com/api/v1/search_by_date",
                params=params,
                timeout=15.0,
            )
            resp.raise_for_status()
            data = resp.json()
        except Exception as exc:
            errors.append(f"hn({q[:28]}): {exc}")
            continue

        for hit in data.get("hits") or []:
            title = (hit.get("title") or "").strip()
            if not title:
                continue
            story_id = str(hit.get("objectID") or "")
            url = (hit.get("url") or f"https://news.ycombinator.com/item?id={story_id}").strip()
            points = int(hit.get("points") or 0)
            comments = int(hit.get("num_comments") or 0)
            created_at = (hit.get("created_at") or "")[:10]
            cid = f"hn:{story_id}" if story_id else make_canonical_id(title, fallback_prefix="hn")
            results.append(
                PaperCandidate(
                    id=cid,
                    title=title,
                    venue="HackerNews",
                    published_date=created_at,
                    bucket=bucket,
                    source="hackernews",
                    upvotes=points,
                    url=url,
                    abstract=f"HN points={points}, comments={comments}, discussion=https://news.ycombinator.com/item?id={story_id}",
                    extra={"hn_discussion": f"https://news.ycombinator.com/item?id={story_id}", "comments": comments},
                )
            )

    return results, errors


async def fetch_github_trending_repos(
    client: httpx.AsyncClient,
    queries: list[str],
    lookback_days: int = 14,
    min_stars: int = 80,
    bucket: str = "frontier_news",
    today: date | None = None,
) -> tuple[list[PaperCandidate], list[str]]:
    """Fetch fast-rising open-source Embodied AI / Robotics / LLM repos via GitHub Search API (free)."""
    results: list[PaperCandidate] = []
    errors: list[str] = []
    ref_today = today or date.today()
    since_str = (ref_today - timedelta(days=lookback_days)).isoformat()

    for idx, q in enumerate(queries):
        if idx > 0:
            await asyncio.sleep(0.35)
        full_q = f"({q}) pushed:>={since_str} stars:>={min_stars}"
        params = {"q": full_q, "sort": "updated", "order": "desc", "per_page": "12"}
        try:
            resp = await client.get(
                "https://api.github.com/search/repositories",
                params=params,
                headers={"Accept": "application/vnd.github+json"},
                timeout=15.0,
            )
            if resp.status_code == 403:
                # Rate-limited on shared IP; skip silently without blocking digest
                errors.append("github_search: rate-limited (skipped)")
                break
            resp.raise_for_status()
            data = resp.json()
        except Exception as exc:
            errors.append(f"github({q[:28]}): {exc}")
            continue

        for repo in data.get("items") or []:
            full_name = (repo.get("full_name") or "").strip()
            if not full_name:
                continue
            desc = (repo.get("description") or "").strip()
            stars = int(repo.get("stargazers_count") or 0)
            pushed = (repo.get("pushed_at") or "")[:10]
            html_url = (repo.get("html_url") or "").strip()
            topics = repo.get("topics") or []
            title = f"{full_name}: {desc[:120]}" if desc else full_name
            results.append(
                PaperCandidate(
                    id=f"gh:{full_name.lower()}",
                    title=title,
                    venue="GitHub Open Source",
                    published_date=pushed,
                    bucket=bucket,
                    source="github",
                    upvotes=stars,
                    url=html_url,
                    code_url=html_url,
                    abstract=f"{desc} (stars={stars}, topics={', '.join(topics[:6])})".strip(),
                    extra={"stars": stars, "topics": topics[:8]},
                )
            )

    return results, errors
