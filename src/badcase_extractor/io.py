"""JSON 文件读写工具。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .exceptions import JsonFileError


def read_json_file(path: Path) -> Any:
    """读取并解析指定路径下的 JSON 文件。

    功能说明：
    以 UTF-8 编码打开输入文件，并将其内容反序列化为 Python 对象，
    供后续校验与提取逻辑使用。

    参数：
    - path: 待读取的 JSON 文件路径。

    返回：
    - Any: 解析得到的 Python 对象，通常为字典或列表。

    异常：
    - JsonFileError: 当文件不存在、内容不是合法 JSON，
      或读取过程中发生系统级 IO 错误时抛出。
    """

    try:
        with path.open("r", encoding="utf-8") as file:
            return json.load(file)
    except FileNotFoundError as exc:
        raise JsonFileError(f"输入文件不存在：{path}") from exc
    except json.JSONDecodeError as exc:
        raise JsonFileError(f"输入文件不是合法 JSON：{path}") from exc
    except OSError as exc:
        raise JsonFileError(f"读取输入文件失败：{path}") from exc


def write_json_file(path: Path, payload: Any) -> None:
    """将 Python 对象写入指定路径的 JSON 文件。

    功能说明：
    自动创建输出目录，使用 UTF-8 编码和稳定的缩进格式写出 JSON，
    以便后续人工查看与二次处理。

    参数：
    - path: 输出 JSON 文件路径。
    - payload: 待写入的 Python 对象。

    返回：
    - None: 写入成功后不返回结果。

    异常：
    - JsonFileError: 当目录创建失败、文件写入失败，
      或其他系统级 IO 错误发生时抛出。
    """

    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as file:
            json.dump(payload, file, ensure_ascii=False, indent=2)
            file.write("\n")
    except OSError as exc:
        raise JsonFileError(f"写入输出文件失败：{path}") from exc
