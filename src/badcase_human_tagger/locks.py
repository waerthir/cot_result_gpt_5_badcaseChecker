"""Badcase Human Tagger 的会话锁工具。"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from .exceptions import SessionLockError


class SessionLock:
    """基于锁文件的单写者会话锁。

    该类用于在同一时刻只允许一个进程写入某个会话快照文件，
    并支持在检测到陈旧锁时自动回收。
    """

    def __init__(self, lock_path: Path) -> None:
        """初始化会话锁对象。

        功能说明：
        保存锁文件路径，供后续获取锁和释放锁时使用。

        参数：
        - lock_path: 当前会话对应的锁文件路径。

        返回：
        - None: 构造函数不返回任何结果。

        异常：
        - 无：当前构造过程本身不主动抛出业务异常。
        """

        self._lock_path = lock_path
        self._acquired = False

    def __enter__(self) -> SessionLock:
        """进入上下文并获取会话锁。

        功能说明：
        供 `with` 语句使用，在进入上下文时自动尝试获取锁文件。

        参数：
        - self: 当前会话锁实例。

        返回：
        - SessionLock: 已成功获取锁的当前实例。

        异常：
        - SessionLockError: 当锁已被其他存活进程占用且无法安全接管时抛出。
        """

        self.acquire()
        return self

    def __exit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        """退出上下文并释放会话锁。

        功能说明：
        供 `with` 语句使用，在离开上下文时自动删除锁文件，
        避免后续正常启动被误判为并发写入。

        参数：
        - exc_type: 上下文内异常类型，可能为 `None`。
        - exc: 上下文内异常对象，可能为 `None`。
        - traceback: 上下文内异常回溯对象，可能为 `None`。

        返回：
        - None: 释放完成后不返回任何结果。

        异常：
        - 无：该方法内部对释放锁失败采取静默容错，不主动抛出业务异常。
        """

        self.release()

    def acquire(self) -> None:
        """尝试获取当前会话的锁文件。

        功能说明：
        通过独占创建锁文件实现单写者保护；
        若检测到锁文件已存在，则读取其中记录的进程信息，
        对陈旧锁进行自动清理后再重试一次。

        参数：
        - self: 当前会话锁实例。

        返回：
        - None: 获取成功后不返回任何结果。

        异常：
        - SessionLockError: 当锁文件被其他仍在运行的进程占用，
          或锁文件状态异常无法安全接管时抛出。
        """

        self._lock_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            self._create_lock_file()
            self._acquired = True
            return
        except FileExistsError:
            metadata = _read_lock_metadata(self._lock_path)
            if _is_stale_lock(metadata):
                try:
                    self._lock_path.unlink()
                except OSError as exc:
                    raise SessionLockError(
                        f"检测到陈旧锁但无法删除：{self._lock_path}"
                    ) from exc
                try:
                    self._create_lock_file()
                    self._acquired = True
                    return
                except FileExistsError as exc:
                    raise SessionLockError(
                        f"会话正在被其他进程使用：{self._lock_path}"
                    ) from exc

            raise SessionLockError(f"会话正在被其他进程使用：{self._lock_path}")

    def release(self) -> None:
        """释放当前会话锁。

        功能说明：
        当当前实例持有锁文件时删除对应锁文件，
        结束本次写入会话的独占占用。

        参数：
        - self: 当前会话锁实例。

        返回：
        - None: 释放完成后不返回任何结果。

        异常：
        - 无：释放过程中出现文件已不存在等情况时会静默忽略。
        """

        if not self._acquired:
            return
        try:
            if self._lock_path.exists():
                self._lock_path.unlink()
        except OSError:
            pass
        finally:
            self._acquired = False

    def _create_lock_file(self) -> None:
        """以独占方式创建锁文件并写入元数据。

        功能说明：
        使用操作系统级别的独占创建语义生成锁文件，
        并写入当前进程编号用于后续陈旧锁判断。

        参数：
        - self: 当前会话锁实例。

        返回：
        - None: 创建成功后不返回任何结果。

        异常：
        - FileExistsError: 当锁文件已存在时由底层文件系统抛出。
        - OSError: 当锁文件无法创建或写入时由底层文件系统抛出。
        """

        flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY
        file_descriptor = os.open(str(self._lock_path), flags)
        try:
            metadata = {
                "pid": os.getpid(),
            }
            with os.fdopen(file_descriptor, "w", encoding="utf-8") as file:
                json.dump(metadata, file, ensure_ascii=False)
        except Exception:
            try:
                os.close(file_descriptor)
            except OSError:
                pass
            raise


def _read_lock_metadata(lock_path: Path) -> dict[str, Any]:
    """读取锁文件中的元数据。

    功能说明：
    在锁文件已存在时尝试读取其中记录的元信息，
    供后续判断锁是否为陈旧锁使用。

    参数：
    - lock_path: 待读取的锁文件路径。

    返回：
    - dict[str, Any]: 解析得到的锁文件元数据；若读取失败则返回空字典。

    异常：
    - 无：读取失败时返回空字典，不主动抛出业务异常。
    """

    try:
        with lock_path.open("r", encoding="utf-8") as file:
            payload = json.load(file)
        if isinstance(payload, dict):
            return payload
    except (OSError, json.JSONDecodeError):
        return {}
    return {}


def _is_stale_lock(metadata: dict[str, Any]) -> bool:
    """判断锁文件是否属于已经失效的进程。

    功能说明：
    根据锁文件中记录的进程编号检查该进程是否仍在运行；
    若锁文件缺少有效进程编号，或对应进程已经不存在，
    则认为该锁可以安全回收。

    参数：
    - metadata: 锁文件中读取到的元数据字典。

    返回：
    - bool: `True` 表示锁文件可视为陈旧锁，`False` 表示锁仍有效。

    异常：
    - 无：当前函数内部会吞掉进程探测中的系统异常并返回保守结果。
    """

    pid = metadata.get("pid")
    if not isinstance(pid, int):
        return True
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    except PermissionError:
        return False
    except OSError:
        return True
    return False
