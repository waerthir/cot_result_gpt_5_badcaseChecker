"""Badcase 提取核心逻辑。"""

from __future__ import annotations

from typing import Any

from .models import EvaluationDocument, JsonDict
from .validators import parse_evaluation_document


class BadcaseExtractor:
    """负责执行 badcase 提取流程的核心类。

    该类接收已经完成结构校验的评测文档，
    只保留 `correct` 为 `False` 的记录，
    不负责初始化或管理任何人工审核字段。
    """

    def extract(self, document: EvaluationDocument) -> list[JsonDict]:
        """从评测文档中提取所有 badcase 记录。

        功能说明：
        遍历已校验的评测文档，仅选择 `correct` 为 `False` 的条目，
        保留其原始字段原样输出，不在提取阶段追加人工审核信息。

        参数：
        - document: 已经完成结构校验的评测文档对象。

        返回：
        - list[JsonDict]: 仅包含错误样本的 JSON 对象列表。

        异常：
        - 无：该方法默认依赖调用方传入合法的 `EvaluationDocument`，
          当前实现本身不主动抛出业务异常。
        """

        badcases: list[JsonDict] = []
        for evaluation in document.evaluations:
            if evaluation["correct"] is False:
                badcases.append(dict(evaluation))
        return badcases


def extract_badcases(payload: Any) -> list[JsonDict]:
    """对原始 JSON 数据执行一次性 badcase 提取。

    功能说明：
    该函数是面向调用方的便捷接口，内部会先完成输入结构校验，
    再创建提取器并返回最终的 badcase 列表。

    参数：
    - payload: 原始 JSON 载荷，对应读取后的 Python 对象。

    返回：
    - list[JsonDict]: 从输入中筛选出的 badcase 列表。

    异常：
    - InvalidEvaluationResultError: 当输入结构不符合预期时，
      由内部校验逻辑向上抛出。
    """

    document = parse_evaluation_document(payload)
    extractor = BadcaseExtractor()
    return extractor.extract(document)
