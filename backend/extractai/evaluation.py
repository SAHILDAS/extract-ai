"""Reproducible field, record, evidence, and workload metrics."""

import argparse
import platform
import statistics
import time
from collections import defaultdict
from pathlib import Path

import simplejson as json

from .domain import equivalent
from .engines import extract, load_nlp
from .templates import TEMPLATES

DATASET = "synthetic-v1"
DATA_PATH = Path(__file__).resolve().parents[2] / "data" / "synthetic-v1.json"


def cases():
    return json.loads(DATA_PATH.read_text(), use_decimal=True)


def compare_values(names, expected, actual):
    out = {}
    for name in sorted(names):
        pred, target = actual.get(name), expected.get(name)
        matched = equivalent(pred, target)
        out[name] = {
            "match": matched,
            "tp": int(target is not None and matched),
            "fp": int(pred is not None and not matched),
            "fn": int(target is not None and not matched),
            "target_missing": target is None,
            "pred_missing": pred is None,
        }
    return out


def ratio(numerator, denominator):
    return round(numerator / denominator, 6) if denominator else None


def prf(tp, fp, fn):
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": ratio(tp, tp + fp),
        "recall": ratio(tp, tp + fn),
        "f1": ratio(2 * tp, 2 * tp + fp + fn),
    }


def average(pairs):
    values = [value for value in pairs if value is not None]
    return statistics.mean(values) if values else None


def evaluation(method, provider="mock", category=None):
    by_field = defaultdict(list)
    details = []
    durations, annotations = [], []
    count = raw_exact = record_exact = missing_ok = field_count = 0
    schema_ok = supported = unsupported = populated = warnings = 0
    for case in cases():
        if category and case["schema"] != category:
            continue
        spec = TEMPLATES[case["schema"]]
        text = case["text"]
        result = extract(text, spec, [], method, provider)
        count += 1
        warnings += bool(result["warnings"])
        expected = case["expected"]
        actual = result["values"]
        names = {field.name for field in spec.fields} | expected.keys() | actual.keys()
        match = compare_values(names, expected, actual)
        record_exact += all(f["match"] for f in match.values())
        missing_ok += sum(
            f["target_missing"] == f["pred_missing"] for f in match.values()
        )
        field_count += len(match)
        schema_pass = not any(
            i["layer"] in {"schema", "field"} for i in result["issues"]
        )
        schema_ok += schema_pass
        durations.append(result["duration_ms"])
        raw = {
            name: field["raw"]
            for name, field in result["fields"].items()
            if field["value"] is not None
        }
        source_truth = {
            **expected,
            **{
                key: annotation["quote"]
                for key, annotation in case.get("evidence", {}).items()
            },
        }
        raw_truth = {
            key: value
            for key, value in source_truth.items()
            if key in case.get("evidence", {})
        }
        for name, result_match in match.items():
            by_field[f"{case['schema']}.{name}"].append(result_match)
            field = result["fields"].get(name, {})
            if field.get("value") is not None:
                populated += 1
                verified = (field["evidence"] or {}).get("evidence") in {
                    "exact_match",
                    "normalized_match",
                }
                supported += verified
                unsupported += not verified
        for name, annotation in case.get("evidence", {}).items():
            span = result["fields"][name]["evidence"] or {}
            annotations.append(
                span.get("start") == annotation["start"]
                and span.get("end") == annotation["end"]
            )
        raw_exact += sum(
            equivalent(raw.get(name), value) for name, value in raw_truth.items()
        )
        wrong = [
            name
            for name, f in match.items()
            if not f["match"] and actual.get(name) is not None
        ]
        missing = [
            name
            for name, f in match.items()
            if not f["match"] and actual.get(name) is None
        ]
        failure = []
        if wrong:
            failure.append("incorrect_value_or_role")
        if missing:
            failure.append("missing_value")
        failure.extend(sorted({i["code"] for i in result["issues"]}))
        if result["warnings"]:
            failure.append("engine_warning")
        details.append(
            {
                "case_id": case["id"],
                "schema": case["schema"],
                "scenario": case["scenario"],
                "text": text,
                "expected": expected,
                "actual": actual,
                "raw": raw,
                "field_metrics": match,
                "incorrect": wrong,
                "missing": missing,
                "issues": result["issues"],
                "failure": failure,
                "evidence_status": {
                    name: (field["evidence"] or {}).get("evidence")
                    for name, field in result["fields"].items()
                },
                "warnings": result["warnings"],
                "schema_valid": schema_pass,
                "json_valid": result["json_valid"],
                "duration_ms": result["duration_ms"],
                "stages_ms": result["stage_ms"],
                **result["metrics"],
            }
        )
    fields = {}
    for key, values in sorted(by_field.items()):
        fields[key] = {
            **prf(*(sum(item[m] for item in values) for m in ("tp", "fp", "fn"))),
            "exact_match": ratio(sum(item["match"] for item in values), len(values)),
            "cases": len(values),
        }
    micro = prf(*(sum(item[m] for item in fields.values()) for m in ("tp", "fp", "fn")))
    json_checks = [r["json_valid"] for r in details if r["json_valid"] is not None]
    return {
        "dataset": DATASET,
        "method": method,
        "provider": provider if method in {"llm", "hybrid"} else None,
        "count": count,
        "micro": micro,
        "macro": {
            m: average([f[m] for f in fields.values()])
            for m in ("precision", "recall", "f1")
        },
        "normalized_exact_match": ratio(
            sum(row["match"] for rows in by_field.values() for row in rows), field_count
        ),
        "annotated_raw_exact_match": ratio(raw_exact, len(annotations)),
        "record_exact_match": ratio(record_exact, count),
        "schema_compliance": ratio(schema_ok, count),
        "json_success": ratio(sum(json_checks), len(json_checks)),
        "missing_accuracy": ratio(missing_ok, field_count),
        "source_span_rate": ratio(supported, populated),
        "unsupported_rate": ratio(unsupported, populated),
        "annotated_evidence_match": ratio(sum(annotations), len(annotations)),
        "mean_ms": average(durations),
        "mean_input_tokens": average([r["input_tokens"] for r in details]),
        "mean_output_tokens": average([r["output_tokens"] for r in details]),
        "estimated_cost": sum(r["estimated_cost"] for r in details)
        if details and all(r["estimated_cost"] is not None for r in details)
        else None,
        "cases_with_warnings": warnings,
        "fields": fields,
        "details": details,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--method", choices=["rules", "ner", "llm", "hybrid", "all"], default="all"
    )
    parser.add_argument("--provider", choices=["mock", "ollama"], default="mock")
    parser.add_argument(
        "--output", type=Path, default=Path("data/evaluation-results.json")
    )
    args = parser.parse_args()
    methods = (
        ["rules", "ner", "llm", "hybrid"] if args.method == "all" else [args.method]
    )
    start = time.perf_counter()
    model = load_nlp() if set(methods) & {"ner", "hybrid"} else None
    records = {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "ner_model": model.meta["version"] if model else None,
        "ner_load_ms": (
            round((time.perf_counter() - start) * 1000, 3) if model else None
        ),
        "runs": [evaluation(method, args.provider) for method in methods],
    }
    args.output.write_text(json.dumps(records, indent=2, ensure_ascii=False) + "\n")
    for run in records["runs"]:
        print(
            run["method"], run["micro"], "record exact match", run["record_exact_match"]
        )


if __name__ == "__main__":
    main()
