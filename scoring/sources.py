"""Read each source once so the digest describes the bytes we evaluated."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
POLICY = {
    "operation": "record a rubric score",
    "guard": "required-input",
    "field": "input_present",
    "recovery": "request missing input",
}


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate key {key!r}")
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError(f"invalid number {value}")


def read(path):
    data = path.read_bytes()
    try:
        value = json.loads(data.decode("utf-8"), object_pairs_hook=unique_object,
                           parse_constant=reject_constant)
    except (ValueError, RecursionError) as exc:
        raise ValueError(f"{path.name}: {exc}") from exc
    return value, hashlib.sha256(data).hexdigest()


def load(batch):
    sources = {}
    values = []
    for name, path in (("policy", ROOT / "policy.json"),
                       ("rubric", ROOT / "rubric.json"), ("batch", batch)):
        value, digest = read(path)
        values.append(value)
        sources[name] = {"file": path.name, "sha256": digest}
    if values[0] != POLICY:
        raise ValueError("policy does not match the required-input lesson")
    return (*values, sources)
