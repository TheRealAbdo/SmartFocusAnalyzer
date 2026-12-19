"""FocusScoreCalculator: Focus Score = (focused minutes / total minutes) x 100 (FR-07)."""
from typing import List, Optional

from ai.detector import FOCUSED


class FocusScoreCalculator:
    """Calculates the Focus Score from minute labels."""

    def calculate_focus_score(self, labels: List[str]) -> Optional[float]:
        """Return the Focus Score rounded to one decimal, or None if there are no minutes."""
        if not labels:
            return None
        focused = sum(1 for label in labels if label == FOCUSED)
        return round(focused / len(labels) * 100, 1)
