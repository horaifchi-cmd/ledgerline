"""Deterministic analysis core for Ledgerline.

The package has no network, database, model, or clock dependency. Callers pass
closed bars and receive a versioned fact bundle plus an evidence-linked report.
"""

from .engine import analyze, build_preview
from .types import AnalysisError, Bar, Report

__all__ = ["AnalysisError", "Bar", "Report", "analyze", "build_preview"]
