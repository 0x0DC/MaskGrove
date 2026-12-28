"""Suggestions belong to one location, even when two values read identically."""

from dataclasses import replace

from maskgrove.detection import Hit
from maskgrove.session import Session

IP = Hit("ipv4", "10.1.2.3", (2, 20, 72, 22), False, "ipv4")
BUILD = replace(IP, rect=(2, 120, 72, 22), reason="version", uncertain=True)


def test_refresh_preserves_manual_edits_and_rechecks_conflicts():
    s = Session()
    s.merge([IP, BUILD])
    ip, version = s.state.regions
    assert not s.dirty
    s.edit(version.key, decision="exclude")
    manual = s.add((50, 42, 30, 18))
    correction = (1, 21, 85, 23)
    s.edit(ip.key, rect=correction)
    s.merge([BUILD, IP, IP])
    assert len(s.state.regions) == 3 and not s.can_undo
    assert s.state.get(ip.key).rect == correction
    assert s.state.get(manual).kind == "manual"
    assert s.state.get(version.key).decision == "exclude"
    assert not s.state.group("review")
    shifted = replace(IP, rect=(3, 21, 72, 22))
    s.merge([shifted, BUILD])
    assert {r.rect for r in s.state.group("review")} == {correction, shifted.rect}
    assert [r.key for r in s.state.group("cover")] == [manual]
    assert IP.text not in repr(s.state)


def test_category_does_not_hide_unseen_ambiguity():
    s = Session()
    s.merge([IP])
    s.enable("ipv4", False)
    s.merge([IP])
    assert len(s.state.group("exclude")) == 1
    s.merge([IP, BUILD])
    assert not s.state.disabled and len(s.state.group("review")) == 1
    s.merge([])
    assert len(s.state.group("review")) == 2


def test_history_is_bounded_and_revision_is_monotonic():
    s = Session()
    key = s.add((0, 0, 10, 10))
    for x in range(1, 130):
        s.edit(key, rect=(x, 0, 10, 10))
    for _ in range(100):
        revision = s.revision
        s.undo()
        assert s.revision > revision
    assert not s.can_undo and s.can_redo
    s.redo()
    s.remove(key)
    assert not s.can_redo and not s.dirty


def test_new_reading_in_previously_excluded_position_must_be_reviewed():
    s = Session()
    s.merge([IP])
    s.edit(s.state.regions[0].key, decision="exclude")
    s.merge([replace(IP, text="10.1.2.4")])
    assert len(s.state.group("review")) == 1
