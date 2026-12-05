import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import build_index as b

BY = {217: "contains-duplicate", 1: "two-sum", 287: "find-the-duplicate-number", 1929: "concatenation-of-array"}
page = lambda d: f'<html><head><title>X - NeetCode</title><meta name="description" content="{d}"></head></html>'


def test_known_pairs():
    for n, slug in BY.items():
        assert b.parse_page(page(f"Leetcode {n}. Something"), BY)[0] == slug


def test_neetcode_only():
    assert b.parse_page(page("Design a thing with a cache"), BY) == (None, None)


def test_unknown_number_is_failure():
    try:
        b.parse_page(page("Leetcode 99999. Nope"), BY)
        assert False
    except ValueError:
        pass
