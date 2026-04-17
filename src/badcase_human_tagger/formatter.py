"""Badcase Human Tagger 的终端展示格式化工具。"""

from __future__ import annotations

import json

from .models import JsonDict


def format_badcase_record(record: JsonDict, index: int, total: int) -> str:
    """将单条 badcase 记录格式化为适合终端展示的文本。

    功能说明：
    将当前题目的进度信息与题目字段按固定顺序组织为多行文本，
    便于用户在终端中阅读后输入人工诊断结果。

    参数：
    - record: 当前待标注的 badcase 记录。
    - index: 当前题目的人类可读序号，从 1 开始。
    - total: 当前会话中 badcase 的总数。

    返回：
    - str: 可直接输出到终端的完整展示文本。

    异常：
    - 无：当前函数仅做字符串格式化，不主动抛出业务异常。
    """

    lines = [
        "=" * 80,
        f"当前进度：第 {index} / {total} 题",
        "-" * 80,
    ]
    for key, value in record.items():
        lines.append(f"{key}:")
        lines.append(_format_value(value))
        lines.append("")
    return "\n".join(lines).rstrip()


def _format_value(value: object) -> str:
    """将字段值格式化为适合终端展示的字符串。

    功能说明：
    对字符串值直接原样展示，
    对其他 JSON 兼容值使用带缩进的 JSON 字符串展示，
    以保证终端输出可读性。

    参数：
    - value: 需要展示的字段值。

    返回：
    - str: 可直接输出的字段文本。

    异常：
    - 无：当前函数仅做值到字符串的转换，不主动抛出业务异常。
    """

    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False, indent=2)
