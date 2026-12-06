from dataclasses import dataclass
import json


ACTIONS = {"allow", "drop"}


@dataclass(frozen=True)
class Expected:
    case_id: str
    action: str


@dataclass(frozen=True)
class Event:
    event_id: str
    case_id: str
    action: str


def read_rows(path, row_type, unique_field):
    rows = []
    identifiers = set()
    with path.open(encoding="utf-8") as source:
        for line_number, line in enumerate(source, 1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
                if not isinstance(record, dict):
                    raise ValueError("expected a JSON object")
                row = row_type(**record)
                if any(not isinstance(value, str) or not value.strip() or "\0" in value for value in record.values()):
                    raise ValueError("all fields must be non-empty strings without NUL")
                if row.action not in ACTIONS:
                    raise ValueError("action must be allow or drop")
                identifier = getattr(row, unique_field)
                if identifier in identifiers:
                    raise ValueError(f"duplicate {unique_field}: {identifier}")
            except (TypeError, ValueError) as error:
                raise ValueError(f"{path}:{line_number}: {error}") from error
            identifiers.add(identifier)
            rows.append(row)
    return rows
