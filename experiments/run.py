"""Run isolated synthetic extraction exercises with python -m experiments.run."""

import argparse
import time

import simplejson as json
from pydantic import ValidationError

from backend.extractai.domain import (
    FieldSpec,
    SchemaSpec,
    assess,
    candidate,
    compile_schema,
    normalize,
    validate_record,
)
from backend.extractai.engines import (
    ProviderError,
    build_messages,
    extract,
    load_nlp,
    ner_entities,
    ollama_generate,
    parse_model,
    response_schema,
)
from backend.extractai.templates import SAMPLES, TEMPLATES


def experiments(live=False):
    spec = TEMPLATES["employment"]
    source = SAMPLES["employment"]
    rule_sample = (
        "Name: Mira Example\nEmail: mira@example.test\nEmail: teo@example.test\n"
        "Phone: +1 (202) 555-0148\nEmployee ID: SYN-E-317\nStart date: 15 March 2026\n"
        "Gross salary: ₹1,25,000.50\nBroken address: no-at.example.test"
    )
    print("1. Rule candidates and offsets")
    print(extract(rule_sample, TEMPLATES["contact"], [], "rules")["fields"]["email"])
    print(extract(rule_sample, spec, [], "rules")["values"])
    print("2. Actual NER with cold model-load and warm inference time")
    start = time.perf_counter()
    nlp = load_nlp()
    print(
        nlp.meta["version"], round((time.perf_counter() - start) * 1000, 2), "ms load"
    )
    start = time.perf_counter()
    print(
        ner_entities(
            "Mira Example joined Aster Demo Studio in Pune on 15 March 2022 for ₹85,000."
        )
    )
    print(round((time.perf_counter() - start) * 1000, 2), "ms inference")
    print("3. LLM prompts and deterministic mock")
    expected = {
        "employee_name": "Mira Example",
        "employee_id": "SYN-E-317",
        "joining_date": "2026-03-15",
    }
    mini_spec = SchemaSpec(
        name="Employment prompt exercise",
        fields=[f for f in spec.fields if f.name in expected],
    )
    prompt_source = "\n".join(source.splitlines()[:5])
    for mode in (
        "plain",
        "zero_shot",
        "few_shot",
        "described",
        "schema",
        "json_mode",
        "constrained",
    ):
        messages = build_messages(prompt_source, mini_spec, mode)
        print(mode, len(json.dumps(messages)), "request characters (not tokens)")
        if live:
            started = time.perf_counter()
            raw = None
            measures = {}
            try:
                raw, measures = ollama_generate(prompt_source, mini_spec, mode)
                parsed = parse_model(prompt_source, raw, mini_spec, "ollama")
                fields = assess(prompt_source, mini_spec, parsed, [])
                print(
                    "parsed",
                    True,
                    "missing",
                    [key for key, f in fields.items() if f["value"] is None],
                    "incorrect",
                    [
                        key
                        for key, f in fields.items()
                        if f["value"] not in {None, expected[key]}
                    ],
                    "unsupported",
                    [key for key, f in fields.items() if f["status"] == "unsupported"],
                )
            except ProviderError as error:
                print("Response or provider error:", error)
            print(
                round((time.perf_counter() - started) * 1000, 2),
                "ms",
                measures,
                repr(raw),
            )
    print("Mock values:", extract(source, spec, [], "llm")["values"])
    print("4. Structured output shape and malformed or unsupported fixtures")
    print(
        list(response_schema(spec)["properties"]),
        list(compile_schema(spec)["required"]),
    )
    for raw in (
        "not JSON",
        '{"made_up":null}',
        '{"employee_id":7}',
        '{"employee_id":null}',
    ):
        try:
            print(parse_model(source, raw, spec, "fixture"))
        except ProviderError as error:
            print(error)
    print("5. API, record schema and business rules")
    try:
        SchemaSpec(
            name="Invalid",
            fields=[FieldSpec(name="duplicate"), FieldSpec(name="duplicate")],
        )
    except ValidationError as error:
        print(error.errors()[0]["msg"])
    print(
        validate_record(
            spec,
            {
                "employment_type": "CONTRACT",
                "monthly_net_salary": 100,
                "monthly_gross_salary": 90,
                "joining_date": "2026-02-30",
                "unexpected": "x",
            },
        )
    )
    print("6. Normalization")
    for kind, raw in (
        ("number", "₹1,25,000.50"),
        ("number", "-2,500.50"),
        ("number", "18%"),
        ("integer", 0),
        ("boolean", False),
        ("string", "  a   b  "),
        ("date", "03/04/2026"),
        ("date", "2026-02-30"),
        ("number", None),
        ("number", ""),
        ("currency", "$"),
    ):
        try:
            print(repr(raw), normalize(raw, FieldSpec(name="sample", type=kind)))
        except ValueError as error:
            print(repr(raw), str(error))
    print("7. Hybrid agreement and conflict")
    hybrid = extract(source + "\nEmployee ID: SYN-E-318", spec, [], "hybrid")
    print(
        {
            key: (r["value"], r["status"], r["agreement"])
            for key, r in hybrid["fields"].items()
        }
    )
    print("8. Evidence checks")
    from backend.extractai.domain import evidence_status

    sample = "Total: 1,500; Tax: 300"
    amount = FieldSpec(name="total", type="number")
    exact = candidate(sample, 7, 12, "rules")
    typed = {**exact, "raw": 1500}
    for evidence in (
        exact,
        typed,
        {**typed, "start": 0},
        {**typed, "quote": "8000"},
        candidate(sample, 19, 22, "fixture", 1500),
    ):
        print(evidence_status(sample, evidence, 1500, amount))
    print("9. Evaluation semantics")
    from backend.extractai.evaluation import compare_values

    for expected, actual in (
        ({}, {}),
        ({"total": 15}, {"total": 16}),
        ({"items": [{"qty": 2}]}, {"items": [{"qty": 2}]}),
        ({"codes": ["a", "a"]}, {"codes": ["a"]}),
        ({"count": 0}, {"count": False}),
    ):
        print(compare_values(set(expected) | set(actual), expected, actual))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--live",
        action="store_true",
        help="Send synthetic examples to configured local Ollama",
    )
    experiments(parser.parse_args().live)
