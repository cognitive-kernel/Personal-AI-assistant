"""Portable built-in curriculum catalog and topic expansion utilities."""
from .catalog import ALIASES, CURRICULA, get_curriculum, list_curricula
from .expansion import CURRICULUM_EXPANSIONS, extend_curricula
__all__ = ["ALIASES", "CURRICULA", "get_curriculum", "list_curricula", "CURRICULUM_EXPANSIONS", "extend_curricula"]
