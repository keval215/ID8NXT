"""Reproduce Groundcheck's evaluation. Public data and predictions stay in .bench/."""
import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path
from time import perf_counter
from urllib.request import urlopen

from checker import check

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / ".bench"
BEGIN = "https://raw.githubusercontent.com/google/BEGIN-dataset/6e65f0d5a1ed1b9574643a7640ff1678d4e979b5/wow/"
EQUATE = "https://media.githubusercontent.com/media/AbhilashaRavichander/EQUATE/3f19e77c119940ebcfb4b77d19bbdd82180faa01/ProcessedDatasets/"
PUBLIC = {
    "begin": ("test.tsv", BEGIN + "begin_test_wow.tsv",
              "d5c106a42042c3abd481563f1157e07c95c107dbcdf67f23564d874e8a4d6e7e"),
    "dev": ("dev.tsv", BEGIN + "begin_dev_wow.tsv",
            "2ebfc95a1ff267e12dcce3250da4d158e1811c62e9e1a0d56f110efc9ace0178"),
    "reddit": ("reddit.jsonl", EQUATE + "RedditNLI.jsonl",
               "7ae74bd7d6b535e9085723885171161864c37e79909e040d74373ca026b5e862"),
    "news": ("news.jsonl", EQUATE + "NewsNLI.jsonl",
             "440f564f0513c5c8d3c8997da661977aed85c8fb1f5450adbf1de1824073e80f"),
    "rte": ("rte.jsonl", EQUATE + "RTE_Quant.jsonl",
            "fb4245022b9d3c3b8a3e188c9fdbce33755dca2cfdee438add5aff7b0d98fbaa"),
}
POS = "supported"
NEG = "unsupported"
CON = "contradicted"


def public_file(name):
    filename, url, digest = PUBLIC[name]
    path = CACHE / filename
    if path.exists():
        content = path.read_bytes()
    else:
        with urlopen(url, timeout=120) as response:
            content = response.read()
    if hashlib.sha256(content).hexdigest() != digest:
        raise ValueError(f"Unexpected benchmark file contents for {filename}")
    if not path.exists():
        path.write_bytes(content)
    return path


def cases(name):
    if name in ("policy", "fresh"):
        groups = json.loads((ROOT / f"{name}_cases.json").read_text(encoding="utf-8"))
        for group in groups:
            for label in (POS, CON, NEG):
                yield group["id"] + "-" + label, group["policy"], group[label], label
    elif name in ("rte", "reddit", "news"):
        with public_file(name).open(encoding="utf-8") as handle:
            for index, line in enumerate(handle, 1):
                row = json.loads(line)
                gold = {"entailment": POS, "neutral": NEG, "contradiction": CON}[row["gold_label"]]
                yield index, row["sentence1"], row["sentence2"], gold
    else:
        with public_file(name).open(encoding="utf-8", newline="") as handle:
            for index, row in enumerate(csv.DictReader(handle, delimiter="\t"), 1):
                if row["begin_label"] == "Generic":
                    continue
                gold = {"Fully attributable": POS, "Not fully attributable": NEG}[row["begin_label"]]
                yield index, row["knowledge"], row["response"], gold


def predict(source, answer, mode, model):
    if mode == "direct":
        # The baseline scores the entire reply in one pass.
        return POS if model.score(source, answer) >= 0.95 else NEG
    report = check(source, answer, paraphrase=model if mode == "semantic" else None)
    verdicts = [r["verdict"] for r in report["results"]]
    if all(v == POS for v in verdicts):
        return POS
    return CON if CON in verdicts else NEG


def ratio(a, b):
    return round(a / b, 6) if b else None


def metrics(pairs, three_way):
    # Confusion matrix rows are expected labels, columns are predictions.
    labels = [POS, CON, NEG] if three_way else [POS, NEG]
    counts = Counter(pairs)
    if not counts or any(a not in labels or b not in labels for a, b in counts):
        raise ValueError("Expected non-empty predictions using the task labels.")
    matrix = [[counts[a, b] for b in labels] for a in labels]
    n = sum(counts.values())
    correct = sum(counts[k, k] for k in labels)
    tp = counts[POS, POS]
    fp = sum(counts[k, POS] for k in labels[1:])
    fn = sum(counts[POS, k] for k in labels[1:])
    tn = n - tp - fp - fn
    f1s = []
    for k in labels:
        total = sum(counts[k, j] + counts[j, k] for j in labels)
        f1s.append(2 * counts[k, k] / total if total else 0)
    return dict(n=n, labels=labels, matrix=matrix, correct=correct, accuracy=ratio(correct, n),
                majority=ratio(max(map(sum, matrix)), n), macro_f1=ratio(sum(f1s), len(labels)),
                binary_accuracy=ratio(tp + tn, n), tp=tp, fp=fp, tn=tn, fn=fn,
                precision=ratio(tp, tp + fp), recall=ratio(tp, tp + fn),
                support_f1=ratio(2 * tp, 2 * tp + fp + fn), false_approval=ratio(fp, tn + fp))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--datasets", nargs="+", choices=["policy", "fresh", *PUBLIC], default=["policy"])
    parser.add_argument("--models", action="store_true", help="also test the app model and direct baseline")
    parser.add_argument("--skip-direct", action="store_true", help="skip the whole-answer comparison baseline")
    args = parser.parse_args()
    CACHE.mkdir(exist_ok=True)
    model = None
    if args.models:
        from semantic import Paraphrases
        model = Paraphrases()
    for name in args.datasets:
        rows = list(cases(name))
        modes = ["rules"]
        if model:
            modes.append("semantic")
            if not args.skip_direct:
                modes.append("direct")
        for mode in modes:
            three_way = name in ("policy", "fresh", "reddit") and mode != "direct"
            start = perf_counter()
            pairs = []
            path = CACHE / f"{name}-{mode}"
            with path.with_suffix(".csv").open("w", encoding="utf-8", newline="") as handle:
                writer = csv.writer(handle)
                writer.writerow(["row_id", "gold", "predicted"])
                for row_id, source, answer, gold in rows:
                    decision = predict(source, answer, mode, model)
                    if not three_way:
                        gold = POS if gold == POS else NEG
                        decision = POS if decision == POS else NEG
                    writer.writerow([row_id, gold, decision])
                    pairs.append((gold, decision))
            result = metrics(pairs, three_way)
            elapsed = perf_counter() - start
            path.with_suffix(".json").write_text(json.dumps(result, indent=2), encoding="utf-8")
            print(name, mode, f"{elapsed:.2f}s", result, flush=True)


if __name__ == "__main__":
    main()
