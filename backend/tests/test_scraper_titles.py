"""A Fandom URL carries its title percent-encoded; the API has to be asked for the real one.

Found in a real crawl log: .../wiki/Street_Fighter_II:_Yomigaeru_Fujiwara-ky%C5%8D asked api.php for a
title still containing "%C5%8D". No such page exists, so the answer had no "parse" key, the scrape fell
back to fetching the plain page, and Fandom refused that with a 403. Any title with an accent, an
apostrophe or a non-Latin character hit this - common on the anime and game wikis this app is for.
"""
import pytest

import scraper


class _Resp:
    def __init__(self, payload):
        self._payload = payload
        self.status_code = 200
        self.headers = {}

    def raise_for_status(self):
        pass

    def json(self):
        return self._payload


PARSE = {"parse": {"title": "T", "text": "<div class='mw-parser-output'><p>Body text here.</p></div>"}}


def _capture(monkeypatch):
    seen = {}

    def fake_get(self, url, params=None, headers=None, timeout=None):
        seen["url"], seen["params"] = url, params or {}
        return _Resp(PARSE)

    monkeypatch.setattr(scraper.requests.Session, "get", fake_get)
    return seen


@pytest.mark.parametrize("url, title", [
    ("https://streetfighter.fandom.com/wiki/Street_Fighter_II:_Yomigaeru_Fujiwara-ky%C5%8D",
     "Street Fighter II: Yomigaeru Fujiwara-kyō"),
    ("https://streetfighter.fandom.com/wiki/Street_Fighter_Alpha:_Warriors%27_Dreams",
     "Street Fighter Alpha: Warriors' Dreams"),
    ("https://example.fandom.com/wiki/Plain_Title", "Plain Title"),          # unaffected
])
def test_the_api_is_asked_for_the_decoded_title(monkeypatch, url, title):
    seen = _capture(monkeypatch)
    scraper.scrape_url(url)
    assert seen["params"].get("page") == title
    assert "%" not in seen["params"].get("page", ""), seen["params"]


def test_the_page_url_it_reports_back_is_still_a_real_url(monkeypatch):
    """page_name is decoded for the API, but the url field must stay usable as a link."""
    _capture(monkeypatch)
    out = scraper.scrape_url("https://streetfighter.fandom.com/wiki/Street_Fighter_Alpha:_Warriors%27_Dreams")
    assert out["url"].startswith("https://streetfighter.fandom.com/wiki/")
    assert " " not in out["url"]


def test_a_redirect_title_is_followed_to_the_real_article(monkeypatch):
    """Resident Evil's "Leon S. Kennedy" is a redirect. Without asking the API to follow it, the
    scrape returned the stub - about a thousand characters holding one link - so a card made from
    that URL was built from nothing and a crawl burned its depth stepping to the real page."""
    seen = _capture(monkeypatch)
    scraper.scrape_url("https://residentevil.fandom.com/wiki/Leon_S._Kennedy")
    assert str(seen["params"].get("redirects")) in ("1", "True"), seen["params"]
