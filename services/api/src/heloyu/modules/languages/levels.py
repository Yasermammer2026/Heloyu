"""Proficiency levels. CEFR A1-C2 plus "beginner" (below A1) and "unknown" (not sure yet), per ACC-03.

Languages declare their `level_scale`; every scale maps onto these values, so matching can compare
levels across languages. Only the CEFR scale exists today.
"""

from typing import Literal

Level = Literal["unknown", "beginner", "a1", "a2", "b1", "b2", "c1", "c2"]
LEVELS: tuple[str, ...] = ("unknown", "beginner", "a1", "a2", "b1", "b2", "c1", "c2")
LEVEL_SCALES: tuple[str, ...] = ("cefr",)
