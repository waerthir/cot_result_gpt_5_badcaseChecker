"""Badcase Human Tagger 的交互式标注流程实现。"""

from __future__ import annotations

import sys
from collections.abc import Callable
from pathlib import Path
from typing import TextIO

from .formatter import format_badcase_record
from .io import read_json_file, write_json_file_atomic
from .models import JsonDict, SessionSnapshot, TaggerConfig
from .session_store import SnapshotSessionStore, calculate_next_index, utc_now_isoformat
from .validators import parse_badcase_list


class BadcaseHumanTagger:
    """负责执行交互式 badcase 人工标注的核心类。

    该类封装输入数据读取、session 快照恢复、终端交互、逐题持久化和最终导出，
    实现“每提交一题就保存一次”的快照式人工标注流程。
    """

    def __init__(
        self,
        config: TaggerConfig,
        input_func: Callable[[str], str] = input,
        output_stream: TextIO | None = None,
    ) -> None:
        """初始化交互式 badcase 人工标注器。

        功能说明：
        保存运行配置、用户输入函数和终端输出流，
        供后续执行完整标注流程时使用。

        参数：
        - config: 当前标注任务的输入、输出与 session 配置。
        - input_func: 用于读取用户标注输入的可调用对象，默认使用内置 `input`。
        - output_stream: 用于输出终端展示文本的文本流对象；为 `None` 时使用标准输出。

        返回：
        - None: 构造函数不返回任何结果。

        异常：
        - 无：当前构造过程本身不主动抛出业务异常。
        """

        self._config = config
        self._input_func = input_func
        self._output_stream = output_stream or sys.stdout

    def run(self) -> list[JsonDict]:
        """执行一次完整的 badcase 人工标注流程。

        功能说明：
        读取 badcase 输入列表，加载或创建 session 快照，
        逐题展示并收集人工诊断结果，在每次提交后立刻保存快照，
        全部完成后导出带 `human_judge` 字段的最终输出文件。

        参数：
        - self: 当前人工标注器实例。

        返回：
        - list[JsonDict]: 完成标注后导出的最终 badcase 结果列表。

        异常：
        - InvalidBadcaseListError: 当输入 badcase 列表结构不合法时抛出。
        - SessionStateError: 当已有 session 无法与当前输入安全匹配时抛出。
        - SessionLockError: 当同一会话已被其他进程占用时抛出。
        - JsonFileError: 当输入、session 或输出文件读写失败时抛出。
        - KeyboardInterrupt: 当用户在输入过程中主动中断程序时向上抛出。
        """

        records = self._load_records(self._config.input_path)
        session_store = SnapshotSessionStore(self._config.session_path)
        with session_store.acquire_lock():
            snapshot = session_store.load_or_create(self._config.input_path, records)
            snapshot = self._run_interactive_loop(records, snapshot, session_store)
            output_records = build_output_records(records, snapshot.annotations)
            write_json_file_atomic(self._config.output_path, output_records)
            completed_snapshot = snapshot.with_completion(utc_now_isoformat())
            session_store.save(completed_snapshot)
            self._write_line(
                f"标注完成，共 {len(output_records)} 题，输出文件：{self._config.output_path}"
            )
            return output_records

    def _load_records(self, input_path: Path) -> tuple[JsonDict, ...]:
        """读取并校验 badcase 输入列表。

        功能说明：
        从输入 JSON 文件加载原始数据，并将其解析为可安全标注的 badcase 记录序列。

        参数：
        - input_path: badcase 输入 JSON 文件路径。

        返回：
        - tuple[JsonDict, ...]: 已通过结构校验的 badcase 记录元组。

        异常：
        - JsonFileError: 当输入文件无法读取或解析为 JSON 时抛出。
        - InvalidBadcaseListError: 当 badcase 列表结构不符合预期时抛出。
        """

        payload = read_json_file(input_path)
        return parse_badcase_list(payload)

    def _run_interactive_loop(
        self,
        records: tuple[JsonDict, ...],
        snapshot: SessionSnapshot,
        session_store: SnapshotSessionStore,
    ) -> SessionSnapshot:
        """执行逐题展示、输入与快照保存的交互循环。

        功能说明：
        根据当前 session 快照恢复到正确的题目位置，
        对尚未标注的题目逐条展示并读取输入，
        每次提交后立即保存更新后的 session 快照。

        参数：
        - records: 已通过结构校验的 badcase 记录元组。
        - snapshot: 当前会话快照对象。
        - session_store: 当前会话对应的快照存储对象。

        返回：
        - SessionSnapshot: 包含最新全部进度的会话快照对象。

        异常：
        - JsonFileError: 当 session 快照写入失败时由底层存储层抛出。
        - KeyboardInterrupt: 当用户在输入过程中主动中断程序时向上抛出。
        """

        next_index = calculate_next_index(snapshot.problem_order, snapshot.annotations)
        current_snapshot = snapshot
        for index in range(next_index, len(records)):
            record = records[index]
            human_judge = self._prompt_for_judge(record, index + 1, len(records))
            current_snapshot = current_snapshot.with_annotation(
                problem_id=record["problem_id"],
                human_judge=human_judge,
                current_index=index + 1,
                updated_at=utc_now_isoformat(),
            )
            session_store.save(current_snapshot)
        return current_snapshot

    def _prompt_for_judge(self, record: JsonDict, index: int, total: int) -> str:
        """展示单条题目并读取用户输入的人工诊断结果。

        功能说明：
        将当前 badcase 记录输出到终端，然后调用输入函数获取用户标注；
        当用户按下回车后，该返回值将被视为本题已提交的人工诊断结果。

        参数：
        - record: 当前待标注的 badcase 记录。
        - index: 当前题目的人类可读序号，从 1 开始。
        - total: 当前会话中的 badcase 总数。

        返回：
        - str: 用户刚刚输入并确认提交的人工诊断结果。

        异常：
        - KeyboardInterrupt: 当用户在输入过程中按下中断快捷键时向上抛出。
        """

        self._write_line(format_badcase_record(record, index, total))
        return self._input_func("请输入 human_judge，按 Enter 提交：")

    def _write_line(self, text: str) -> None:
        """向输出流写入一段文本并自动补换行。

        功能说明：
        将展示信息或流程提示输出到终端文本流中，
        统一处理换行和刷新逻辑。

        参数：
        - text: 需要写入输出流的文本内容。

        返回：
        - None: 写入完成后不返回任何结果。

        异常：
        - OSError: 当输出流写入失败时可能由底层文本流抛出。
        """

        self._output_stream.write(f"{text}\n")
        self._output_stream.flush()


def build_output_records(
    records: tuple[JsonDict, ...],
    annotations: dict[str, str],
) -> list[JsonDict]:
    """根据输入 badcase 和已保存标注结果构建最终输出列表。

    功能说明：
    按输入顺序复制每条 badcase 记录，并在末尾附加对应的 `human_judge` 字段，
    生成符合模块定义的最终输出结构。

    参数：
    - records: 原始 badcase 记录元组。
    - annotations: 已保存的人工标注结果映射，键为 `problem_id`。

    返回：
    - list[JsonDict]: 可直接写入最终输出文件的列表结构。

    异常：
    - KeyError: 当某条记录尚无对应 `human_judge` 时由字典访问抛出。
    """

    output_records: list[JsonDict] = []
    for record in records:
        output_record = dict(record)
        output_record["human_judge"] = annotations[record["problem_id"]]
        output_records.append(output_record)
    return output_records
