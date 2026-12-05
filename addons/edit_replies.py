"""Remembers which bot reply answers which user message, so an edited message updates that reply."""

from __future__ import annotations

import time
from collections import OrderedDict
from typing import Callable, Optional, Tuple

# A message can only be re-answered shortly after it was sent, and only a few times.
EDIT_WINDOW_SECONDS = 600
MAX_REANSWERS = 3
MAX_TRACKED = 500


class EditReplyTracker:
    """Bounded map of (channel id, user message id) -> bot reply id and how often it was re-answered."""

    def __init__(self, clock: Callable[[], float] = time.monotonic, max_tracked: int = MAX_TRACKED) -> None:
        self._clock = clock
        self._max = max_tracked
        self._entries: "OrderedDict[Tuple[int, int], list]" = OrderedDict()

    def record(self, channel_id: int, message_id: int, reply_id: int) -> None:
        """Remembers the reply to a message, keeping how often it was already re-answered."""
        key = (channel_id, message_id)
        count = self._entries[key][1] if key in self._entries else 0
        self._entries[key] = [reply_id, count]
        self._entries.move_to_end(key)
        while len(self._entries) > self._max:
            self._entries.popitem(last=False)

    def reply_id(self, channel_id: int, message_id: int) -> Optional[int]:
        entry = self._entries.get((channel_id, message_id))
        return entry[0] if entry else None

    def allow_reanswer(self, channel_id: int, message_id: int) -> bool:
        """True while the message has been re-answered fewer than MAX_REANSWERS times; counts this attempt."""
        key = (channel_id, message_id)
        entry = self._entries.setdefault(key, [0, 0])
        if entry[1] >= MAX_REANSWERS:
            return False
        entry[1] += 1
        return True


def edit_is_fresh(created_at, now) -> bool:
    """True when the message was sent no more than EDIT_WINDOW_SECONDS before `now`."""
    return (now - created_at).total_seconds() <= EDIT_WINDOW_SECONDS
