"""Reflex agents package.

Prefer explicit imports (`from app.agents.sentinel import sentinel`) over
`from app.agents import sentinel` so tests and tools avoid eager-loading every agent.
"""

from app.agents.archivist import archivist
from app.agents.auditor import auditor
from app.agents.correlator import correlator
from app.agents.medic import medic
from app.agents.pathologist import pathologist
from app.agents.sentinel import sentinel
from app.agents.strategist import strategist
from app.agents.tutor import tutor
from app.agents.warden import warden

__all__ = [
    "sentinel",
    "correlator",
    "pathologist",
    "strategist",
    "warden",
    "medic",
    "auditor",
    "archivist",
    "tutor",
]
