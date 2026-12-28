"""Image-space review state. No file names, pixels or persistent history."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from itertools import count
from typing import Literal, Protocol

Box = tuple[int, int, int, int]
Decision = Literal["cover", "review", "exclude"]


class Suggestion(Protocol):
    kind: str
    text: str
    reason: str
    rect: Box
    uncertain: bool


@dataclass(frozen=True)
class Region:
    key: int
    rect: Box
    kind: str = "manual"
    reason: str = "manual"
    text: str = field(default="", repr=False)
    decision: Decision = "cover"
    origin: Box | None = None

    @property
    def identity(self):
        return self.kind, self.text, self.origin


@dataclass(frozen=True)
class State:
    regions: tuple[Region, ...] = ()
    # Remember individual choices when a whole category is disabled.
    disabled: frozenset[str] = frozenset()

    def status(self, region: Region) -> Decision:
        return "exclude" if region.kind in self.disabled else region.decision

    def group(self, status: Decision):
        return [r for r in self.regions if self.status(r) == status]

    def get(self, key: int | None):
        return next((r for r in self.regions if r.key == key), None)


class Session:
    def __init__(self):
        self._keys = count(1)
        self._undo: list[State] = []
        self._redo: list[State] = []
        self.state = State()
        self.saved = self.state
        self.revision = 0

    @property
    def dirty(self):
        return self.state != self.saved

    @property
    def can_undo(self):
        return bool(self._undo)

    @property
    def can_redo(self):
        return bool(self._redo)

    def _apply(self, new: State):
        if self.state != new:
            self._undo = self._undo[-99:] + [self.state]
            self._redo.clear()
            self.state = new
            self.revision += 1

    def undo(self):
        if self._undo:
            self._redo.append(self.state)
            self.state = self._undo.pop()
            self.revision += 1

    def redo(self):
        if self._redo:
            self._undo.append(self.state)
            self.state = self._redo.pop()
            self.revision += 1

    def add(self, rect: Box) -> int:
        region = Region(next(self._keys), rect)
        self._apply(replace(self.state, regions=(*self.state.regions, region)))
        return region.key

    def edit(self, key: int, **changes):
        rows = tuple(replace(r, **changes) if r.key == key else r for r in self.state.regions)
        self._apply(replace(self.state, regions=rows))

    def remove(self, key: int):
        old = self.state.get(key)
        if old is not None and old.kind == "manual":
            self._apply(
                replace(self.state, regions=tuple(r for r in self.state.regions if r.key != key))
            )
        elif old is not None:
            self.edit(key, decision="exclude")

    def enable(self, kind: str, enabled: bool):
        assert kind in ("email", "ipv4")
        disabled = self.state.disabled
        self._apply(
            replace(self.state, disabled=disabled - {kind} if enabled else disabled | {kind})
        )

    def merge(self, suggestions: list[Suggestion]):
        """Only identical occurrences inherit previous choices. Retain unmatched covers for review."""
        pristine = not self.dirty and not self.state.regions
        old = {r.identity: r for r in self.state.regions if r.origin is not None}
        rows = [r for r in self.state.regions if r.origin is None]
        incoming = {(s.kind, s.text, s.rect) for s in suggestions}
        conflicts = {(r.kind, r.text) for r in old.values() if r.identity not in incoming}
        previous_positions = {
            (r.kind, r.origin) for r in old.values() if r.identity not in incoming
        }
        seen = set()
        for hit in suggestions:
            identity = (hit.kind, hit.text, hit.rect)
            if identity in seen:
                continue
            seen.add(identity)
            previous = old.pop(identity, None)
            if previous is not None and previous.reason == hit.reason:
                rows.append(previous)
            else:
                ambiguous = (
                    hit.uncertain
                    or previous is not None
                    or (hit.kind, hit.text) in conflicts
                    or (hit.kind, hit.rect) in previous_positions
                )
                rows.append(
                    Region(
                        next(self._keys),
                        hit.rect,
                        hit.kind,
                        hit.reason,
                        hit.text,
                        "review" if ambiguous else "cover",
                        hit.rect,
                    )
                )
                if (
                    previous is not None
                    and previous.rect != hit.rect
                    and previous.decision != "exclude"
                ):
                    rows.append(
                        replace(previous, decision="review", reason="previous", origin=None)
                    )
        for region in old.values():
            if region.decision != "exclude":
                rows.append(replace(region, decision="review", reason="previous"))
        # A scan is a history boundary. Undo must never revert to a pre-scan document
        # while the interface claims the analysis is complete.
        # A category decision only covers the occurrences the user saw.
        # Re-enable it if a rescan changes the set, including possible conflicts.
        new_review = {r.kind for r in rows if r.origin and self.state.get(r.key) != r}
        self.state = State(tuple(rows), self.state.disabled - new_review)
        if pristine:
            self.saved = self.state
        self._undo.clear()
        self._redo.clear()
        self.revision += 1
