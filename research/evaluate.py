"""From backend/: PYTHONPATH=. python ../research/evaluate.py ../research/evaluation_dataset/X.json"""

import csv
import json
import sys
import time

from sqlalchemy.orm import Session

from app.agents.workflow import Workflow
from app.config import get_settings
from app.core.database import engine
from app.models import Paper
from app.services.llm import get_llm
from app.services.retrieval import get_embedder, search

K = 5
LABELS = ("supported", "contradicted", "insufficient_evidence")


def retrieval(pages: list[int], relevant: set[int]) -> dict:
    hits = [p in relevant for p in pages]
    return {
        "precision_at_k": sum(hits) / len(pages) if pages else 0,
        "recall_at_k": len(relevant & set(pages)) / len(relevant),
        "reciprocal_rank": next((1 / (i + 1) for i, hit in enumerate(hits) if hit), 0),
    }


def macro_f1(gold: list[str], predicted: list[str]) -> float:
    scores = []
    for label in LABELS:
        tp = sum(g == p == label for g, p in zip(gold, predicted))
        total = gold.count(label) + predicted.count(label)
        if total:
            scores.append(2 * tp / total)
    return sum(scores) / len(scores) if scores else 0


def main(path: str) -> None:
    with open(path, encoding="utf-8") as file:
        data = json.load(file)
    settings, llm, embed = get_settings(), get_llm(), get_embedder()
    rows = []
    with Session(engine) as db:
        paper = db.get(Paper, data["paper_id"])
        if paper is None:
            sys.exit("No paper with that paper_id.")
        for item in data["items"]:
            start = time.perf_counter()
            hits = search(paper, item["claim"], embed, settings, K)
            flow = Workflow(paper, llm, embed, settings)
            flow.result["analysis"] = {"claims": [item["claim"]]}
            flow.verification()
            row = {"claim": item["claim"], "gold": item["label"],
                   "predicted": flow.result["claims"][0]["status"],
                   "seconds": round(time.perf_counter() - start, 2)}
            if item["relevant_pages"]:
                row |= retrieval([c.page_number for c, _ in hits], set(item["relevant_pages"]))
            rows.append(row)
    keys = ["claim", "gold", "predicted", "seconds", "precision_at_k", "recall_at_k", "reciprocal_rank"]
    with open("data/evaluation_results.csv", "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, keys)
        writer.writeheader()
        writer.writerows(rows)
    print("verification macro-F1:", macro_f1([r["gold"] for r in rows], [r["predicted"] for r in rows]))
    for key in keys[4:]:
        values = [r[key] for r in rows if key in r]
        if values:
            print(key, round(sum(values) / len(values), 3))


if __name__ == "__main__":
    main(sys.argv[1])
