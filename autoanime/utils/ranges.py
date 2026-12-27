"""Range parser for batch downloads ("1-12", "5-", "all")."""

from __future__ import annotations

import re


def parse_range(text: str, count: int, max_count: int = 100) -> tuple[list[int], str | None]:
    """Return (1-based positions, error or note).

    Examples for count=24: '1-12' -> 1..12, '20-' -> 20..24, 'all' -> 1..24,
    '7' -> [7].  Nothing is returned when the range is invalid or too big.
    """
    count = int(count or 0)
    t = " ".join(str(text or "").strip().lower().split())
    if count <= 0:
        return [], "There is nothing to download here."
    if not t:
        return [], "Send a range like <code>1-12</code>, <code>5-</code> or <code>all</code>."
    if t == "all":
        if count > max_count:
            return [], (f"That is {count} items. The limit is {max_count} per request — "
                        f"use a smaller range like <code>1-{max_count}</code>.")
        return list(range(1, count + 1)), None
    single = re.fullmatch(r"(\d+)", t)
    opened = re.fullmatch(r"(\d+)\s*-\s*", t)
    closed = re.fullmatch(r"(\d+)\s*-\s*(\d+)", t)
    if single:
        start = end = int(single.group(1))
    elif opened:
        start = int(opened.group(1))
        end = count
    elif closed:
        start, end = int(closed.group(1)), int(closed.group(2))
    else:
        return [], "I could not read that range. Use <code>1-12</code>, <code>5-</code> or <code>all</code>."
    if start < 1:
        return [], "Ranges start at 1."
    if end < start:
        return [], "The end number is smaller than the start number."
    if start > count:
        return [], f"Only {count} items are available."
    if end > count:
        end = count
    n = end - start + 1
    if n > max_count:
        return [], (f"That range has {n} items. The limit is {max_count} per request — "
                    f"try <code>{start}-{start + max_count - 1}</code>.")
    return list(range(start, end + 1)), None
