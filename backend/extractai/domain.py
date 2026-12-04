"""Schema configuration, extraction, normalization, and deterministic validation."""

import re
import unicodedata
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Literal

import regex
import simplejson as json
from jsonschema import Draft202012Validator, FormatChecker
from pydantic import BaseModel, ConfigDict, Field, model_validator

FieldType = Literal[
    "string",
    "integer",
    "number",
    "boolean",
    "date",
    "enum",
    "email",
    "phone",
    "currency",
    "items",
]


class ConfigModel(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class FieldSpec(ConfigModel):
    name: str = Field(pattern=r"^[a-z][a-z0-9_]{0,49}$")
    label: str = Field(default="", max_length=100)
    description: str = Field(default="", max_length=500)
    type: FieldType = "string"
    required: bool = False
    aliases: list[str] = Field(default_factory=list, max_length=12)
    allowed: list[str] = Field(default_factory=list, max_length=50)
    pattern: str | None = Field(default=None, max_length=200)
    minimum: Decimal | None = None
    maximum: Decimal | None = None
    min_length: int | None = Field(default=None, ge=0, le=5000)
    max_length: int | None = Field(default=None, ge=0, le=5000)
    date_format: Literal["DMY", "MDY"] | None = None
    instructions: str = Field(default="", max_length=500)
    case: Literal["upper", "lower"] | None = None
    example: str = Field(default="", max_length=200)
    ner: str | None = Field(default=None, max_length=30)

    @model_validator(mode="after")
    def check_constraints(self):
        textual = {"string", "date", "enum", "email", "phone", "currency"}
        if self.type == "enum" and (
            not self.allowed
            or any(not v.strip() for v in self.allowed)
            or len({enum_key(v) for v in self.allowed}) != len(self.allowed)
        ):
            raise ValueError("Enumerations require unique, non-empty values")
        if self.allowed and self.type != "enum":
            raise ValueError("Allowed values require an enumeration")
        if any(
            v is not None for v in (self.minimum, self.maximum)
        ) and self.type not in {"number", "integer"}:
            raise ValueError("Numeric constraints require an integer or number")
        if (
            any(v is not None for v in (self.min_length, self.max_length, self.pattern))
            and self.type not in textual
        ):
            raise ValueError("Text constraints require a text field")
        for lower, upper in (
            (self.minimum, self.maximum),
            (self.min_length, self.max_length),
        ):
            if lower is not None and upper is not None and lower > upper:
                raise ValueError("Minimum exceeds maximum")
        if self.pattern:
            try:
                re.compile(self.pattern)
                regex.compile(self.pattern)
            except (regex.error, re.error) as error:
                raise ValueError("Invalid field pattern") from error
        if any(not v.strip() or len(v) > 80 or "\n" in v for v in self.aliases):
            raise ValueError("Aliases must be short, non-empty labels")
        return self


class Condition(ConfigModel):
    target: str
    field: str
    op: Literal["equals", "not_equals", "exists", "greater_than", "less_than", "in"]
    value: str | int | float | bool | list[str | int | float | bool] | None = None


class BusinessRule(ConfigModel):
    kind: Literal["lte", "sum"]
    fields: list[str] = Field(min_length=2, max_length=6)


class SchemaSpec(ConfigModel):
    name: str = Field(min_length=1, max_length=120)
    fields: list[FieldSpec] = Field(min_length=1, max_length=40)
    conditions: list[Condition] = Field(default_factory=list, max_length=20)
    rules: list[BusinessRule] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def check_references(self):
        names = {f.name: f for f in self.fields}
        if len(names) != len(self.fields):
            raise ValueError("Duplicate field names")
        for condition in self.conditions:
            if (
                condition.field not in names
                or condition.target not in names
                or condition.field == condition.target
            ):
                raise ValueError("Conditions require two distinct existing fields")
            if condition.op == "in" and not isinstance(condition.value, list):
                raise ValueError("The in operator requires a list")
            if condition.op not in {"in", "exists"} and (
                condition.value is None or isinstance(condition.value, list)
            ):
                raise ValueError("Comparison operators require a scalar value")
            if condition.op in {"greater_than", "less_than"} and (
                names[condition.field].type not in {"number", "integer"}
                or not is_number(condition.value)
            ):
                raise ValueError("Ordered conditions require a numeric field and value")
        for rule in self.rules:
            if not set(rule.fields) <= names.keys() or len(set(rule.fields)) != len(
                rule.fields
            ):
                raise ValueError("Business rules require distinct existing fields")
            types = {names[name].type for name in rule.fields}
            if rule.kind == "sum" and (
                len(rule.fields) < 3 or types - {"number", "integer"}
            ):
                raise ValueError("Sum requires a total and at least two numeric terms")
            if rule.kind == "lte" and (
                len(rule.fields) != 2
                or types
                not in ({"date"}, {"integer"}, {"number"}, {"integer", "number"})
            ):
                raise ValueError("lte requires two dates or two numbers")
        return self


def enum_key(value):
    return re.sub(r"[\s_-]+", "_", value.strip()).casefold()


def is_number(value):
    return isinstance(value, (int, float, Decimal)) and not isinstance(value, bool)


def field_schema(spec):
    result: dict[str, Any] = {}
    if spec.type == "items":
        result.update(
            type="array",
            maxItems=100,
            items={
                "type": "object",
                "additionalProperties": False,
                "required": ["description", "quantity", "amount"],
                "properties": {
                    "description": {"type": "string", "minLength": 1},
                    "quantity": {"type": "integer", "minimum": 0},
                    "amount": {"type": "number"},
                },
            },
        )
    else:
        result["type"] = (
            spec.type if spec.type in {"integer", "number", "boolean"} else "string"
        )
    for attr, key in (
        ("minimum", "minimum"),
        ("maximum", "maximum"),
        ("min_length", "minLength"),
        ("max_length", "maxLength"),
        ("pattern", "pattern"),
        ("description", "description"),
    ):
        value = getattr(spec, attr)
        if value is not None and value != "":
            result[key] = value
    if spec.type == "enum":
        result["enum"] = spec.allowed
    if spec.type in {"date", "email"}:
        result["format"] = spec.type
    return result


def compile_schema(spec):
    properties = {}
    for field in spec.fields:
        prop = field_schema(field)
        properties[field.name] = (
            prop if field.required else {"anyOf": [prop, {"type": "null"}]}
        )
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": spec.name,
        "type": "object",
        "additionalProperties": False,
        "properties": properties,
        "required": [f.name for f in spec.fields if f.required],
    }


def import_schema(value):
    top = {"$schema", "type", "title", "additionalProperties", "properties", "required"}
    if (
        not isinstance(value, dict)
        or set(value) - top
        or value.get("type") != "object"
        or not isinstance(value.get("properties"), dict)
        or value.get("$schema", "https://json-schema.org/draft/2020-12/schema")
        != "https://json-schema.org/draft/2020-12/schema"
        or value.get("additionalProperties", False) is not False
    ):
        raise ValueError("Import supports closed Draft 2020-12 object schemas")
    required = value.get("required", [])
    if not isinstance(required, list) or any(
        not isinstance(k, str) or k not in value["properties"] for k in required
    ):
        raise ValueError("Invalid required property list")
    fields = []
    for name, prop in value["properties"].items():
        if isinstance(prop, dict) and set(prop) == {"anyOf"}:
            options = prop["anyOf"]
            if (
                isinstance(options, list)
                and len(options) == 2
                and options[1] == {"type": "null"}
                and name not in required
            ):
                prop = options[0]
        if not isinstance(prop, dict):
            raise TypeError(f"Unsupported property {name}")
        expected = field_schema(
            FieldSpec(
                name="items", type="items", description=prop.get("description", "")
            )
        )
        if prop == expected:
            fields.append(
                FieldSpec(
                    name=name,
                    type="items",
                    description=prop.get("description", ""),
                    required=name in required,
                )
            )
            continue
        supported = {
            "type",
            "description",
            "format",
            "enum",
            "minimum",
            "maximum",
            "minLength",
            "maxLength",
            "pattern",
        }
        if set(prop) - supported or prop.get("type") not in {
            "string",
            "integer",
            "number",
            "boolean",
        }:
            raise ValueError(f"Unsupported property {name}")
        kind = prop["type"]
        if "format" in prop:
            if (
                kind != "string"
                or prop["format"] not in {"date", "email"}
                or "enum" in prop
            ):
                raise ValueError(f"Unsupported format on {name}")
            kind = prop["format"]
        if "enum" in prop:
            if kind != "string":
                raise ValueError(f"Unsupported enum on {name}")
            kind = "enum"
        fields.append(
            FieldSpec(
                name=name,
                type=kind,
                required=name in required,
                allowed=prop.get("enum", []),
                description=prop.get("description", ""),
                pattern=prop.get("pattern"),
                minimum=prop.get("minimum"),
                maximum=prop.get("maximum"),
                min_length=prop.get("minLength"),
                max_length=prop.get("maxLength"),
            )
        )
    return SchemaSpec(name=value.get("title", "Imported schema"), fields=fields)


EMAIL = r"[\w.%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"
PHONE = (
    r"(?<![\w/])(?:\+\d{1,3}[ .-]?)?(?:\(\d{3}\)|\d{3})[ .-]?\d{3}[ .-]?\d{4}(?![\w/])"
)
DATE = r"\b(?:\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{4}|\d{1,2} [A-Za-z]{3,9} \d{4})\b"
CURRENCIES = {
    "₹": "INR",
    "€": "EUR",
    "£": "GBP",
    "US$": "USD",
    "CA$": "CAD",
    "A$": "AUD",
}
CODES = r"INR|USD|EUR|GBP|CAD|AUD|JPY|CHF"
MONEY_MARKER = rf"US\$|CA\$|A\$|[₹€£$]|\b(?:{CODES})\b"
NUMBER = r"[+-]?(?:\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})+,\d{3}|\d+)(?:\.\d+)?"
MONEY = rf"(?:{MONEY_MARKER})\s*{NUMBER}|{NUMBER}\s*(?:{MONEY_MARKER})"


def candidate(text, start, end, method, value=None):
    quote = text[start:end]
    return {
        "raw": quote if value is None else value,
        "quote": quote,
        "start": start,
        "end": end,
        "method": method,
    }


def rules_extract(text, spec):
    out = {}
    for field in spec.fields:
        labels = {field.name.replace("_", " "), field.label, *field.aliases} - {""}
        pattern = "|".join(
            re.escape(label)
            for label in sorted(labels, key=lambda label: (-len(label), label))
        )
        matches = []
        for match in re.finditer(
            rf"(?im)^\s*(?:{pattern})[ \t]*[:=][ \t]*(\S[^\r\n]*)", text
        ):
            start, end = match.span(1)
            end = start + len(text[start:end].rstrip())
            matches.append(candidate(text, start, end, "rules"))
        if not matches:
            pattern = {"email": EMAIL, "phone": PHONE, "currency": MONEY_MARKER}.get(
                field.type
            )
            if field.name in {
                "total_amount",
                "subtotal",
                "tax_amount",
                "monthly_gross_salary",
                "monthly_net_salary",
            }:
                pattern = MONEY if field.name == "total_amount" else None
            if pattern:
                matches = [
                    candidate(text, *match.span(), "rules")
                    for match in re.finditer(pattern, text)
                ]
        out[field.name] = matches[:20]
    return out


def normalize(value, field):
    if value is None or isinstance(value, str) and not value.strip():
        return None
    kind = field.type
    if kind == "items":
        if isinstance(value, str) and value.lstrip().startswith("["):
            try:
                value = json.loads(value, use_decimal=True)
            except (ValueError, RecursionError) as error:
                raise ValueError("Invalid line-item JSON array") from error
        if isinstance(value, str):
            rows = [entry.strip().split("|") for entry in value.split(";")]
            if any(len(row) != 3 for row in rows):
                raise ValueError("Use description | quantity | amount for each item")
            value = [{"description": d, "quantity": q, "amount": a} for d, q, a in rows]
        if not isinstance(value, list) or len(value) > 100:
            raise ValueError("Expected at most 100 line items")
        items = []
        for item in value:
            if not isinstance(item, dict) or set(item) != {
                "description",
                "quantity",
                "amount",
            }:
                raise ValueError("Each item needs description, quantity, and amount")
            items.append(
                {
                    k: normalize(v, FieldSpec(name=k, type=t))
                    for (k, t), v in (
                        (("description", "string"), item["description"]),
                        (("quantity", "integer"), item["quantity"]),
                        (("amount", "number"), item["amount"]),
                    )
                }
            )
        return items
    if kind == "boolean":
        if type(value) is bool:
            return value
        if isinstance(value, str) and value.strip().lower() in {
            "true",
            "false",
            "yes",
            "no",
        }:
            return value.strip().lower() in {"true", "yes"}
        raise ValueError("Expected a boolean")
    if kind in {"integer", "number"}:
        if is_number(value):
            number = Decimal(str(value))
        elif isinstance(value, str):
            value = re.sub(MONEY_MARKER, "", value.strip(), count=1).strip()
            value = value.removesuffix("%").strip()
            if not re.fullmatch(NUMBER, value):
                raise ValueError("Invalid numeric grouping or value")
            number = Decimal(value.replace(",", ""))
        else:
            raise ValueError("Expected a number")
        if not number.is_finite() or abs(number) > Decimal("1e24"):
            raise ValueError("Numeric value exceeds supported range")
        if kind == "integer":
            if number != number.to_integral_value():
                raise ValueError("Expected a whole number")
            return int(number)
        return number
    if not isinstance(value, str):
        raise TypeError("Expected text")
    value = " ".join(unicodedata.normalize("NFC", value).split())
    if kind == "date":
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            return date.fromisoformat(value).isoformat()
        if re.fullmatch(r"\d{1,2}/\d{1,2}/\d{4}", value):
            first, second, _ = map(int, value.split("/"))
            if (
                field.date_format is None
                and first <= 12
                and second <= 12
                and first != second
            ):
                raise ValueError("Ambiguous date. Set DMY or MDY on the schema")
            fmt = field.date_format or ("MDY" if second > 12 else "DMY")
            return (
                datetime.strptime(value, "%d/%m/%Y" if fmt == "DMY" else "%m/%d/%Y")
                .date()
                .isoformat()
            )
        for fmt in ("%d %B %Y", "%d %b %Y"):
            try:
                return datetime.strptime(value, fmt).date().isoformat()
            except ValueError:
                continue
        raise ValueError("Invalid or unsupported date")
    if kind == "enum":
        for allowed in field.allowed:
            if enum_key(allowed) == enum_key(value):
                return allowed
        raise ValueError("Value is outside the enumeration")
    if kind == "currency":
        code = CURRENCIES.get(value, value.upper())
        if not re.fullmatch(CODES, code):
            raise ValueError("Unknown or ambiguous currency")
        return code
    if kind == "phone":
        if not re.fullmatch(PHONE, value):
            raise ValueError("Unsupported phone format")
        return ("+" if value.startswith("+") else "") + re.sub(r"\D", "", value)
    if field.case == "upper":
        return value.upper()
    if field.case == "lower":
        return value.lower()
    return value


def equivalent(a, b):
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(equivalent(v, b[k]) for k, v in a.items())
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(
            equivalent(x, y) for x, y in zip(a, b, strict=True)
        )
    return (type(a) is type(b) or is_number(a) and is_number(b)) and a == b


def evidence_status(text, item, value, field):
    start, end, quote = item.get("start"), item.get("end"), item.get("quote")
    if (
        type(start) is not int
        or type(end) is not int
        or not 0 <= start < end <= len(text)
        or text[start:end] != quote
    ):
        return "not_found"
    if isinstance(item.get("raw"), str) and quote == item["raw"]:
        return "exact_match"
    try:
        if value is not None and equivalent(normalize(quote, field), value):
            return "normalized_match"
    except (TypeError, ValueError, InvalidOperation):
        pass
    return "passage_only"


def condition_applies(condition, values):
    value = values.get(condition.field)
    if condition.op == "exists":
        return value is not None
    if value is None:
        return False
    expected = condition.value
    if condition.op == "equals":
        return equivalent(value, expected)
    if condition.op == "not_equals":
        return not equivalent(value, expected)
    if condition.op == "in":
        return any(equivalent(value, option) for option in expected)
    return value > expected if condition.op == "greater_than" else value < expected


def validate_record(spec, values):
    issues = []

    def issue(field, layer, code, message):
        issues.append(
            {
                "field": field,
                "layer": layer,
                "code": code,
                "message": message,
                "severity": "error",
            }
        )

    known = {field.name for field in spec.fields}
    for key in values.keys() - known:
        issue(key, "schema", "unexpected", "Unexpected property")
    for field in spec.fields:
        name = field.name
        value = values.get(name)
        if value is None:
            if field.required:
                issue(name, "schema", "required", "Required value is missing")
            continue
        prop = field_schema(field)
        prop.pop("pattern", None)
        for error in Draft202012Validator(
            prop, format_checker=FormatChecker()
        ).iter_errors(value):
            layer = "field" if error.validator == "format" else "schema"
            issue(name, layer, str(error.validator), error.message[:500])
        if field.pattern and isinstance(value, str):
            try:
                if regex.search(field.pattern, value, timeout=0.02) is None:
                    issue(
                        name,
                        "field",
                        "pattern",
                        "Value does not match the field pattern",
                    )
            except TimeoutError:
                issue(
                    name,
                    "field",
                    "pattern_timeout",
                    "Field pattern exceeded its time limit",
                )
    for condition in spec.conditions:
        if (
            condition_applies(condition, values)
            and values.get(condition.target) is None
        ):
            issue(
                condition.target,
                "business",
                "conditional_required",
                f"Required when {condition.field} {condition.op}",
            )
    for rule in spec.rules:
        related = [values.get(name) for name in rule.fields]
        if any(value is None for value in related):
            continue
        if rule.kind == "sum" and all(is_number(value) for value in related):
            amounts = [Decimal(str(value)) for value in related]
            if amounts[0] != sum(amounts[1:]):
                issue(
                    rule.fields[0],
                    "business",
                    "sum",
                    "Total must equal the sum of its component amounts",
                )
        if (
            rule.kind == "lte"
            and (
                all(is_number(value) for value in related)
                or all(isinstance(value, str) for value in related)
            )
            and related[0] > related[1]
        ):
            issue(
                rule.fields[1],
                "business",
                "lte",
                f"{rule.fields[0]} must be no greater than {rule.fields[1]}",
            )
    return issues


def assess(text, spec, candidates, pages):
    fields = {}
    for field in spec.fields:
        options = []
        for item in candidates.get(field.name, []):
            item = dict(item)
            try:
                item["value"] = normalize(item["raw"], field)
            except (TypeError, ValueError, InvalidOperation, OverflowError) as error:
                item.update(value=None, error=str(error))
            item["evidence"] = evidence_status(text, item, item["value"], field)
            item["page"] = next(
                (
                    p["page"]
                    for p in pages
                    if isinstance(item.get("start"), int)
                    and p["start"] <= item["start"] < p["end"]
                ),
                None,
            )
            options.append(item)
        usable = [item for item in options if item["value"] is not None]
        supported = [
            item
            for item in usable
            if item["evidence"] in {"exact_match", "normalized_match"}
        ]
        distinct = []
        for item in usable:
            if not any(equivalent(item["value"], previous) for previous in distinct):
                distinct.append(item["value"])
        chosen = (supported or usable or options or [None])[0]
        value = chosen["value"] if chosen and len(distinct) <= 1 else None
        if len(distinct) > 1:
            status = "conflicting"
        elif chosen and chosen.get("error"):
            status = "ambiguous" if "Ambiguous" in chosen["error"] else "invalid"
        elif value is None:
            status = "missing"
        elif not supported:
            status = "unsupported"
        else:
            status = "extracted"
        fields[field.name] = {
            "raw": chosen["raw"] if chosen else None,
            "value": value,
            "status": status,
            "method": chosen["method"] if chosen and len(distinct) <= 1 else None,
            "agreement": len(distinct) == 1 and len({i["method"] for i in usable}) > 1,
            "evidence": chosen if chosen and len(distinct) <= 1 else None,
            "candidates": options,
        }
    return fields
