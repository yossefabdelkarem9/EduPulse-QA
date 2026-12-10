"""Loads config.yaml once and exposes project paths."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIG_FILE = ROOT / "config.yaml"


@lru_cache(maxsize=1)
def get_config() -> dict:
    with open(CONFIG_FILE, encoding="utf-8") as f:
        return yaml.safe_load(f)


def bylaw_cfg() -> dict:
    return get_config()["bylaw"]


def data_dir() -> Path:
    return ROOT / get_config()["data"]["dir"]


def raw_dir() -> Path:
    return ROOT / get_config()["data"]["raw_dir"]


def models_dir() -> Path:
    path = ROOT / get_config()["models_dir"]
    path.mkdir(exist_ok=True)
    return path


def documents_dir() -> Path:
    path = data_dir() / "documents"
    path.mkdir(parents=True, exist_ok=True)
    return path
