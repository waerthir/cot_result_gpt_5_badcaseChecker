"""Badcase Human Tagger 的命令行入口实现。"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from .exceptions import BadcaseHumanTaggerError
from .models import TaggerConfig
from .tagger import BadcaseHumanTagger


def configure_stdio_utf8() -> None:
    """尽可能将标准输入输出流调整为 UTF-8 编码。

    功能说明：
    在 Windows 终端环境中，标准输入输出编码可能不是 UTF-8，
    会导致中文标注内容在读取或打印时出现乱码。
    该函数会在支持 `reconfigure` 的情况下将标准流编码切换为 UTF-8。

    参数：
    - 无。

    返回：
    - None: 配置完成后不返回任何结果。

    异常：
    - 无：当前函数对不支持重配置的标准流采取静默跳过策略。
    """

    for stream_name in ("stdin", "stdout", "stderr"):
        stream = getattr(sys, stream_name, None)
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            reconfigure(encoding="utf-8", errors="replace")


def build_parser() -> argparse.ArgumentParser:
    """构建命令行参数解析器。

    功能说明：
    定义 Badcase Human Tagger 所需的输入参数和可选会话路径参数，
    使调用方可以通过终端显式启动人工标注流程。

    参数：
    - 无。

    返回：
    - argparse.ArgumentParser: 配置完成的参数解析器对象。

    异常：
    - 无：当前实现仅创建并返回解析器，不主动抛出业务异常。
    """

    parser = argparse.ArgumentParser(
        description="对 badcase 列表进行交互式人工标注，并使用快照会话自动恢复进度。"
    )
    parser.add_argument("input_json", type=Path, help="输入 badcase JSON 路径。")
    parser.add_argument("output_json", type=Path, help="输出带 human_judge 的 JSON 路径。")
    parser.add_argument(
        "--session-json",
        type=Path,
        default=None,
        help="会话快照 JSON 路径；不传时默认使用 output 路径同目录下的 *.session.json。",
    )
    return parser


def derive_session_path(output_path: Path) -> Path:
    """根据输出路径推导默认的会话快照路径。

    功能说明：
    在用户未显式指定 session 路径时，
    自动将输出文件名转换为同目录下的 `*.session.json` 文件。

    参数：
    - output_path: 最终输出文件路径。

    返回：
    - Path: 默认的 session 快照文件路径。

    异常：
    - 无：当前函数仅根据输出路径构造新的路径对象。
    """

    return output_path.with_name(f"{output_path.stem}.session.json")


def run(config: TaggerConfig) -> int:
    """根据运行配置执行一次完整的人工标注任务。

    功能说明：
    创建交互式标注器并执行完整流程，
    包括 session 恢复、逐题输入、快照写入和最终输出导出。

    参数：
    - config: 当前人工标注任务的输入、输出与 session 配置。

    返回：
    - int: 执行成功时返回 `0`。

    异常：
    - BadcaseHumanTaggerError: 当模块内部发生可预期业务异常时向上抛出。
    - KeyboardInterrupt: 当用户主动中断交互输入时向上抛出。
    """

    tagger = BadcaseHumanTagger(config)
    tagger.run()
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """解析命令行参数并执行程序主流程。

    功能说明：
    该函数是命令行程序的主入口，负责解析参数、组装运行配置，
    并统一处理业务异常和用户主动中断，返回适合终端使用的退出码。

    参数：
    - argv: 可选的命令行参数序列；为 `None` 时使用进程实际参数。

    返回：
    - int: 执行成功返回 `0`，业务异常返回 `1`，用户中断返回 `130`。

    异常：
    - 无：函数内部会捕获已知业务异常和用户中断并转为返回码。
    """

    configure_stdio_utf8()
    parser = build_parser()
    args = parser.parse_args(argv)
    session_path = args.session_json or derive_session_path(args.output_json)
    config = TaggerConfig(
        input_path=args.input_json,
        output_path=args.output_json,
        session_path=session_path,
    )

    try:
        return run(config)
    except KeyboardInterrupt:
        print("用户中断，已保存此前成功提交的标注进度。", file=sys.stderr)
        return 130
    except BadcaseHumanTaggerError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
