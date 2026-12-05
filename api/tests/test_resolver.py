import json
from app.resolver import Resolver, UnresolvableDifficulty, parse_leetcode_number
import pytest


def no_fetch(url):
    raise RuntimeError("no network")


def test_known_pairs(paths):
    r = Resolver(*paths, fetch=no_fetch)
    x = r.resolve("neetcode", "duplicate-integer")
    assert (x.problem_key, x.problem_number) == ("contains-duplicate", 217)
    assert r.resolve("neetcode", "two-integer-sum").problem_key == "two-sum"
    assert r.resolve("neetcode", "concatenation-of-array").problem_number == 1929


def test_neetcode_only(paths):
    x = Resolver(*paths, fetch=no_fetch).resolve("neetcode", "only-here")
    assert (x.problem_key, x.problem_number, x.difficulty) == ("nc:only-here", None, "Medium")


def test_leetcode_difficulty_wins(paths):
    x = Resolver(*paths, fetch=no_fetch).resolve("neetcode", "find-duplicate-integer", difficulty="Medium")
    assert x.difficulty == "Easy" and x.site_difficulty == "Medium" and x.problem_number == 287


def test_leetcode_unknown_slug_added_to_extra(paths):
    r = Resolver(*paths, fetch=no_fetch)
    x = r.resolve("leetcode", "brand-new", "Brand New", "Hard", 9999)
    assert x.problem_key == "brand-new" and x.difficulty == "Hard"
    assert "brand-new" in json.load(open(paths[1]))["leetcode"]


def test_unknown_neetcode_live_fetch(paths):
    html = '<html><meta name="description" content="Leetcode 293. Flip Game - NeetCode"></html>'
    r = Resolver(*paths, fetch=lambda url: html)
    x = r.resolve("neetcode", "flip-game")
    assert x.problem_key == "flip-game" and x.problem_number == 293
    assert "flip-game" in json.load(open(paths[1]))["neetcode"]


def test_failed_fetch_falls_back(paths):
    x = Resolver(*paths, fetch=no_fetch).resolve("neetcode", "mystery", "Mystery", "Hard")
    assert (x.problem_key, x.difficulty) == ("nc:mystery", "Hard")


def test_no_difficulty_anywhere(paths):
    with pytest.raises(UnresolvableDifficulty):
        Resolver(*paths, fetch=no_fetch).resolve("neetcode", "mystery")


def test_parse_description():
    assert parse_leetcode_number('<meta name="description" content="Leetcode 217. Contains Duplicate">') == 217
    assert parse_leetcode_number('<meta name="description" content="Solve this problem">') is None
