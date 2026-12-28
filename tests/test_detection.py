"""Rules tested directly on annotated words, independently of any OCR engine."""

import pytest

from maskgrove.detection import Hit, Word, detect
from tools.benchmark import score


def word(text, x=10, y=12, w=60) -> Word:
    return Word(text, (x, y, w, 10), 0.9)


def test_email_reconstructed_with_padding_clipped_at_image_edges():
    tokens = [
        word("ana", 0, 0, 15),
        word("+", 16, 0, 5),
        word("work", 23, 0, 20),
        word("@", 44, 0, 8),
        word("example", 53, 0, 35),
        word(".", 89, 0, 3),
        word("org", 93, 0, 14),
    ]
    assert detect([tokens], 108, 12) == [
        Hit("email", "ana+work@example.org", (0, 0, 108, 12), False, "email")
    ]


def test_do_not_join_columns_or_adjacent_lines():
    assert not detect([[word("ana@"), word("example.org", 150)]], 250, 50)
    assert not detect([[word("ana@")], [word("example.org", 71, 23)]], 250, 50)


@pytest.mark.parametrize("value", ["10.1.2.3", "172.16.0.1", "192.168.0.254", "0.255.0.255"])
def test_accept_four_valid_octets_and_remove_delimiters(value):
    hits = detect([[word(f"({value}:80)")]], 150, 100)
    assert hits == [Hit("ipv4", value, (7, 9, 66, 16), False, "ipv4")]


@pytest.mark.parametrize("value", ["256.0.0.0", "1.2.3.999", "2.4.1", "1.2.3.4.5", "1000.2.3.4"])
def test_reject_invalid_addresses(value):
    assert not detect([[word(value)]], 150, 100)


@pytest.mark.parametrize("prefix", ["Build", "Versione", "version:", "VER.", "firmware", "release"])
def test_identical_values_with_independent_context(prefix):
    lines = [
        [word(prefix), word("10.1.2.3", 110)],
        [word("IP", y=40)],
        [word("10.1.2.3", 110, 40)],
    ]
    build, address = detect(lines, 200, 80)
    assert build.text == address.text
    assert build.rect != address.rect
    assert build.kind == address.kind == "ipv4"
    assert build.uncertain and build.reason == "version"
    assert not address.uncertain and address.reason == "ipv4"


def test_hide_values_in_representations_and_preserve_every_occurrence():
    text = "sample@example.test"
    words = [word(text), word(text, 120)]
    hits = detect([words], 250, 100)
    assert len(hits) == 2 and hits[0].rect != hits[1].rect
    assert text not in repr(words) and text not in repr(hits)


def test_score_keeps_reading_classification_and_coverage_separate():
    label = {"text": "10.1.2.3", "action": "auto", "kind": "ipv4", "rect": [10, 12, 60, 10]}
    lines = [[word(label["text"])]]
    assert score([label], [], [])["ipv4"]["read_miss"] == 1
    assert score([label], lines, [])["ipv4"]["rule_miss"] == 1
    partial = Hit("ipv4", "10.1.2.8", (15, 12, 55, 10), False, "ipv4")
    tally = score([label], lines, [partial, partial])["ipv4"]
    assert tally == {"expected": 1, "found": 1, "transcription": 1, "partial": 1, "extra": 1}


def test_vertical_headers_keep_two_identical_values_independent():
    lines = [
        [word("Build", 135), word("IP", 300)],
        [word("Product", 10, 39), word("10.1.2.3", 130, 39), word("10.1.2.3", 300, 39)],
    ]
    first, second = detect(lines, 400, 80)
    assert first.uncertain and first.reason == "version"
    assert not second.uncertain and second.reason == "ipv4"


def test_unrelated_or_obsolete_heading_is_ignored():
    result = detect([[word("Version")], [word("1.2.3.4", 10, 99)]], 180, 160)
    assert not result[0].uncertain
    result = detect([[word("Build")], [word("IP", 10, 28)], [word("10.1.2.3", 10, 44)]], 180, 160)
    assert not result[0].uncertain
