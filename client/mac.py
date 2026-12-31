# SPDX-License-Identifier: AGPL-3.0-only
"""What the recorder needs from macOS. See kde.py for the interface.

It asks the system for counters and times, and never receives an event, so no
key press is seen. Window titles are not read and no app name is stored.
"""
import time

from capture import IDLE_MS, categorize

# CoreGraphics event types
SESSION, ANY_EVENT, SCROLL = 0, 0xFFFFFFFF, 22
MOVEMENT = (5, 6, 7)  # moved, and dragged with either button


class Watcher:
    def __init__(self, tool_apps, quartz=None):
        if quartz is None:
            import Quartz as quartz  # part of pyobjc, which pywebview needs on macOS
        self.tool_apps, self.quartz = tool_apps, quartz
        self.moves, self.scrolls = self.counts()
        self.description = "the macOS recorder"

    def counts(self):
        count = self.quartz.CGEventSourceCounterForEventType
        return sum(count(SESSION, kind) for kind in MOVEMENT), count(SESSION, SCROLL)

    @property
    def front(self):
        # Windows come front to back. Layer 0 is where ordinary app windows are.
        options = self.quartz.kCGWindowListOptionOnScreenOnly | self.quartz.kCGWindowListExcludeDesktopElements
        for window in self.quartz.CGWindowListCopyWindowInfo(options, self.quartz.kCGNullWindowID) or []:
            if window.get("kCGWindowLayer") == 0:
                return categorize(window.get("kCGWindowOwnerName"), self.tool_apps)
        return "unknown"

    @property
    def active(self):
        return self.quartz.CGEventSourceSecondsSinceLastEventType(SESSION, ANY_EVENT) * 1000 < IDLE_MS

    def wait(self, timeout):
        time.sleep(timeout)
        moves, scrolls = self.counts()
        moved, scrolled = moves != self.moves, scrolls != self.scrolls
        self.moves, self.scrolls = moves, scrolls
        return moved or scrolled, scrolled

    def refresh(self):
        pass

    def close(self):
        pass
