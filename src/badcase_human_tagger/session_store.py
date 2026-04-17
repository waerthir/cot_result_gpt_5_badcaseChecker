"""Badcase Human Tagger 的快照式会话存储。"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from .exceptions import SessionStateError
from .io import read_json_file, write_json_file_atomic
from .locks import SessionLock
from .models import JsonDict, SESSION_SCHEMA_VERSION, SessionSnapshot
from .validators import parse_session_snapshot


class SnapshotSessionStore:
    """负责会话快照创建、加载、校验与保存的存储类。

    该类将标注过程中的全部运行状态保存到单一 session 快照文件中，
    并通过原子写入确保程序中断时状态尽可能可恢复。
    """

    def __init__(self, session_path: Path) -> None:
        """初始化快照会话存储对象。

        功能说明：
        保存 session 文件路径，并根据该路径派生对应的锁文件路径。

        参数：
        - session_path: 当前标注任务使用的快照文件路径。

        返回：
        - None: 构造函数不返回任何结果。

        异常：
        - 无：当前构造过程本身不主动抛出业务异常。
        """

        self._session_path = session_path
        self._lock_path = session_path.with_name(f"{session_path.name}.lock")

    def acquire_lock(self) -> SessionLock:
        """创建当前会话对应的单写者锁对象。

        功能说明：
        为当前 session 文件生成专属锁对象，
        供上层通过 `with` 语句保护整个标注执行过程。

        参数：
        - self: 当前快照会话存储实例。

        返回：
        - SessionLock: 与当前 session 文件关联的锁对象。

        异常：
        - 无：当前方法仅构造锁对象，不主动抛出业务异常。
        """

        return SessionLock(self._lock_path)

    def load_or_create(self, source_path: Path, records: tuple[JsonDict, ...]) -> SessionSnapshot:
        """加载现有会话，若不存在则创建新的会话快照。

        功能说明：
        在 session 文件存在时完成读取、校验和来源一致性检查；
        在 session 文件不存在时根据当前输入 badcase 列表初始化新快照。

        参数：
        - source_path: 当前 badcase 输入文件路径。
        - records: 已完成结构校验的 badcase 记录元组。

        返回：
        - SessionSnapshot: 与当前输入数据一致且可继续使用的会话快照。

        异常：
        - SessionStateError: 当现有 session 文件与当前输入数据不一致，
          或 session 结构不合法时抛出。
        - JsonFileError: 当 session 文件存在但无法读取时由底层读写模块抛出。
        """

        if not self._session_path.exists():
            snapshot = self._build_initial_snapshot(source_path, records)
            self.save(snapshot)
            return snapshot

        payload = read_json_file(self._session_path)
        snapshot = parse_session_snapshot(payload)
        self._ensure_snapshot_matches_source(snapshot, source_path, records)
        normalized_index = calculate_next_index(snapshot.problem_order, snapshot.annotations)
        if normalized_index != snapshot.current_index:
            snapshot = SessionSnapshot(
                schema_version=snapshot.schema_version,
                source_path=snapshot.source_path,
                source_hash=snapshot.source_hash,
                problem_order=snapshot.problem_order,
                current_index=normalized_index,
                total_count=snapshot.total_count,
                annotations=dict(snapshot.annotations),
                created_at=snapshot.created_at,
                updated_at=snapshot.updated_at,
                completed_at=snapshot.completed_at,
            )
            self.save(snapshot)
        return snapshot

    def save(self, snapshot: SessionSnapshot) -> None:
        """将会话快照以原子方式保存到磁盘。

        功能说明：
        将内存中的会话对象转换为 JSON 兼容结构后写入 session 文件，
        用于在提交每一道题后持久化标注进度。

        参数：
        - snapshot: 待保存的会话快照对象。

        返回：
        - None: 写入成功后不返回任何结果。

        异常：
        - JsonFileError: 当 session 文件写入失败时由底层读写模块抛出。
        """

        payload = asdict(snapshot)
        write_json_file_atomic(self._session_path, payload)

    def _build_initial_snapshot(
        self,
        source_path: Path,
        records: tuple[JsonDict, ...],
    ) -> SessionSnapshot:
        """根据输入 badcase 列表构造初始会话快照。

        功能说明：
        为新的标注任务生成干净的初始状态，
        记录来源文件路径、输入摘要、题目顺序和空的标注结果集合。

        参数：
        - source_path: 当前 badcase 输入文件路径。
        - records: 已完成结构校验的 badcase 记录元组。

        返回：
        - SessionSnapshot: 可直接写入磁盘的初始会话快照对象。

        异常：
        - 无：当前方法仅基于传入数据构造新对象，不主动抛出业务异常。
        """

        timestamp = utc_now_isoformat()
        problem_order = tuple(record["problem_id"] for record in records)
        return SessionSnapshot(
            schema_version=SESSION_SCHEMA_VERSION,
            source_path=str(source_path.resolve()),
            source_hash=calculate_source_hash(records),
            problem_order=problem_order,
            current_index=0,
            total_count=len(records),
            annotations={},
            created_at=timestamp,
            updated_at=timestamp,
            completed_at=None,
        )

    def _ensure_snapshot_matches_source(
        self,
        snapshot: SessionSnapshot,
        source_path: Path,
        records: tuple[JsonDict, ...],
    ) -> None:
        """校验现有快照是否与当前输入来源一致。

        功能说明：
        防止用户在同一个 session 文件上切换输入数据，
        从而导致恢复出的人工标注结果与题目列表发生错位。

        参数：
        - snapshot: 从磁盘恢复出的会话快照对象。
        - source_path: 当前 badcase 输入文件路径。
        - records: 当前输入文件解析得到的 badcase 记录元组。

        返回：
        - None: 一致性校验通过时不返回任何结果。

        异常：
        - SessionStateError: 当来源路径、输入摘要、题目顺序或总题数不一致时抛出。
        """

        expected_source_path = str(source_path.resolve())
        expected_source_hash = calculate_source_hash(records)
        expected_problem_order = tuple(record["problem_id"] for record in records)
        if snapshot.source_path != expected_source_path:
            raise SessionStateError(
                "当前输入文件路径与已有会话不一致，无法安全恢复标注进度。"
            )
        if snapshot.source_hash != expected_source_hash:
            raise SessionStateError(
                "当前输入文件内容与已有会话不一致，无法安全恢复标注进度。"
            )
        if snapshot.problem_order != expected_problem_order:
            raise SessionStateError(
                "当前输入题目顺序与已有会话不一致，无法安全恢复标注进度。"
            )
        if snapshot.total_count != len(records):
            raise SessionStateError(
                "当前输入题目数量与已有会话不一致，无法安全恢复标注进度。"
            )
        if snapshot.current_index < 0 or snapshot.current_index > snapshot.total_count:
            raise SessionStateError("会话快照中的 `current_index` 超出合法范围。")


def calculate_source_hash(records: tuple[JsonDict, ...]) -> str:
    """计算输入 badcase 列表的稳定摘要。

    功能说明：
    使用排序键和稳定分隔符对输入记录进行序列化，
    再计算 SHA-256 摘要，用于恢复会话时校验输入数据是否发生变化。

    参数：
    - records: 已完成结构校验的 badcase 记录元组。

    返回：
    - str: 输入 badcase 列表的十六进制摘要字符串。

    异常：
    - 无：当前函数仅在内存中完成序列化和哈希计算，不主动抛出业务异常。
    """

    encoded = json.dumps(
        records,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def calculate_next_index(problem_order: tuple[str, ...], annotations: dict[str, str]) -> int:
    """根据题目顺序和已保存标注结果计算下一个待标注下标。

    功能说明：
    从头扫描题目顺序列表，找到第一个尚未写入 `annotations` 的题目位置，
    以此作为恢复会话时的下一个待标注下标。

    参数：
    - problem_order: 输入 badcase 的固定顺序主键列表。
    - annotations: 当前已经保存的人工标注结果映射。

    返回：
    - int: 下一个待标注题目的数组下标；若全部完成则返回总题数。

    异常：
    - 无：当前函数仅在内存中进行顺序扫描，不主动抛出业务异常。
    """

    next_index = 0
    for problem_id in problem_order:
        if problem_id not in annotations:
            break
        next_index += 1
    return next_index


def utc_now_isoformat() -> str:
    """生成当前 UTC 时间的 ISO 8601 字符串。

    功能说明：
    为 session 快照中的创建时间、更新时间和完成时间提供统一格式的时间戳。

    参数：
    - 无。

    返回：
    - str: 带时区信息的当前 UTC 时间字符串。

    异常：
    - 无：当前函数仅基于系统时间生成字符串，不主动抛出业务异常。
    """

    return datetime.now(timezone.utc).isoformat()
