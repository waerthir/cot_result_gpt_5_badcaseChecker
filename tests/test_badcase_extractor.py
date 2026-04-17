"""Badcase Extractor 的单元测试。"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from badcase_extractor.cli import run
from badcase_extractor.extractor import extract_badcases
from badcase_extractor.models import ExtractionConfig


class ExtractBadcasesTestCase(unittest.TestCase):
    """验证 badcase 提取逻辑与命令行执行流程的测试类。"""

    def test_extract_badcases_keeps_original_fields_without_adding_review_fields(self) -> None:
        """验证错误样本会保留原字段且不追加人工审核字段。

        功能说明：
        构造同时包含正确样本和错误样本的输入，
        检查提取结果只包含错误样本，并确认原始附加字段不会丢失，
        同时确认提取阶段不会主动创建 `human_judge` 等人工审核字段。

        参数：
        - self: 当前测试用例实例。

        返回：
        - None: 测试通过时不返回任何结果。

        异常：
        - AssertionError: 当提取结果与预期不一致时由断言抛出。
        """

        payload = {
            "accuracy": 0.5,
            "correct_count": 1,
            "total_valid": 2,
            "evaluations": [
                {
                    "problem_id": "prob_ok",
                    "correct": True,
                    "reason": "right",
                    "true_answer": "A",
                    "model_output": "A",
                },
                {
                    "problem_id": "prob_bad",
                    "correct": False,
                    "reason": "wrong",
                    "true_answer": "B",
                    "model_output": "C",
                    "extra_note": "keep me",
                },
            ],
        }

        result = extract_badcases(payload)

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["problem_id"], "prob_bad")
        self.assertEqual(result[0]["extra_note"], "keep me")
        self.assertNotIn("human_judge", result[0])

    def test_existing_review_field_is_kept_as_original_input(self) -> None:
        """验证输入中已有的人工审核字段会被原样保留。

        功能说明：
        构造一个已经包含 `human_judge` 字段的错误样本，
        确认提取阶段不会修改这类额外字段，而是按原样透传。

        参数：
        - self: 当前测试用例实例。

        返回：
        - None: 测试通过时不返回任何结果。

        异常：
        - AssertionError: 当提取结果中的额外字段未被原样保留时抛出。
        """

        payload = {
            "evaluations": [
                {
                    "problem_id": "prob_bad",
                    "correct": False,
                    "reason": "wrong",
                    "true_answer": "B",
                    "model_output": "C",
                    "human_judge": "accepted",
                }
            ]
        }

        result = extract_badcases(payload)

        self.assertEqual(result[0]["human_judge"], "accepted")

    def test_cli_run_writes_output_json(self) -> None:
        """验证命令行执行逻辑能够正确写出输出 JSON 文件。

        功能说明：
        在测试目录下创建临时输入文件，调用命令行执行函数，
        检查输出文件存在且内容满足预期格式，最后清理测试工件。

        参数：
        - self: 当前测试用例实例。

        返回：
        - None: 测试通过时不返回任何结果。

        异常：
        - AssertionError: 当执行结果码或输出文件内容不符合预期时抛出。
        - OSError: 当测试工件创建或删除失败时可能由底层文件系统抛出。
        """

        payload = {
            "evaluations": [
                {
                    "problem_id": "prob_bad",
                    "correct": False,
                    "reason": "wrong",
                    "true_answer": "B",
                    "model_output": "C",
                }
            ]
        }

        artifact_dir = ROOT / "tests_artifacts"
        artifact_dir.mkdir(exist_ok=True)
        input_path = artifact_dir / "cli_input.json"
        output_path = artifact_dir / "nested" / "cli_output.json"
        try:
            input_path.write_text(
                json.dumps(payload, ensure_ascii=False),
                encoding="utf-8",
            )

            exit_code = run(ExtractionConfig(input_path=input_path, output_path=output_path))

            self.assertEqual(exit_code, 0)
            output_payload = json.loads(output_path.read_text(encoding="utf-8"))
            self.assertEqual(len(output_payload), 1)
            self.assertNotIn("human_judge", output_payload[0])
        finally:
            if output_path.exists():
                output_path.unlink()
            if input_path.exists():
                input_path.unlink()
            if output_path.parent.exists():
                output_path.parent.rmdir()
            if artifact_dir.exists():
                artifact_dir.rmdir()


if __name__ == "__main__":
    unittest.main()
