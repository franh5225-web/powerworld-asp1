#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""Utilitários compartilhados entre os scripts ASP 1 / PowerWorld."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any


EMPTY_VALUES = (None, "")


def is_empty(value: Any) -> bool:
    return value in EMPTY_VALUES


def as_list(value: Any) -> list:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def normalize_key(key: Any) -> str:
    if key is None:
        return ""

    return (
        str(key)
        .strip()
        .lower()
        .replace(" ", "")
        .replace("_", "")
        .replace("-", "")
        .replace(":", "")
        .replace("(", "")
        .replace(")", "")
        .replace("%", "percent")
        .replace("/", "")
        .replace(".", "")
    )


def parse_float(value: Any) -> float | None:
    if value is None:
        return None

    text = str(value).strip()

    if not text:
        return None

    text = text.replace('"', "")
    text = text.replace("°", "")
    text = text.replace(",", ".")

    try:
        return float(text)
    except ValueError:
        return None


def get_value(row: dict[str, Any], *possible_keys: str) -> Any:
    normalized = {}

    for key, value in row.items():
        normalized_key = normalize_key(key)
        if normalized_key:
            normalized[normalized_key] = value

    for key in possible_keys:
        normalized_key = normalize_key(key)
        if normalized_key in normalized:
            return normalized[normalized_key]

    return None


def get_float(row: dict[str, Any], *possible_keys: str) -> float | None:
    return parse_float(get_value(row, *possible_keys))


def get_text(row: dict[str, Any], *possible_keys: str) -> str:
    value = get_value(row, *possible_keys)
    if value is None:
        return ""
    return str(value).strip()


def read_csv_file(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []

    encodings = ["utf-8-sig", "utf-8", "cp1252", "latin1"]
    last_error = None

    for encoding in encodings:
        try:
            with path.open("r", encoding=encoding, newline="") as file:
                lines = file.readlines()

            if not lines:
                return []

            # PowerWorld costuma exportar:
            # linha 1: tipo do objeto, ex.: Bus, Branch, Gen, Load
            # linha 2: cabeçalho real
            if len(lines) >= 2 and "," not in lines[0]:
                lines = lines[1:]

            reader = csv.DictReader(lines)
            return [dict(row) for row in reader]

        except UnicodeDecodeError as exc:
            last_error = exc
            continue

    raise RuntimeError(
        f"Não foi possível ler {path} com os encodings testados. "
        f"Último erro: {last_error}"
    )


def write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
