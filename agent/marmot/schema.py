"""A small JSON Schema (2020-12) validator for MARMOT's own schemas.

It supports the keywords those schemas use: type (string or list), const, enum,
pattern, minLength, minimum, required, properties, additionalProperties false,
minItems, items, contains, anyOf, oneOf and local $ref. It is not a general
validator. Unknown keywords such as format are ignored.
"""
import re

_TYPES = {"object": dict, "array": list, "string": str, "integer": int, "number": (int, float),
          "boolean": bool, "null": type(None)}


def _resolve(schema, root):
    while "$ref" in schema:
        ref = schema["$ref"]
        if not ref.startswith("#/"):
            raise ValueError(f"unsupported $ref {ref}")
        node = root
        for part in ref[2:].split("/"):
            node = node[part]
        schema = node
    return schema


def errors(inst, schema, root=None, path="$"):
    """Return a list of error strings; empty means valid."""
    root = schema if root is None else root
    schema = _resolve(schema, root)
    out = []
    t = schema.get("type")
    if t is not None:
        names = t if isinstance(t, list) else [t]
        ok = any(isinstance(inst, _TYPES[n]) and not (n in ("integer", "number") and isinstance(inst, bool)) for n in names)
        if not ok:
            return [f"{path}: expected {t}"]
    if "const" in schema and inst != schema["const"]:
        out.append(f"{path}: expected {schema['const']!r}")
    if "enum" in schema and inst not in schema["enum"]:
        out.append(f"{path}: {inst!r} not in {schema['enum']}")
    if isinstance(inst, str):
        if "pattern" in schema and not re.search(schema["pattern"], inst):
            out.append(f"{path}: {inst!r} does not match {schema['pattern']}")
        if len(inst) < schema.get("minLength", 0):
            out.append(f"{path}: shorter than {schema['minLength']}")
    if isinstance(inst, (int, float)) and not isinstance(inst, bool) and "minimum" in schema and inst < schema["minimum"]:
        out.append(f"{path}: below {schema['minimum']}")
    if isinstance(inst, dict):
        for k in schema.get("required", []):
            if k not in inst:
                out.append(f"{path}: missing {k}")
        props = schema.get("properties", {})
        for k, v in inst.items():
            if k in props:
                out += errors(v, props[k], root, f"{path}.{k}")
            elif schema.get("additionalProperties") is False:
                out.append(f"{path}: unexpected {k}")
    if isinstance(inst, list):
        if len(inst) < schema.get("minItems", 0):
            out.append(f"{path}: fewer than {schema['minItems']} items")
        if "items" in schema:
            for i, x in enumerate(inst):
                out += errors(x, schema["items"], root, f"{path}[{i}]")
        if "contains" in schema and not any(not errors(x, schema["contains"], root) for x in inst):
            out.append(f"{path}: no item matches 'contains'")
    if "anyOf" in schema and not any(not errors(inst, s, root, path) for s in schema["anyOf"]):
        out.append(f"{path}: matches none of anyOf")
    if "oneOf" in schema:
        n = sum(1 for s in schema["oneOf"] if not errors(inst, s, root, path))
        if n != 1:
            out.append(f"{path}: matches {n} of oneOf, expected 1")
    return out
