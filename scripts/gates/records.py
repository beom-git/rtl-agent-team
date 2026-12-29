"""Read structured evidence without accepting duplicate fields."""
import json


def unique(pairs):
    data = {}
    for key, value in pairs:
        if key in data:
            raise ValueError(f'duplicate key {key}')
        data[key] = value
    return data


def read(path):
    return json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=unique)
