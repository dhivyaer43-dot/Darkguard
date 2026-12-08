"""Train and compare 4 classifiers for dark-pattern text detection.

Usage:
  python make_sample_data.py                      # toy data, pipeline test only
  python train.py --data data/sample_synthetic.csv
  python train.py --data path/to/yada.csv --text-col text --label-col label --positive 1
  python train.py --data yada.csv --use-feedback  # also learns from dashboard feedback

Outputs (results/): metrics.csv, metrics.json, confusion_<model>.png, comparison.png
The best model by F1 is saved to models/best_model.joblib and picked up by the Flask API.
"""
import argparse
import json
import os
import sqlite3
import sys
import joblib
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, precision_recall_fscore_support, confusion_matrix, ConfusionMatrixDisplay
from sklearn.model_selection import train_test_split, cross_val_score, StratifiedKFold
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

HERE = os.path.dirname(os.path.abspath(__file__))
DB_DEFAULT = os.path.join(HERE, "..", "instance", "darkguard.db")


def models():
    return {
        "Naive Bayes": MultinomialNB(),
        "Logistic Regression": LogisticRegression(max_iter=2000),
        "SVM (linear)": CalibratedClassifierCV(LinearSVC(), cv=3),  # calibrated so we get probabilities
        "Random Forest": RandomForestClassifier(n_estimators=300, random_state=42, n_jobs=-1),
    }


def feedback_rows(db_path, positive, negative):
    if not os.path.exists(db_path):
        return pd.DataFrame(columns=["text", "label"])
    with sqlite3.connect(db_path) as c:
        df = pd.read_sql("SELECT text, is_false_positive FROM feedback", c)
    df["label"] = df["is_false_positive"].map({1: negative, 0: positive})
    return df[["text", "label"]]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--text-col", default="text")
    ap.add_argument("--label-col", default="label")
    ap.add_argument("--positive", default="1", help="label value meaning 'dark pattern'")
    ap.add_argument("--test-size", type=float, default=0.2)
    ap.add_argument("--use-feedback", action="store_true")
    ap.add_argument("--db", default=DB_DEFAULT)
    a = ap.parse_args()

    df = pd.read_csv(a.data)[[a.text_col, a.label_col]].dropna()
    df.columns = ["text", "label"]
    df["label"] = df["label"].astype(str)
    labels = sorted(df["label"].unique())
    if len(labels) != 2 or a.positive not in labels:
        sys.exit(f"Expected a binary label column containing --positive '{a.positive}'. Found labels: {labels}")
    neg = [l for l in labels if l != a.positive][0]
    if a.use_feedback:
        fb = feedback_rows(a.db, a.positive, neg)
        print(f"Adding {len(fb)} feedback rows")
        df = pd.concat([df, fb], ignore_index=True)

    X_tr, X_te, y_tr, y_te = train_test_split(df["text"], df["label"], test_size=a.test_size,
                                              stratify=df["label"], random_state=42)
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    os.makedirs(os.path.join(HERE, "models"), exist_ok=True)
    results, fitted = [], {}
    cv = StratifiedKFold(5, shuffle=True, random_state=42)
    for name, clf in models().items():
        pipe = Pipeline([("tfidf", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, lowercase=True)), ("clf", clf)])
        cv_f1 = cross_val_score(pipe, X_tr, y_tr, cv=cv, scoring="f1_macro").mean()
        pipe.fit(X_tr, y_tr)
        pred = pipe.predict(X_te)
        p, r, f1, _ = precision_recall_fscore_support(y_te, pred, pos_label=a.positive, average="binary", zero_division=0)
        results.append({"model": name, "accuracy": accuracy_score(y_te, pred), "precision": p,
                        "recall": r, "f1": f1, "cv_f1_macro_5fold": cv_f1})
        fitted[name] = pipe
        fig, ax = plt.subplots(figsize=(4, 4))
        ConfusionMatrixDisplay(confusion_matrix(y_te, pred, labels=[neg, a.positive]),
                               display_labels=["not dark", "dark"]).plot(ax=ax, colorbar=False)
        ax.set_title(name)
        fig.tight_layout()
        fig.savefig(os.path.join(HERE, "results", "confusion_" + name.split()[0].lower() + ".png"), dpi=150)
        plt.close(fig)

    res = pd.DataFrame(results).round(4)
    res.to_csv(os.path.join(HERE, "results", "metrics.csv"), index=False)
    json.dump({"train_size": len(X_tr), "test_size": len(X_te), "results": res.to_dict("records")},
              open(os.path.join(HERE, "results", "metrics.json"), "w"), indent=2)
    print(res.to_string(index=False))

    ax = res.set_index("model")[["accuracy", "precision", "recall", "f1"]].plot.bar(figsize=(8, 4), rot=15)
    ax.set_ylim(0, 1.05)
    ax.set_title("Model comparison")
    plt.tight_layout()
    plt.savefig(os.path.join(HERE, "results", "comparison.png"), dpi=150)

    best = res.sort_values(["f1", "accuracy"], ascending=False).iloc[0]["model"]
    joblib.dump({"pipeline": fitted[best], "positive": a.positive, "model_name": best},
                os.path.join(HERE, "models", "best_model.joblib"))
    print(f"\nBest model by F1: {best} -> models/best_model.joblib")


if __name__ == "__main__":
    main()
