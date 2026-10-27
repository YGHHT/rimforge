"""Cross-session error history (BetterModSort ErrorHistoryManager semantics).

Records which package ids keep showing up in game-log errors so the sorter and
external AI assistants can weigh repeat offenders. Stored as JSONL under
``data/logs/error_history.jsonl`` — one line per attribution event, compacted
into an aggregate on read.
"""

from __future__ import annotations

import json
import threading
import time
from collections import Counter
from pathlib import Path


class ErrorHistoryStore:
    """Append-only JSONL of attributed error events with an aggregate view."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._lock = threading.Lock()

    def record(self, suspect_mods: list[str], pattern: str | None) -> None:
        if not suspect_mods and not pattern:
            return
        entry = {
            "ts": time.time(),
            "mods": [mod.lower() for mod in suspect_mods][:10],
            "pattern": pattern,
        }
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def aggregate(self, *, days: float = 14.0) -> dict[str, object]:
        """Return per-mod counts and per-pattern counts within the window."""
        cutoff = time.time() - days * 86400
        mods: Counter[str] = Counter()
        patterns: Counter[str] = Counter()
        events = 0
        with self._lock:
            if not self.path.exists():
                return {"events": 0, "by_mod": {}, "by_pattern": {}}
            try:
                lines = self.path.read_text(encoding="utf-8").splitlines()
            except OSError:
                return {"events": 0, "by_mod": {}, "by_pattern": {}}
            for line in lines:
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue
                if float(entry.get("ts") or 0) < cutoff:
                    continue
                events += 1
                for mod in entry.get("mods", []):
                    mods[mod] += 1
                pattern = entry.get("pattern")
                if pattern:
                    patterns[pattern] += 1
        return {
            "events": events,
            "by_mod": dict(mods.most_common(30)),
            "by_pattern": dict(patterns.most_common(20)),
        }

    def clear(self) -> None:
        with self._lock:
            self.path.write_text("", encoding="utf-8")
