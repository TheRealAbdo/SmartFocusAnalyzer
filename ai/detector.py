"""DistractionDetector (trained Decision Tree) and RuleBasedDetector (fallback, Table 3.10)."""
import os
from typing import List

from ai.features import MinuteFeatures

FOCUSED, DISTRACTED = "focused", "distracted"


class RuleBasedDetector:
    """Simple rules used until a trained model reaches 75% accuracy.

    The thresholds are provisional starting values. They must be checked against real
    labelled sessions and reported honestly in Chapter 5.
    """
    HIDDEN_LIMIT = 20
    SWITCH_LIMIT = 3
    IDLE_RUN = 5

    def analyze_activity(self, features: List[MinuteFeatures]) -> List[str]:
        """Label every minute focused or distracted (design name: analyzeActivity)."""
        labels = []
        for f in features:
            away = f.hidden_seconds >= self.HIDDEN_LIMIT or f.tab_switches >= self.SWITCH_LIMIT
            switched_window_and_idle = f.blur_count > 0 and f.key_count + f.mouse_count == 0
            labels.append(DISTRACTED if away or switched_window_and_idle else FOCUSED)
        return self.mark_idle_runs(features, labels)

    def mark_idle_runs(self, features: List[MinuteFeatures], labels: List[str]) -> List[str]:
        """Rule 4 (added after testing): 5 or more minutes in a row with no keyboard
        or mouse input are labelled distracted, because the student is probably away."""
        run = 0
        for i, f in enumerate(features):
            if f.key_count + f.mouse_count == 0:
                run += 1
                if run == self.IDLE_RUN:
                    for j in range(i - run + 1, i + 1):
                        labels[j] = DISTRACTED
                elif run > self.IDLE_RUN:
                    labels[i] = DISTRACTED
            else:
                run = 0
        return labels


class DistractionDetector:
    """Labels minutes with the trained Decision Tree, or falls back to the rules."""

    def __init__(self, model_path: str):
        self.model = None
        self.fallback = RuleBasedDetector()
        self.load(model_path)

    def load(self, path: str) -> None:
        """Load the trained model if the file exists."""
        if path and os.path.exists(path):
            import joblib
            self.model = joblib.load(path)

    @property
    def method(self) -> str:
        """Return which method is in use: 'model' or 'rules'."""
        return "model" if self.model is not None else "rules"

    def analyze_activity(self, features: List[MinuteFeatures]) -> List[str]:
        """Label every minute focused or distracted (design name: analyzeActivity)."""
        if not features:
            return []
        if self.model is None:
            return self.fallback.analyze_activity(features)
        return [str(p) for p in self.model.predict([f.to_vector() for f in features])]
