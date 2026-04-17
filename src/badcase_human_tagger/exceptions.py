"""Badcase Human Tagger 模块使用的异常类型定义。"""


class BadcaseHumanTaggerError(Exception):
    """Badcase Human Tagger 的基础异常类型。

    该异常类用于统一承接模块内部抛出的业务异常，
    便于命令行入口或上层调用方进行集中捕获。
    """


class InvalidBadcaseListError(BadcaseHumanTaggerError):
    """输入 badcase 列表结构不符合预期时抛出的异常。

    当输入 JSON 不是列表、列表元素缺少必要字段、
    `problem_id` 重复或 `correct` 不是 `False` 时，
    由该异常向上报告输入数据不合法。
    """


class SessionStateError(BadcaseHumanTaggerError):
    """会话快照状态不合法时抛出的异常。

    当会话文件结构损坏、来源文件与当前输入不匹配，
    或会话中的进度信息与输入题目列表无法对应时，
    由该异常向上报告恢复失败原因。
    """


class SessionLockError(BadcaseHumanTaggerError):
    """会话锁获取失败时抛出的异常。

    当同一个会话文件已经被其他进程占用，
    或锁文件状态异常无法安全接管时，
    由该异常阻止并发写入。
    """


class JsonFileError(BadcaseHumanTaggerError):
    """JSON 文件读写失败时抛出的异常。

    当输入文件不存在、JSON 解析失败，
    或快照文件、输出文件无法安全写入时，
    由该异常向上报告文件层面的失败原因。
    """
