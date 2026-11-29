"""Compatibility exports; curriculum data is owned by the standalone learning_catalog package."""
from learning_catalog import ALIASES, CURRICULA, get_curriculum, list_curricula
__all__ = ["ALIASES", "CURRICULA", "get_curriculum", "list_curricula"]
