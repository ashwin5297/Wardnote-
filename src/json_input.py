"""Reject ambiguous input before fields are used for patient matching or export."""
import json


def unique_object(pairs):
    fields = {}
    for name, value in pairs:
        if name in fields:
            # A source key can itself contain private data.
            raise ValueError("Repeated JSON key.")
        fields[name] = value
    return fields


def invalid_constant(_):
    raise ValueError("Invalid JSON number.")


def read_json(source):
    return json.loads(source, object_pairs_hook=unique_object, parse_constant=invalid_constant)
