"""Badcase Human Tagger 包内共享的数据模型定义。"""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

JsonDict = dict[str, Any]

REQUIRED_BADCASE_FIELDS = (
    "problem_id",
    "correct",
    "reason",
    "true_answer",
    "model_output",
)

SESSION_SCHEMA_VERSION = 1


@dataclass(frozen=True, slots=True)
class TaggerConfig:
    """Badcase Human Tagger 的运行配置。

    该数据类用于在命令行入口与标注执行逻辑之间传递输入路径、
    输出路径和会话快照路径。
    """

    input_path: Path
    output_path: Path
    session_path: Path


@dataclass(frozen=True, slots=True)
class SessionSnapshot:
    """标注会话的快照状态。

    该数据类记录会话恢复所需的全部关键状态，
    包括来源文件指纹、题目顺序、当前进度和已提交的人工标注结果。
    """

    schema_version: int
    source_path: str
    source_hash: str
    problem_order: tuple[str, ...]
    current_index: int
    total_count: int
    annotations: dict[str, str]
    created_at: str
    updated_at: str
    completed_at: str | None = None

    def with_annotation(
        self,
        problem_id: str,
        human_judge: str,
        current_index: int,
        updated_at: str,
    ) -> SessionSnapshot:
        """基于当前快照生成写入一条标注后的新快照。

        功能说明：
        复制当前会话快照，并将指定题目的人工标注写入 `annotations`，
        同时推进当前进度下标和更新时间。

        参数：
        - problem_id: 当前已完成标注的题目唯一标识。
        - human_judge: 用户刚刚提交的人工诊断结果。
        - current_index: 提交完成后应推进到的下一个题目下标。
        - updated_at: 本次写入完成时的时间戳字符串。

        返回：
        - SessionSnapshot: 包含最新标注结果的新会话快照对象。

        异常：
        - 无：当前方法仅基于已有数据构造新对象，不主动抛出业务异常。
        """

        updated_annotations = dict(self.annotations)
        updated_annotations[problem_id] = human_judge
        return replace(
            self,
            annotations=updated_annotations,
            current_index=current_index,
            updated_at=updated_at,
        )

    def with_completion(self, completed_at: str) -> SessionSnapshot:
        """基于当前快照生成完成标注后的新快照。

        功能说明：
        当全部题目已经完成并成功导出最终输出文件后，
        为会话快照补充完成时间信息。

        参数：
        - completed_at: 会话完成导出时的时间戳字符串。

        返回：
        - SessionSnapshot: 标记为已完成的新会话快照对象。

        异常：
        - 无：当前方法仅基于已有数据构造新对象，不主动抛出业务异常。
        """

        return replace(
            self,
            updated_at=completed_at,
            completed_at=completed_at,
        )
