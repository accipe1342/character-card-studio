"""
lore_crawler.py — Multi-page lore scraping
==========================================
Crawls multiple wiki pages starting from a seed URL and builds a
lorebook project from the results. Used by the Lore Studio's
multi-URL mode.

MAIN ENTRY POINT
----------------
crawl_worldbook(seed_url, max_pages, max_depth, crawl_id,
                provider, model, job_id, update_job) -> None
    Spawns a BFS crawl from seed_url, scrapes each page it finds,
    generates a lore entry for each, and saves them to the DB under
    the given crawl_id. Runs in a background thread.

    seed_url    Starting wiki page URL
    max_pages   Hard cap on total pages scraped (default 20)
    max_depth   BFS depth limit (1 = seed page only, 2 = seed + links)
    crawl_id    DB ID of the lore_crawls row to attach entries to
    provider    AI provider string ("nanogpt"|"openrouter"|"local")
    model       Model ID string
    job_id      Job ID for progress updates via update_job()
    update_job  Callback: update_job(job_id, status, stage, progress, message)

CRAWL BEHAVIOUR
---------------
- Only follows links that stay on the same wiki domain
- Skips Special:, Help:, User:, File:, Template:, and talk pages
  (see BLOCKED_PATH_PARTS)
- Deduplicates URLs before fetching
- Each page is scraped with scraper.scrape_url() then passed to
  generator.generate_lore_entry()
- Progress is reported back to the job system after each page

HOW TO EXTEND
-------------
- Block more page types: add patterns to BLOCKED_PATH_PARTS
- Change crawl strategy: replace the deque (BFS) with a stack (DFS)
  or a priority queue (relevance-first)
- Add crawl filtering: filter discovered links by title keywords
  before adding them to the queue
- Support non-wiki sites: modify the link-discovery logic in
  _discover_links() to handle different HTML structures
"""

from collections import deque
from urllib.parse import urljoin, urlparse, urldefrag, unquote

import re
import time

import requests
from bs4 import BeautifulSoup

from scraper import scrape_url


BLOCKED_PATH_PARTS = [
    "/wiki/Special:",
    "/wiki/Help:",
    "/wiki/User:",
    "/wiki/File:",
    "/wiki/Template:",
    "/wiki/Template_talk:",
    "/wiki/User_blog:",
    "/wiki/Forum:",
    "/wiki/Category:",
    "/wiki/Portal:",
    "/wiki/Module:",
    "/wiki/MediaWiki:",
    "/wiki/Blog:",
]

LOW_VALUE_TERMS = [
    "gallery",
    "quote",
    "quotes",
    "image",
    "images",
    "voice",
    "ending",
    "move",
    "moves",
    "gameplay",
    "weapon skin",
    "costume",
    "alternate costume",
    "trivia",
    # Terms are matched against the readable title, so they are spaced, not underscored.
    # Out-of-universe pages, all seen ranking above real lore in real crawls. A lorebook wants the
    # world, not the product: release titles, guides, trophy lists and merchandise.
    "award",
    "awards",
    "achievement",
    "achievements",
    "trophy",
    "walkthrough",
    "transcript",
    "cutscene",
    "cutscenes",
    "soundtrack",
    "album",
    "drama cd",
    "trading card",
    "trading cards",
    "cheat",
    "demo",
    "trial",
    "pachislot",
    "marketing",
    "dlc",
    "key items",
    "cache",
    "fragment",
    "difficulty",
    "novel",
    "manga",
    "comics",
    "walkthrough",
    "stub",
    "disambiguation",
]

HIGH_VALUE_TERMS = [
    "organization",
    "faction",
    "group",
    "clan",
    "order",
    "empire",
    "kingdom",
    "city",
    "planet",
    "location",
    "region",
    "history",
    "timeline",
    "event",
    "war",
    "force",
    "magic",
    "power",
    "artifact",
    "ethnicity",
    "race",
]


def same_domain(a: str, b: str) -> bool:
    return urlparse(a).netloc == urlparse(b).netloc


def normalize_url(url: str) -> str:
    clean, _frag = urldefrag(url)
    clean = clean.split("?", 1)[0]       # /wiki/Dante?action=edit is the edit form, not an article
    return clean.rstrip("/")


def is_probably_wiki_article(url: str) -> bool:
    lowered = url.lower()
    if "/wiki/" not in lowered:
        return False
    if any(part.lower() in lowered for part in BLOCKED_PATH_PARTS):
        return False
    return True


def extract_internal_links(url: str, html: str) -> list[str]:
    soup = BeautifulSoup(html, "html.parser")
    links: list[str] = []
    seen: set[str] = set()

    for a in soup.select("a[href]"):
        href = a.get("href", "").strip()
        if not href or href.startswith("#"):
            continue

        full = normalize_url(urljoin(url, href))

        if not same_domain(url, full):
            continue

        if not is_probably_wiki_article(full):
            continue

        if full in seen:
            continue

        seen.add(full)
        links.append(full)

    return links


def _page_title(url: str) -> str:
    """The article title a URL points at, readable. Scoring looks at this and not the whole URL:
    the host name is not part of the title, and matching inside it produces nonsense."""
    tail = unquote(url).split("/wiki/")[-1]
    return tail.replace("_", " ").strip().lower()


def _mentions(title: str, terms) -> bool:
    """Whole words only.

    Substring matching is what made "Devil May Cry 2 HD Awards" score as highly as a faction page:
    "war" is inside "Awards". "Cache Locations" matched "location", "Power Rangers" matched "power".
    In six real crawls this put orb-cache guides and trophy lists above Vergil, Sparda and Mundus."""
    return any(re.search(rf"\b{re.escape(term)}\b", title) for term in terms)


def score_link(url: str, anchor_text: str = "") -> int:
    score = 0
    title = _page_title(url)
    anchor = anchor_text.strip().lower()

    if "/wiki/" in url.lower():
        score += 1

    if _mentions(title, HIGH_VALUE_TERMS):
        score += 4

    if _mentions(title, LOW_VALUE_TERMS) or _mentions(anchor, LOW_VALUE_TERMS):
        score -= 4

    # Slight preference for cleaner article URLs
    if title and ":" not in title:
        score += 1

    # Prefer links with readable anchor text
    if anchor and len(anchor) >= 3:
        score += 1

    return score


CRAWL_DELAY = 0.5                    # seconds between pages
_SESSION = requests.Session()        # one session for the whole crawl: a wiki hands out a clearance
                                     # cookie on the first page and expects it back on the next


def fetch_html(url: str, timeout: int = 20) -> str:
    """Same headers, back-off and session as the scraper. A lone "Mozilla/5.0" with no Accept
    headers, from a new connection each time, is what wikis turn away with a 403."""
    from scraper import _get          # local import: the crawler is imported before scraper in some paths

    return _get(_SESSION, url, timeout=timeout).text


def crawl_worldbook(seed_url: str, max_pages: int = 10, max_depth: int = 1) -> list[dict]:
    seed_url = normalize_url(seed_url)

    seen: set[str] = set()
    queued: set[str] = {seed_url}
    queue = deque([(seed_url, 0)])
    results: list[dict] = []

    while queue and len(results) < max_pages:
        url, depth = queue.popleft()
        queued.discard(url)

        if url in seen:
            continue
        seen.add(url)

        try:
            source = scrape_url(url)
            results.append(
                {
                    "url": url,
                    "depth": depth,
                    "source": source,
                }
            )

            if depth >= max_depth:
                continue

            if results:                  # not before the first page
                time.sleep(CRAWL_DELAY)
            # Links come from the HTML the scrape already returned - for a wiki, the article body the
            # API gave us. Fetching the page again doubles the requests, and on Fandom the plain page
            # sits behind a bot challenge that api.php does not: the scrape succeeds and this 403s,
            # so the crawl used to find the seed and no links at all.
            html = source.get("raw_html") or fetch_html(url)
            soup = BeautifulSoup(html, "html.parser")

            scored_links: list[tuple[int, str]] = []

            for a in soup.select("a[href]"):
                href = a.get("href", "").strip()
                if not href or href.startswith("#"):
                    continue

                full = normalize_url(urljoin(url, href))

                if not same_domain(url, full):
                    continue

                if not is_probably_wiki_article(full):
                    continue

                if full in seen or full in queued:
                    continue

                anchor_text = a.get_text(" ", strip=True)
                score = score_link(full, anchor_text)

                if score <= 0:
                    continue

                scored_links.append((score, full))

            scored_links.sort(key=lambda x: x[0], reverse=True)

            for _score, link in scored_links[:15]:
                queue.append((link, depth + 1))
                queued.add(link)

        except Exception as e:
            print(f"[LORE CRAWLER] Failed to process {url}: {e}")
            continue

    return results