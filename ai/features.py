"""FeatureExtractor: turns the raw events of a session into six features for every full minute.

The idea is simple: we number every second of the session (0, 1, 2, ...) and mark
  - which seconds the tab was hidden, and
  - which seconds had keyboard or mouse input.
Then each minute (seconds 0-59, 60-119, ...) is described by counting those marks.
"""
from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional

from models import ActivityLog, parse_time

FEATURE_NAMES = ["hidden_seconds", "tab_switches", "blur_count", "key_count", "mouse_count", "longest_idle"]
BATCH_SECONDS = 10


@dataclass
class MinuteFeatures:
    """The six features of one minute of a study session."""
    hidden_seconds: float
    tab_switches: int
    blur_count: int
    key_count: int
    mouse_count: int
    longest_idle: float

    def to_vector(self) -> list:
        """Return the features as a list in the order of FEATURE_NAMES (input for the model)."""
        return [self.hidden_seconds, self.tab_switches, self.blur_count,
                self.key_count, self.mouse_count, self.longest_idle]


class FeatureExtractor:
    """Builds MinuteFeatures from the events of one session."""

    def extract(self, events: List[ActivityLog], start_time: str, until: Optional[datetime] = None) -> List[MinuteFeatures]:
        """Return the features of every full minute between start_time and `until` (default: now)."""
        start = parse_time(start_time)
        if until is None:
            until = datetime.now()
        total_seconds = int((until - start).total_seconds())
        minutes = total_seconds // 60

        hidden = self.hidden_seconds_set(events, start, total_seconds)
        active = self.active_seconds_set(events, start)

        result = []
        for m in range(minutes):
            first, last = m * 60, m * 60 + 60
            in_minute = [e for e in events if first <= self.second_of(e, start) < last]
            result.append(MinuteFeatures(
                hidden_seconds=sum(1 for s in range(first, last) if s in hidden),
                tab_switches=sum(1 for e in in_minute if e.event_type == "visibility_hidden"),
                blur_count=sum(1 for e in in_minute if e.event_type == "window_blur"),
                key_count=sum(e.event_count for e in in_minute if e.event_type == "key_batch"),
                mouse_count=sum(e.event_count for e in in_minute if e.event_type == "mouse_batch"),
                longest_idle=self.longest_idle(active, first, last),
            ))
        return result

    @staticmethod
    def second_of(event: ActivityLog, start: datetime) -> int:
        """Return the second of the session in which the event happened."""
        return int((parse_time(event.timestamp) - start).total_seconds())

    def hidden_seconds_set(self, events, start, total_seconds) -> set:
        """Return the set of seconds in which the study tab was hidden."""
        hidden, hidden_from = set(), None
        for e in events:
            if e.event_type == "visibility_hidden" and hidden_from is None:
                hidden_from = self.second_of(e, start)
            elif e.event_type == "visibility_visible" and hidden_from is not None:
                hidden.update(range(hidden_from, self.second_of(e, start)))
                hidden_from = None
        if hidden_from is not None:
            hidden.update(range(hidden_from, total_seconds))
        return hidden

    def active_seconds_set(self, events, start) -> set:
        """Return the set of seconds with keyboard or mouse input.

        A batch sent at second t covers the 10 seconds before it (t-10 ... t-1).
        """
        active = set()
        for e in events:
            if e.event_type in ("key_batch", "mouse_batch") and e.event_count > 0:
                t = self.second_of(e, start)
                active.update(range(t - BATCH_SECONDS, t))
        return active

    @staticmethod
    def longest_idle(active: set, first: int, last: int) -> int:
        """Return the longest run of seconds in the minute without any input."""
        longest = current = 0
        for s in range(first, last):
            if s in active:
                current = 0
            else:
                current += 1
                longest = max(longest, current)
        return longest
