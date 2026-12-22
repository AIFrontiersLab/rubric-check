"""Build the entire report before opening a destination."""
import re

from demo import decide
from . import FORMAT, rubric, sources


def identifier(value, label):
    if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", value):
        raise ValueError(f"invalid {label}")
    return value


def build(path):
    policy, rules, batch, provenance = sources.load(path)
    rubric.validate(rules)
    if not isinstance(batch, dict) or set(batch) != {"change", "reviewer", "cases"}:
        raise ValueError("expected change, reviewer and cases")
    change = identifier(batch["change"], "change")
    reviewer = identifier(batch["reviewer"], "reviewer")
    if not isinstance(batch["cases"], list) or not batch["cases"]:
        raise ValueError("expected a nonempty cases array")
    seen = set()
    records, requests = [], []
    for index, case in enumerate(batch["cases"], 1):
        if not isinstance(case, dict) or set(case) - {"id", "input", "ratings"}:
            raise ValueError(f"invalid case {index}")
        key = identifier(case.get("id"), f"case {index} id")
        if key in seen:
            raise ValueError(f"duplicate case {key}")
        seen.add(key)
        decision = decide(case, policy)
        allowed = decision["decision"] == "allow"
        row = {"id": key, policy["field"]: allowed, **decision}
        if allowed:
            records.append({**row, **rubric.score(case, rules)})
        else:
            requests.append(row)
    holds = sum(row["status"] == "hold" for row in records)
    return {"format": FORMAT, "change": change, "reviewer": reviewer,
            "sources": provenance, "rubric_version": rules["version"],
            "threshold": rules["threshold"], "records": records,
            "requests": requests, "holds": holds,
            "recommendation": "hold" if holds or requests else "pass"}
