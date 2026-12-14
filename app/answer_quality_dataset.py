"""Backward-compatible facade for the Quality public package API."""
from app.modules.quality import DATASET_VERSION, DEFAULT_DATASET, load_cases

__all__ = ["DATASET_VERSION", "DEFAULT_DATASET", "load_cases"]
