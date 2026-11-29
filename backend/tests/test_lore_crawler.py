"""The lorebook crawler takes links from the HTML the scrape already returned.

On a Fandom wiki behind a Cloudflare managed challenge, api.php answers and the plain page does not.
The crawler used to scrape the seed through the API and then fetch the plain page again purely to
harvest links, which was refused - so a crawl found the seed, no links, and spent its retries on a
route that was never going to answer. Measured on a real wiki: 1 page before, 12 after.
"""
import lore_crawler


SEED = "https://example.fandom.com/wiki/Alpha"

ARTICLE = """<div class="mw-parser-output">
  <p>Alpha works with <a href="/wiki/Beta">Beta</a> in <a href="/wiki/Gamma_City">Gamma City</a>.</p>
  <p>See also <a href="/wiki/Delta">Delta</a>, and <a href="#top">the top</a>.</p>
</div>"""


def _fake_scrape(url):
    name = url.rsplit("/", 1)[-1].replace("_", " ")
    return {"url": url, "title": name, "page_name": name, "raw_html": ARTICLE,
            "raw_infobox": {}, "raw_sections": {}, "normalized": {}}


def test_links_come_from_the_scrape_not_a_second_fetch(monkeypatch):
    fetched = []
    monkeypatch.setattr(lore_crawler, "scrape_url", _fake_scrape)
    monkeypatch.setattr(lore_crawler, "fetch_html",
                        lambda url, timeout=20: fetched.append(url) or ARTICLE)
    monkeypatch.setattr(lore_crawler.time, "sleep", lambda *_: None)

    results = lore_crawler.crawl_worldbook(SEED, max_pages=5, max_depth=1)

    assert fetched == [], f"the crawler fetched the plain page again: {fetched}"
    urls = [r["url"] for r in results]
    assert SEED in urls
    assert len(urls) > 1, f"no links were followed: {urls}"       # not a vacuous pass
    assert any(u.endswith("/Beta") for u in urls), urls


def test_a_scrape_without_raw_html_still_falls_back_to_fetching(monkeypatch):
    """Non-wiki pages reached through the generic path do carry raw_html, but a source that somehow
    has none must not silently stop finding links."""
    fetched = []
    monkeypatch.setattr(lore_crawler, "scrape_url",
                        lambda url: {**_fake_scrape(url), "raw_html": ""})
    monkeypatch.setattr(lore_crawler, "fetch_html",
                        lambda url, timeout=20: (fetched.append(url), ARTICLE)[1])
    monkeypatch.setattr(lore_crawler.time, "sleep", lambda *_: None)

    results = lore_crawler.crawl_worldbook(SEED, max_pages=5, max_depth=1)

    assert fetched, "with no raw_html the crawler must still fetch the page for links"
    assert len([r["url"] for r in results]) > 1
