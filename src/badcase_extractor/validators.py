"""输入评测结果的结构校验工具。"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .exceptions import InvalidEvaluationResultError
from .models import EvaluationDocument, JsonDict, REQUIRED_EVALUATION_FIELDS


def parse_evaluation_document(payload: Any) -> EvaluationDocument:
    """校验原始 JSON 载荷并返回标准化后的评测文档。

    功能说明：
    对输入的原始 JSON 数据进行整体结构校验，重点确认顶层对象
    是否包含 `evaluations` 数组，并逐项校验其中元素的字段完整性与类型。

    参数：
    - payload: 读取 JSON 文件后得到的原始 Python 对象。

    返回：
    - EvaluationDocument: 通过校验并标准化后的评测文档对象。

    异常：
    - InvalidEvaluationResultError: 当顶层结构不是对象，或缺少 `evaluations`
      数组，或数组中的元素不符合预期结构时抛出。
    """

    if not isinstance(payload, Mapping):
        raise InvalidEvaluationResultError("输入 JSON 必须是对象。")

    evaluations = payload.get("evaluations")
    if not isinstance(evaluations, list):
        raise InvalidEvaluationResultError(
            "输入 JSON 必须包含 `evaluations` 数组。"
        )

    normalized = tuple(_validate_evaluation(item, index) for index, item in enumerate(evaluations))
    return EvaluationDocument(evaluations=normalized)


def _validate_evaluation(item: Any, index: int) -> JsonDict:
    """校验单条评测记录并返回可安全复制的字典对象。

    功能说明：
    对 `evaluations` 数组中的单个元素进行字段级校验，
    确认其包含提取逻辑依赖的全部必要字段，并确保 `correct` 为布尔值。

    参数：
    - item: 待校验的单条评测记录。
    - index: 当前记录在 `evaluations` 数组中的下标，用于生成错误信息。

    返回：
    - JsonDict: 复制后的标准字典对象，供后续提取逻辑使用。

    异常：
    - InvalidEvaluationResultError: 当记录不是对象、缺少必要字段，
      或 `correct` 字段类型不是布尔值时抛出。
    """

    if not isinstance(item, Mapping):
        raise InvalidEvaluationResultError(
            f"evaluations[{index}] 必须是 JSON 对象。"
        )

    missing_fields = [field for field in REQUIRED_EVALUATION_FIELDS if field not in item]
    if missing_fields:
        missing = ", ".join(missing_fields)
        raise InvalidEvaluationResultError(
            f"evaluations[{index}] 缺少必要字段：{missing}。"
        )

    if not isinstance(item["correct"], bool):
        raise InvalidEvaluationResultError(
            f"evaluations[{index}].correct 必须是布尔值。"
        )

    return dict(item)
