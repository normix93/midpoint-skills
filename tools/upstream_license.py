"""Detect the license of an Evolveum source checkout, for the banners of generated files.

midPoint/prism up to the 4.8 support branch are dual-licensed Apache-2.0 / EUPL-1.2 (we redistribute under
Apache-2.0); newer branches (4.10) are EUPL-1.2 only. Generated files keep the upstream license; see NOTICE.
"""
from __future__ import annotations

from pathlib import Path


def spdx(checkout: Path) -> str:
    text = ""
    for name in ("LICENSE", "LICENSE.txt", "LICENSE.md"):
        f = Path(checkout) / name
        if f.exists():
            text = f.read_text(encoding="utf-8", errors="replace")[:3000]
            break
    low = text.lower()
    if "dual-licensed" in low and "apache" in low:
        return "Apache-2.0"
    if "european union public licen" in low:
        return "EUPL-1.2"
    if "apache license" in low:
        return "Apache-2.0"
    return "see upstream LICENSE"


def combined(*checkouts: Path) -> str:
    """License of a file derived from several checkouts: EUPL-1.2 wins over Apache-2.0 (copyleft)."""
    found = {spdx(c) for c in checkouts}
    if "EUPL-1.2" in found:
        return "EUPL-1.2"
    return found.pop() if len(found) == 1 else " + ".join(sorted(found))
