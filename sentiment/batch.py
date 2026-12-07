"""Dự đoán theo lô, lưu vị trí dòng và nhãn tham chiếu."""
import numpy as np

from sentiment.importers import key
from sentiment.preprocessing import preprocess

TEXT_LIMIT = 10_000
LABEL_MAP = {
    "negative": "negative", "neg": "negative", "tieu cuc": "negative",
    "neutral": "neutral", "neu": "neutral", "trung tinh": "neutral", "trung lap": "neutral",
    "positive": "positive", "pos": "positive", "tich cuc": "positive",
}


def column_index(index, columns, optional=False):
    if index is None and optional:
        return None
    if type(index) is not int or not 0 <= index < len(columns):
        raise ValueError("Hãy chọn cột hợp lệ trong danh sách.")
    return index


def predict(model, texts, threshold):
    classifier = model.named_steps["classifier"]
    features = model.named_steps["tfidf"]
    result = []
    for start in range(0, len(texts), 256):
        batch = texts[start:start+256]
        vectors = features.transform(batch)
        decisions = classifier.decision_function(vectors)
        order = np.argsort(decisions, axis=1)
        for index, ranks in enumerate(order):
            first, second = ranks[-1], ranks[-2]
            gap = float(decisions[index, first] - decisions[index, second])
            label = str(classifier.classes_[first])
            result.append({"label": label, "gap": round(gap, 4),
                           "review": gap <= threshold or vectors[index].nnz == 0})
    return result


def explain(model, text, label, limit=5):
    classifier = model.named_steps["classifier"]
    vectorizer = model.named_steps["tfidf"]
    if not hasattr(classifier, "coef_") or not hasattr(vectorizer, "get_feature_names_out"):
        raise ValueError("Mô hình hiện tại không hỗ trợ giải thích dự đoán.")
    classes = list(classifier.classes_)
    if classifier.coef_.shape[0] != len(classes):
        raise ValueError("Mô hình hiện tại không hỗ trợ giải thích dự đoán đa lớp.")
    if label not in classes:
        raise ValueError("Không tìm thấy nhãn dự đoán trong mô hình.")
    vector = vectorizer.transform([text])
    decisions = classifier.decision_function(vector)[0]
    predicted_index = classes.index(label)
    alternatives = np.argsort(decisions)
    alternative_index = next(index for index in alternatives[::-1] if index != predicted_index)
    contribution = vector.multiply(classifier.coef_[predicted_index] -
                                   classifier.coef_[alternative_index]).tocoo()
    names = vectorizer.get_feature_names_out()

    def terms(mask, order):
        indexes = [index for index in order if mask(contribution.data[index])][:limit]
        return [{"term": str(names[contribution.col[index]]),
                 "weight": round(float(contribution.data[index]), 4)}
                for index in indexes]

    strongest = np.argsort(contribution.data)
    support = terms(lambda weight: weight > 0, strongest[::-1])
    oppose = terms(lambda weight: weight < 0, strongest)
    return {"label": label, "alternative": str(classes[alternative_index]),
            "supporting": support, "opposing": oppose}


def analyze(model, table, text_column, gold_column, threshold, group_column=None):
    column = column_index(text_column, table["columns"])
    gold = column_index(gold_column, table["columns"], optional=True)
    group = column_index(group_column, table["columns"], optional=True)
    if column == group:
        raise ValueError("Chọn cột nhóm khác cột bình luận.")
    if column == gold:
        raise ValueError("Cột bình luận và cột nhãn tham chiếu phải khác nhau.")
    ready, output = [], []
    for row in table["rows"]:
        value = row["values"][column]
        text = value if isinstance(value, str) else ""
        issue = row["issue"]
        if not issue:
            if value is not None and not isinstance(value, str):
                issue = "Ô bình luận không phải văn bản"
            elif len(text) > TEXT_LIMIT:
                issue = "Quá 10.000 ký tự"
            elif not (normalized := preprocess(text)) or not any(c.isalpha() for c in normalized):
                issue = "Văn bản trống hoặc không có chữ"
        reference = row["values"][gold] if gold is not None else None
        group_value = row["values"][group] if group is not None else None
        item = {"group": str(group_value).strip()[:100] if group_value is not None else "", "row": row["row"], "text": text, "label": "", "normalized": "", "gap": None,
                "review": False, "status": issue or "ok",
                "actual": LABEL_MAP.get(key(reference), "") if isinstance(reference, str) else ""}
        if not issue:
            item["normalized"] = normalized
            ready.append(item)
        output.append(item)
    for item, prediction in zip(ready, predict(model, [row["normalized"] for row in ready], threshold)):
        item.update(prediction)
    return output
