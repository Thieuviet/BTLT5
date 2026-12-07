"""So sánh mô hình trên validation và đánh giá mô hình đã chọn trên test."""
import csv
import json
from collections import Counter
from pathlib import Path

import joblib
import numpy as np
from sklearn import __version__ as sklearn_version
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.svm import LinearSVC

from sentiment.preprocessing import preprocess

ROOT = Path(__file__).resolve().parent
LABELS = ["negative", "neutral", "positive"]


def load_split(name):
    path = ROOT / "data" / "processed" / f"{name}_cleaned.csv"
    with path.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    if {row["label"] for row in rows} != set(LABELS):
        raise ValueError(f"{path.name} phải có đủ ba nhãn.")
    if any(row["split"] != name for row in rows):
        raise ValueError(f"Sai tập dữ liệu trong {path.name}.")
    for row in rows:
        row["text_processed"] = preprocess(row["original_text"])
    return rows


def vectorizer(use_chars):
    word = TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True,
                           token_pattern=r"(?u)\b\w+\b")
    if not use_chars:
        return word
    char = TfidfVectorizer(analyzer="char", ngram_range=(3, 5), min_df=3,
                           max_features=140_000, sublinear_tf=True)
    return FeatureUnion([("word", word), ("char", char)])


def values(rows, column):
    return [row[column] for row in rows]


def scores(actual, predicted):
    return {
        "accuracy": accuracy_score(actual, predicted),
        "macro_f1": f1_score(actual, predicted, labels=LABELS, average="macro", zero_division=0),
    }


def main():
    train, valid, test = [load_split(name) for name in ("train", "valid", "test")]
    seen = set()
    for split in (train, valid, test):
        texts = values(split, "text_processed")
        keys = set(texts)
        if seen & keys or len(keys) != len(texts):
            raise ValueError("Có nội dung chuẩn hóa trùng trong hoặc giữa các tập.")
        seen.update(keys)

    x_train, y_train = values(train, "text_processed"), values(train, "label")
    x_valid, y_valid = values(valid, "text_processed"), values(valid, "label")
    baseline = DummyClassifier(strategy="most_frequent").fit(x_train, y_train)
    comparisons = [{"name": "Dự đoán nhãn phổ biến nhất", **scores(y_valid, baseline.predict(x_valid))}]
    best_score, best_model, best_name = -1, None, None
    for use_chars in (False, True):
        features = vectorizer(use_chars)
        train_features = features.fit_transform(x_train)
        valid_features = features.transform(x_valid)
        kind = "từ + ký tự" if use_chars else "từ"
        for classifier, family in ((LogisticRegression(C=4,max_iter=500,random_state=42), "Logistic Regression"),
                                   (LinearSVC(C=1.0,random_state=42), "Linear SVM"),
                                   (LinearSVC(C=1.0,class_weight="balanced",random_state=42), "Linear SVM cân bằng"),
                                   (LinearSVC(C=0.25,class_weight="balanced",random_state=42), "Linear SVM cân bằng C=0.25"),
                                   (LinearSVC(C=2.0,class_weight="balanced",random_state=42), "Linear SVM cân bằng C=2"),
                                   (LogisticRegression(C=4,class_weight="balanced",max_iter=500,random_state=42), "Logistic Regression cân bằng")):
            name = f"TF-IDF {kind} · {family}"
            classifier.fit(train_features, y_train)
            result = scores(y_valid, classifier.predict(valid_features))
            print(name, result, flush=True)
            comparisons.append({"name": name, **result})
            if result["macro_f1"] > best_score:
                best_score, best_name = result["macro_f1"], name
                best_model = Pipeline([("tfidf", features), ("classifier", classifier)])

    actual = values(test, "label")
    predicted = best_model.predict(values(test, "text_processed"))
    groups = {}
    for source in sorted(set(values(test, "source"))):
        indices = [index for index, row in enumerate(test) if row["source"] == source]
        groups[source] = {"samples": len(indices), **scores(
            [actual[i] for i in indices], [predicted[i] for i in indices]
        )}
    decisions = np.sort(best_model.decision_function(x_valid), axis=1)
    threshold = float(np.quantile(decisions[:, -1] - decisions[:, -2], 0.20))
    test_decisions = np.sort(best_model.decision_function(values(test, "text_processed")), axis=1)
    flagged = test_decisions[:, -1] - test_decisions[:, -2] <= threshold
    correct = np.asarray(actual) == predicted
    metrics = {
        "review_threshold": threshold,
        "review_evaluation": {
            "flagged": int(flagged.sum()),
            "flagged_errors": int((flagged & ~correct).sum()),
            "other_errors": int((~flagged & ~correct).sum()),
        },
        "model": best_name, "sklearn": sklearn_version, "validation": comparisons,
        "splits": {name: dict(Counter(values(rows, "label")))
                   for name, rows in (("train", train), ("valid", valid), ("test", test))},
        "test": scores(actual, predicted), "by_source": groups,
        "per_label": classification_report(actual, predicted, labels=LABELS,
                                           output_dict=True, zero_division=0),
        "labels": LABELS, "confusion_matrix": confusion_matrix(actual, predicted, labels=LABELS).tolist(),
    }
    report_dir = ROOT / "reports"
    model_dir = ROOT / "models"
    report_dir.mkdir(exist_ok=True)
    model_dir.mkdir(exist_ok=True)
    joblib.dump(best_model, model_dir / "sentiment.joblib", compress=3)
    (report_dir / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    with (report_dir / "test_predictions.csv").open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["text_processed", "source", "actual", "predicted", "correct"])
        writer.writerows((row["text_processed"], row["source"], gold, guess, int(gold == guess))
                         for row, gold, guess in zip(test, actual, predicted))
    print(json.dumps(metrics["test"]), best_name, flush=True)


if __name__ == "__main__":
    main()
