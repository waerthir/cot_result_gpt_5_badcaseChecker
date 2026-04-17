"""Badcase Human Tagger 使用的 JSON 文件读写工具。"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from .exceptions import JsonFileError


def read_json_file(path: Path) -> Any:
    """读取并解析指定路径下的 JSON 文件。

    功能说明：
    以 UTF-8 编码打开输入文件，并将其内容反序列化为 Python 对象，
    供后续校验、恢复与导出逻辑使用。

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


def write_json_file_atomic(path: Path, payload: Any) -> None:
    """以原子替换方式写入 JSON 文件。

    功能说明：
    先将 JSON 内容写入同目录的临时文件，
    再通过原子替换将临时文件移动到目标路径，
    降低中断时输出文件损坏的风险。

    参数：
    - path: 输出 JSON 文件路径。
    - payload: 待写入的 Python 对象。

    返回：
    - None: 写入成功后不返回结果。

    异常：
    - JsonFileError: 当目录创建失败、临时文件写入失败、
      或原子替换失败时抛出。
    """

    temp_path = _build_temp_path(path)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with temp_path.open("w", encoding="utf-8") as file:
            json.dump(payload, file, ensure_ascii=False, indent=2)
            file.write("\n")
        os.replace(temp_path, path)
    except OSError as exc:
        raise JsonFileError(f"写入输出文件失败：{path}") from exc
    finally:
        if temp_path.exists():
            try:
                temp_path.unlink()
            except OSError:
                pass


def _build_temp_path(path: Path) -> Path:
    """为原子写入生成同目录临时文件路径。

    功能说明：
    基于目标路径名称和当前进程编号生成独立的临时文件路径，
    以便在写入完成后执行原子替换。

    参数：
    - path: 最终目标文件路径。

    返回：
    - Path: 与目标文件同目录的临时文件路径。

    异常：
    - 无：该函数仅基于输入路径构造新的路径对象。
    """

    return path.with_name(f".{path.name}.{os.getpid()}.tmp")
