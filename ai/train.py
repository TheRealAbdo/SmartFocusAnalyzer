"""ModelTrainer: trains and evaluates the Decision Tree with one command (MR-04).

Usage (from the project folder):
    python -m ai.train                      # uses data/training_data.csv
    python -m ai.train path/to/other.csv

The CSV must have the six feature columns plus a 'label' column ('focused' or 'distracted').
Only real, consented, labelled study sessions may be used. Never add invented rows.
"""
import csv
import json
import os
import sys

import joblib
from sklearn.metrics import accuracy_score, confusion_matrix, precision_score, recall_score
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier

from ai.features import FEATURE_NAMES

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DATA = os.path.join(BASE, "data", "training_data.csv")
MODEL_OUT = os.path.join(BASE, "ai", "model.joblib")
METRICS_OUT = os.path.join(BASE, "ai", "metrics.json")
ACCURACY_TARGET = 0.75


class ModelTrainer:
    """Loads labelled data, trains a Decision Tree, tests it and saves it."""

    def __init__(self, dataset_path: str = DEFAULT_DATA):
        self.dataset_path = dataset_path
        self.model = DecisionTreeClassifier(max_depth=5, random_state=42)

    def load(self):
        """Read the CSV and return the features (X) and the labels (y)."""
        X, y = [], []
        with open(self.dataset_path, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                X.append([float(row[name]) for name in FEATURE_NAMES])
                y.append(row["label"].strip().lower())
        return X, y

    def train(self) -> dict:
        """Use 80% of the data to train and 20% to test, then return the test results."""
        X, y = self.load()
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)
        self.model.fit(X_train, y_train)
        predicted = self.model.predict(X_test)
        return {
            "train_rows": len(y_train),
            "test_rows": len(y_test),
            "accuracy": round(accuracy_score(y_test, predicted), 4),
            "precision_distracted": round(precision_score(y_test, predicted, pos_label="distracted", zero_division=0), 4),
            "recall_distracted": round(recall_score(y_test, predicted, pos_label="distracted", zero_division=0), 4),
            "confusion_matrix [focused, distracted]": confusion_matrix(y_test, predicted, labels=["focused", "distracted"]).tolist(),
        }

    def save(self, metrics: dict) -> None:
        """Save the model and its results."""
        joblib.dump(self.model, MODEL_OUT)
        with open(METRICS_OUT, "w", encoding="utf-8") as f:
            json.dump(metrics, f, indent=2)


def main() -> None:
    """Command-line entry point."""
    path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_DATA
    if not os.path.exists(path):
        print(f"No training data found at {path}. Collect real labelled sessions first (see data/README.md).")
        return
    trainer = ModelTrainer(path)
    metrics = trainer.train()
    print(json.dumps(metrics, indent=2))
    if metrics["accuracy"] >= ACCURACY_TARGET:
        trainer.save(metrics)
        print("Accuracy meets the 75% target. Model saved.")
    else:
        print("Accuracy is below 75%. Model NOT saved; the rule-based detector stays in use.")


if __name__ == "__main__":
    main()
