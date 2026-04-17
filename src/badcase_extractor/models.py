"""Badcase Extractor 包内共享的数据模型定义。"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

JsonDict = dict[str, Any]

REQUIRED_EVALUATION_FIELDS = (
    "problem_id",
    "correct",
    "reason",
    "true_answer",
    "model_output",
)


@dataclass(frozen=True, slots=True)
class ExtractionConfig:
    """Badcase 提取任务的运行配置。

    该数据类用于在命令行入口与执行逻辑之间传递输入路径
    与输出路径，不承载任何人工审核状态相关配置。
    """

    input_path: Path
    output_path: Path


@dataclass(frozen=True, slots=True)
class EvaluationDocument:
    """完成校验后的评测结果文档。

    该数据类仅保留当前提取流程真正需要使用的 `evaluations` 字段，
    表示已经通过结构校验、可安全进入提取阶段的评测数据。
    """

    evaluations: tuple[JsonDict, ...]
