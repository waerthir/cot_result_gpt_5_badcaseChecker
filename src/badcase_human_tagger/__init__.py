"""Badcase Human Tagger 包的对外导出定义。"""

from .cli import main
from .tagger import BadcaseHumanTagger

__all__ = ["BadcaseHumanTagger", "main"]
