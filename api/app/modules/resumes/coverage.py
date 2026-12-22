"""Which of the profile's lines go into the resume: greedy weighted coverage of what the job asks.

Scoring each line alone picks three lines about the same technology and leaves a requirement without any. Here
every technology the job asks has a weight (where the job names it), and the line that adds the most weight
not shown yet is picked next (the greedy algorithm for weighted maximum coverage). No AI, nothing written:
the engine only chooses among the person's own lines, and the same input always gives the same choice."""

from __future__ import annotations

from collections.abc import Mapping, Sequence, Set
from dataclasses import dataclass

TITLE_WEIGHT = 3.0
REQUIREMENT_WEIGHT = 2.0
ACTIVITY_WEIGHT = 1.0
# what a technology already shown still counts: a second line about it beats a line about nothing the job asks
REPEAT = 0.25
# a number (a measured result) breaks ties
NUMBER_BONUS = 0.1


@dataclass(frozen=True)
class Line:
    """One line that can be picked: its section, the technologies it names (keys), and if it has a number."""

    section: int
    names: frozenset[str]
    measured: bool = False


def weigh(title: Set[str], requirements: Set[str], activities: Set[str]) -> dict[str, float]:
    """Technology key -> weight, by the most important place the job names it."""
    weights = dict.fromkeys(activities, ACTIVITY_WEIGHT)
    weights.update(dict.fromkeys(requirements, REQUIREMENT_WEIGHT))
    weights.update(dict.fromkeys(title, TITLE_WEIGHT))
    return weights


def pick(lines: Sequence[Line], weights: Mapping[str, float], per_section: int) -> list[int]:
    """The indexes of the picked lines, in the order picked, at most ``per_section`` of each section. Ties
    keep the person's order."""
    shown: set[str] = set()
    room = {x.section: per_section for x in lines}
    left = list(range(len(lines)))
    picked: list[int] = []

    def gain(i: int) -> float:
        named = sum(weights.get(k, 0) * (REPEAT if k in shown else 1) for k in sorted(lines[i].names))
        return named + (NUMBER_BONUS if lines[i].measured else 0)

    while left:
        best = max(left, key=lambda i: (gain(i), -i))
        left.remove(best)
        picked.append(best)
        shown |= lines[best].names
        room[lines[best].section] -= 1
        if not room[lines[best].section]:
            left = [i for i in left if lines[i].section != lines[best].section]
    return picked
