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


def _fake_scrape(url, session=None):
    """The shape scrape_url really returns, which the crawl job reads more of than the crawler does."""
    name = url.rsplit("/", 1)[-1].replace("_", " ")
    return {"wiki_base": "https://example.fandom.com", "page_name": name, "url": url, "title": name,
            "raw_html": ARTICLE, "raw_infobox": {"Age": "19"},
            "raw_sections": {"history": "She trained for years."},
            "uncategorized_sections": {},
            "normalized": {"infobox": {"Age": "19"}, "raw_sections": {}}}


def test_links_come_from_the_scrape_not_a_second_fetch(monkeypatch):
    fetched = []
    monkeypatch.setattr(lore_crawler, "scrape_url", _fake_scrape)
    monkeypatch.setattr(lore_crawler, "fetch_html",
                        lambda url, timeout=20: fetched.append(url) or ARTICLE)
    monkeypatch.setattr(lore_crawler, "CRAWL_DELAY", 0)   # not time.sleep: that is the shared module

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
    monkeypatch.setattr(lore_crawler, "CRAWL_DELAY", 0)   # not time.sleep: that is the shared module

    results = lore_crawler.crawl_worldbook(SEED, max_pages=5, max_depth=1)

    assert fetched, "with no raw_html the crawler must still fetch the page for links"
    assert len([r["url"] for r in results]) > 1


def test_the_lore_crawl_route_builds_a_project(client, H, monkeypatch):
    """The whole LORE crawl path: POST /api/lore/crawl/start -> job thread -> crawl_worldbook ->
    entries. app.py calls crawl_worldbook from a job runner, so nothing else in the suite reaches
    the code this file is about through the route a user actually triggers."""
    import json as _json
    import time as _time

    import app as A
    import generator

    monkeypatch.setattr(lore_crawler, "scrape_url", _fake_scrape)
    monkeypatch.setattr(A, "scrape_url", _fake_scrape)
    # recorded, not raised: the crawl job catches per-page exceptions, so a pytest.fail in here is
    # swallowed and the test passes anyway. Assert on the record after the job has finished instead.
    refetched = []
    monkeypatch.setattr(lore_crawler, "fetch_html",
                        lambda url, timeout=20: (refetched.append(url), ARTICLE)[1])
    monkeypatch.setattr(lore_crawler, "CRAWL_DELAY", 0)   # not time.sleep: that is the shared module
    monkeypatch.setattr(generator, "_request", lambda *a, **k: {
        "valid": True, "reason": "ok",
        "entries": [{"name": "Beta", "content": "Alpha's partner.", "keywords": ["Beta"]}]})

    r = client.post("/api/lore/crawl/start",
                    json={"seed_url": SEED, "max_pages": 3, "max_depth": 1,
                          "provider": "local", "model": "m"},
                    headers={**H, "Origin": "http://localhost:5173"})
    assert r.status_code == 200, r.get_data(as_text=True)[:200]
    job = r.get_json()["job_id"]
    for _ in range(400):
        st = client.get(f"/api/job/{job}", headers=H).get_json()
        if st.get("status") in ("done", "failed"):
            break
        _time.sleep(0.05)
    assert st["status"] == "done", f"{st.get('status')}: {str(st.get('message'))[:200]}"

    assert refetched == [], f"the route re-fetched the plain page: {refetched}"

    import database
    projects = database.list_lore_projects()
    assert projects, "the crawl finished without creating a lore project"
