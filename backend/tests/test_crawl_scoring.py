"""Which links a lorebook crawl should follow, pinned against six real crawls.

The terms were matched as substrings, so "Devil May Cry 2 HD A-war-ds" collected the +4 meant for
factions and wars, "Cache Lo-cation-s" the +4 meant for places, and "Power Rangers" the +4 meant for
powers. A real Devil May Cry crawl spent all fifteen of its queue slots on orb-cache guides and
trophy lists while Vergil, Sparda, Mundus and Temen-ni-gru sat unqueued at the base score.
"""
import pytest

from lore_crawler import is_probably_wiki_article, normalize_url, score_link

DMC = "https://devilmaycry.fandom.com/wiki/"


def _score(slug, anchor=None):
    return score_link(DMC + slug, anchor if anchor is not None else slug.replace("_", " "))


# every one of these outranked real lore in the crawl that prompted this
@pytest.mark.parametrize("slug", [
    "Devil_May_Cry_2_HD_Awards",
    "Devil_May_Cry_5_Awards",
    "Devil_May_Cry_4_Special_Edition_Awards",
    "Devil_May_Cry_Hidden_Red_Orb_Cache_Locations",
    "Devil_May_Cry_5_Blue_Orb_Fragment_Locations",
    "Devil_May_Cry_Original_Soundtrack",
    "Devil_May_Cry_5_walkthrough",
    "Devil_May_Cry_5/Transcript",
    "Devil_May_Cry_5_Steam_Trading_Cards",
    "Key_Items_in_Devil_May_Cry",
    "Devil_May_Cry_(novel)",
    "Dante/Gallery",
])
def test_out_of_universe_pages_are_dropped(slug):
    assert _score(slug) <= 0, f"{slug} still scores {_score(slug)}"


@pytest.mark.parametrize("slug", [
    "Vergil", "Sparda", "Mundus", "Temen-ni-gru", "Mallet_Island", "Nelo_Angelo",
    "Order_of_the_Sword", "Red_Grave_City", "Goat_Clan", "Force_Edge",
])
def test_lore_pages_are_kept(slug):
    assert _score(slug) > 0, f"{slug} would be dropped"


def test_lore_now_outranks_the_guides_it_used_to_lose_to():
    """The whole point: ordering, not just keeping. The top fifteen is what gets crawled."""
    lore = min(_score(s) for s in ("Vergil", "Sparda", "Mundus", "Mallet_Island"))
    junk = max(_score(s) for s in ("Devil_May_Cry_2_HD_Awards",
                                   "Devil_May_Cry_Hidden_Red_Orb_Cache_Locations",
                                   "Devil_May_Cry_5_Steam_Trading_Cards"))
    assert lore > junk, f"lore scores {lore}, out-of-universe scores {junk}"


def test_a_word_inside_another_word_is_not_a_match():
    """'war' in 'Awards', 'location' in 'Locations', 'race' in 'Embrace'."""
    assert _score("Devil_May_Cry_2_HD_Awards") < _score("Great_War")
    assert _score("Orb_Cache_Locations") < _score("Red_Grave_City")


def test_the_edit_form_is_not_an_article():
    assert normalize_url(DMC + "Dante?action=edit") == DMC.rstrip("/") + "/Dante"


@pytest.mark.parametrize("slug", ["Category:Article_stubs", "Portal:Main", "Module:Infobox",
                                  "Special:Random", "File:Dante.png"])
def test_wiki_machinery_is_not_an_article(slug):
    assert not is_probably_wiki_article(DMC + slug)
