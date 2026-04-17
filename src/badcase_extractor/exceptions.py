"""Badcase Extractor 模块使用的异常类型定义。"""


class BadcaseExtractorError(Exception):
    """Badcase Extractor 的基础异常类型。

    该异常类用于统一承接模块内部抛出的业务异常，
    便于命令行入口或上层调用方进行集中捕获。
    """


class InvalidEvaluationResultError(BadcaseExtractorError):
    """输入评测结果结构不符合预期时抛出的异常。

    当输入 JSON 不是对象、缺少 `evaluations` 数组，
    或其中单条评测项缺少必要字段、字段类型错误时，
    由该异常向上报告校验失败原因。
    """


class JsonFileError(BadcaseExtractorError):
    """JSON 文件读写失败时抛出的异常。

    当输入文件不存在、JSON 解析失败，
    或输出文件无法正常创建、写入时，
    由该异常向上报告文件层面的失败原因。
    """
