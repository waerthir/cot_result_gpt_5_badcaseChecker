"""Badcase Human Tagger 输入与会话数据的结构校验工具。"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .exceptions import InvalidBadcaseListError, SessionStateError
from .models import JsonDict, REQUIRED_BADCASE_FIELDS, SESSION_SCHEMA_VERSION, SessionSnapshot


def parse_badcase_list(payload: Any) -> tuple[JsonDict, ...]:
    """校验 badcase 输入列表并返回标准化结果。

    功能说明：
    对输入 JSON 进行结构校验，确认其为 badcase 对象数组，
    每个元素都包含人工标注所需的必要字段且 `problem_id` 唯一。

    参数：
    - payload: 读取 JSON 文件后得到的原始 Python 对象。

    返回：
    - tuple[JsonDict, ...]: 通过校验并复制后的 badcase 记录元组。

    异常：
    - InvalidBadcaseListError: 当输入不是列表、记录结构不合法、
      `problem_id` 重复或 `correct` 不为 `False` 时抛出。
    """

    if not isinstance(payload, list):
        raise InvalidBadcaseListError("输入 JSON 必须是 badcase 对象数组。")

    records = tuple(_validate_badcase_record(item, index) for index, item in enumerate(payload))
    _ensure_unique_problem_ids(records)
    return records


def parse_session_snapshot(payload: Any) -> SessionSnapshot:
    """校验会话快照 JSON 并转换为会话对象。

    功能说明：
    对磁盘上的 session 快照进行结构校验，确认其字段齐全且类型正确，
    以便后续安全地恢复标注进度。

    参数：
    - payload: 读取 session JSON 文件后得到的原始 Python 对象。

    返回：
    - SessionSnapshot: 通过校验后的会话快照对象。

    异常：
    - SessionStateError: 当会话文件不是对象、缺少必要字段、
      字段类型错误或 schema 版本不受支持时抛出。
    """

    if not isinstance(payload, Mapping):
        raise SessionStateError("会话快照必须是 JSON 对象。")

    required_fields = (
        "schema_version",
        "source_path",
        "source_hash",
        "problem_order",
        "current_index",
        "total_count",
        "annotations",
        "created_at",
        "updated_at",
        "completed_at",
    )
    missing_fields = [field for field in required_fields if field not in payload]
    if missing_fields:
        missing = ", ".join(missing_fields)
        raise SessionStateError(f"会话快照缺少必要字段：{missing}。")

    if payload["schema_version"] != SESSION_SCHEMA_VERSION:
        raise SessionStateError(
            f"不支持的会话 schema 版本：{payload['schema_version']}。"
        )

    if not isinstance(payload["source_path"], str):
        raise SessionStateError("会话快照的 `source_path` 必须是字符串。")
    if not isinstance(payload["source_hash"], str):
        raise SessionStateError("会话快照的 `source_hash` 必须是字符串。")
    if not isinstance(payload["problem_order"], list) or not all(
        isinstance(item, str) for item in payload["problem_order"]
    ):
        raise SessionStateError("会话快照的 `problem_order` 必须是字符串数组。")
    if not isinstance(payload["current_index"], int):
        raise SessionStateError("会话快照的 `current_index` 必须是整数。")
    if not isinstance(payload["total_count"], int):
        raise SessionStateError("会话快照的 `total_count` 必须是整数。")
    if not isinstance(payload["annotations"], Mapping):
        raise SessionStateError("会话快照的 `annotations` 必须是对象。")
    if not isinstance(payload["created_at"], str):
        raise SessionStateError("会话快照的 `created_at` 必须是字符串。")
    if not isinstance(payload["updated_at"], str):
        raise SessionStateError("会话快照的 `updated_at` 必须是字符串。")
    if payload["completed_at"] is not None and not isinstance(payload["completed_at"], str):
        raise SessionStateError("会话快照的 `completed_at` 必须是字符串或 null。")

    annotations: dict[str, str] = {}
    for problem_id, human_judge in payload["annotations"].items():
        if not isinstance(problem_id, str):
            raise SessionStateError("会话快照的 `annotations` 键必须是字符串。")
        if not isinstance(human_judge, str):
            raise SessionStateError("会话快照的 `annotations` 值必须是字符串。")
        annotations[problem_id] = human_judge

    return SessionSnapshot(
        schema_version=payload["schema_version"],
        source_path=payload["source_path"],
        source_hash=payload["source_hash"],
        problem_order=tuple(payload["problem_order"]),
        current_index=payload["current_index"],
        total_count=payload["total_count"],
        annotations=annotations,
        created_at=payload["created_at"],
        updated_at=payload["updated_at"],
        completed_at=payload["completed_at"],
    )


def _validate_badcase_record(item: Any, index: int) -> JsonDict:
    """校验单条 badcase 记录并返回复制后的字典对象。

    功能说明：
    对 badcase 列表中的单个元素进行字段级校验，
    确认其包含人工标注所依赖的全部必要字段且 `correct` 为 `False`。

    参数：
    - item: 待校验的单条 badcase 记录。
    - index: 当前记录在 badcase 列表中的下标，用于生成错误信息。

    返回：
    - JsonDict: 复制后的标准字典对象，供后续标注流程使用。

    异常：
    - InvalidBadcaseListError: 当记录不是对象、缺少必要字段，
      或 `correct` 字段不为 `False` 时抛出。
    """

    if not isinstance(item, Mapping):
        raise InvalidBadcaseListError(f"badcase[{index}] 必须是 JSON 对象。")

    missing_fields = [field for field in REQUIRED_BADCASE_FIELDS if field not in item]
    if missing_fields:
        missing = ", ".join(missing_fields)
        raise InvalidBadcaseListError(f"badcase[{index}] 缺少必要字段：{missing}。")

    if item["correct"] is not False:
        raise InvalidBadcaseListError(
            f"badcase[{index}].correct 必须严格为 false。"
        )

    if not isinstance(item["problem_id"], str) or not item["problem_id"].strip():
        raise InvalidBadcaseListError(
            f"badcase[{index}].problem_id 必须是非空字符串。"
        )

    return dict(item)


def _ensure_unique_problem_ids(records: tuple[JsonDict, ...]) -> None:
    """校验 badcase 列表中的 `problem_id` 是否唯一。

    功能说明：
    确保输入题目列表中的主键可以唯一标识每一道题，
    避免会话恢复与人工标注结果发生错配。

    参数：
    - records: 已通过单条校验的 badcase 记录元组。

    返回：
    - None: 校验通过时不返回任何结果。

    异常：
    - InvalidBadcaseListError: 当发现重复的 `problem_id` 时抛出。
    """

    seen_problem_ids: set[str] = set()
    for index, record in enumerate(records):
        problem_id = record["problem_id"]
        if problem_id in seen_problem_ids:
            raise InvalidBadcaseListError(
                f"badcase[{index}] 的 problem_id 重复：{problem_id}。"
            )
        seen_problem_ids.add(problem_id)
