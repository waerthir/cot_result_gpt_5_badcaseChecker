"""Badcase Extractor 的命令行入口实现。"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from .exceptions import BadcaseExtractorError
from .extractor import BadcaseExtractor
from .io import read_json_file, write_json_file
from .models import ExtractionConfig
from .validators import parse_evaluation_document


def build_parser() -> argparse.ArgumentParser:
    """构建命令行参数解析器。

    功能说明：
    定义命令行所需的输入参数与帮助信息，
    使调用方可以通过终端传入输入 JSON 路径和输出 JSON 路径。

    参数：
    - 无。

    返回：
    - argparse.ArgumentParser: 配置完成的参数解析器对象。

    异常：
    - 无：当前实现仅创建并返回解析器，不主动抛出业务异常。
    """

    parser = argparse.ArgumentParser(
        description="从评测结果 JSON 中提取错误样本。"
    )
    parser.add_argument("input_json", type=Path, help="输入评测结果 JSON 路径。")
    parser.add_argument("output_json", type=Path, help="输出 badcase JSON 路径。")
    return parser


def run(config: ExtractionConfig) -> int:
    """根据运行配置执行一次完整的 badcase 提取任务。

    功能说明：
    依次完成输入文件读取、结构校验、badcase 提取与输出文件写入，
    并在成功后向标准输出打印提取结果摘要。

    参数：
    - config: 提取任务所需的输入输出路径配置。

    返回：
    - int: 成功时返回 `0`。

    异常：
    - JsonFileError: 当输入文件读取失败或输出文件写入失败时抛出。
    - InvalidEvaluationResultError: 当输入 JSON 结构不符合预期时抛出。
    """

    payload = read_json_file(config.input_path)
    document = parse_evaluation_document(payload)
    extractor = BadcaseExtractor()
    badcases = extractor.extract(document)
    write_json_file(config.output_path, badcases)
    print(f"已提取 {len(badcases)} 条 badcase，输出到 {config.output_path}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """解析命令行参数并执行程序主流程。

    功能说明：
    该函数是命令行程序的主入口，负责解析参数、组装运行配置，
    并统一捕获模块内部定义的业务异常后返回适合终端使用的退出码。

    参数：
    - argv: 可选的命令行参数序列；为 `None` 时使用进程实际参数。

    返回：
    - int: 执行成功返回 `0`，出现已知业务异常时返回 `1`。

    异常：
    - 无：函数内部会捕获 `BadcaseExtractorError` 及其子类并转为返回码。
    """

    parser = build_parser()
    args = parser.parse_args(argv)
    config = ExtractionConfig(
        input_path=args.input_json,
        output_path=args.output_json,
    )

    try:
        return run(config)
    except BadcaseExtractorError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
