"""Finds and loads every skill in this folder."""

import importlib
import pkgutil

from .base import Skill


def load_skills():
    """Return one of each skill: is_first skills, then in file name order."""
    skills = []
    for info in sorted(pkgutil.iter_modules(__path__), key=lambda i: i.name):
        module = importlib.import_module(f"{__name__}.{info.name}")
        for item in vars(module).values():
            if (
                isinstance(item, type)
                and issubclass(item, Skill)
                and item.__module__ == module.__name__
                and item is not Skill
            ):
                skills.append(item())
    return sorted(skills, key=lambda skill: not skill.is_first)
