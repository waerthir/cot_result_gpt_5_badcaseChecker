"""Badcase Human Tagger 的单元测试。"""

from __future__ import annotations

import json
import sys
import unittest
from io import StringIO
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from badcase_human_tagger.cli import derive_session_path
from badcase_human_tagger.exceptions import SessionStateError
from badcase_human_tagger.models import TaggerConfig
from badcase_human_tagger.tagger import BadcaseHumanTagger


class BadcaseHumanTaggerTestCase(unittest.TestCase):
    """验证快照式人工标注流程与恢复行为的测试类。"""

    def test_resume_from_snapshot_after_interruption(self) -> None:
        """验证中断后可从 session 快照继续标注。

        功能说明：
        首次运行时在完成第一题后主动触发中断，
        检查 session 快照已保存第一题结果；随后再次启动，
        确认程序会从第二题继续并正确导出最终输出文件。

        参数：
        - self: 当前测试用例实例。

        返回：
        - None: 测试通过时不返回任何结果。

        异常：
        - AssertionError: 当恢复行为或最终输出与预期不一致时由断言抛出。
        """

        payload = [
            {
                "problem_id": "prob_a",
                "correct": False,
                "reason": "原因 A",
                "true_answer": "答案 A",
                "model_output": "输出 A",
            },
            {
                "problem_id": "prob_b",
                "correct": False,
                "reason": "原因 B",
                "true_answer": "答案 B",
                "model_output": "输出 B",
            },
        ]

        artifact_dir = ROOT / "tests_artifacts_human_tagger"
        artifact_dir.mkdir(exist_ok=True)
        input_path = artifact_dir / "badcases.json"
        output_path = artifact_dir / "tagged_output.json"
        session_path = derive_session_path(output_path)
        input_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

        interrupted_output = StringIO()

        def interrupted_input(prompt: str) -> str:
            """模拟用户在第二次输入前主动中断程序。

            功能说明：
            第一次调用返回人工诊断结果，
            第二次调用抛出 `KeyboardInterrupt` 以模拟终端中断。

            参数：
            - prompt: 当前输入提示文本。

            返回：
            - str: 第一次调用时返回的人工诊断结果字符串。

            异常：
            - KeyboardInterrupt: 第二次调用时主动抛出，模拟用户中断。
            """

            call_count = getattr(interrupted_input, "call_count", 0)
            interrupted_input.call_count = call_count + 1
            if interrupted_input.call_count == 1:
                return "诊断一"
            raise KeyboardInterrupt()

        try:
            tagger = BadcaseHumanTagger(
                TaggerConfig(
                    input_path=input_path,
                    output_path=output_path,
                    session_path=session_path,
                ),
                input_func=interrupted_input,
                output_stream=interrupted_output,
            )
            with self.assertRaises(KeyboardInterrupt):
                tagger.run()

            session_payload = json.loads(session_path.read_text(encoding="utf-8"))
            self.assertEqual(session_payload["current_index"], 1)
            self.assertEqual(session_payload["annotations"]["prob_a"], "诊断一")
            self.assertNotIn("prob_b", session_payload["annotations"])

            resumed_output = StringIO()

            def resumed_input(prompt: str) -> str:
                """模拟恢复会话后用户完成剩余题目的输入。

                功能说明：
                在恢复运行时返回第二题的人工诊断结果，
                使整个标注任务顺利完成。

                参数：
                - prompt: 当前输入提示文本。

                返回：
                - str: 第二题对应的人工诊断结果字符串。

                异常：
                - 无：当前模拟输入不主动抛出业务异常。
                """

                return "诊断二"

            resumed_tagger = BadcaseHumanTagger(
                TaggerConfig(
                    input_path=input_path,
                    output_path=output_path,
                    session_path=session_path,
                ),
                input_func=resumed_input,
                output_stream=resumed_output,
            )
            output_records = resumed_tagger.run()

            self.assertEqual(output_records[0]["human_judge"], "诊断一")
            self.assertEqual(output_records[1]["human_judge"], "诊断二")
            written_payload = json.loads(output_path.read_text(encoding="utf-8"))
            self.assertEqual(written_payload[0]["human_judge"], "诊断一")
            self.assertEqual(written_payload[1]["human_judge"], "诊断二")
        finally:
            for path in (output_path, session_path, input_path):
                if path.exists():
                    path.unlink()
            lock_path = session_path.with_name(f"{session_path.name}.lock")
            if lock_path.exists():
                lock_path.unlink()
            if artifact_dir.exists():
                artifact_dir.rmdir()

    def test_reject_session_when_input_source_changes(self) -> None:
        """验证 session 快照与输入来源不一致时会拒绝恢复。

        功能说明：
        先创建并保存一份已完成标注的 session 快照，
        再修改输入文件内容并重新启动标注器，
        检查程序会抛出来源不一致异常，防止错位恢复。

        参数：
        - self: 当前测试用例实例。

        返回：
        - None: 测试通过时不返回任何结果。

        异常：
        - AssertionError: 当程序未按预期拒绝不一致 session 时由断言抛出。
        """

        first_payload = [
            {
                "problem_id": "prob_a",
                "correct": False,
                "reason": "原因 A",
                "true_answer": "答案 A",
                "model_output": "输出 A",
            }
        ]
        second_payload = [
            {
                "problem_id": "prob_changed",
                "correct": False,
                "reason": "原因变化",
                "true_answer": "答案变化",
                "model_output": "输出变化",
            }
        ]

        artifact_dir = ROOT / "tests_artifacts_human_tagger"
        artifact_dir.mkdir(exist_ok=True)
        input_path = artifact_dir / "badcases.json"
        output_path = artifact_dir / "tagged_output.json"
        session_path = derive_session_path(output_path)
        input_path.write_text(json.dumps(first_payload, ensure_ascii=False), encoding="utf-8")

        try:
            tagger = BadcaseHumanTagger(
                TaggerConfig(
                    input_path=input_path,
                    output_path=output_path,
                    session_path=session_path,
                ),
                input_func=lambda prompt: "诊断一",
                output_stream=StringIO(),
            )
            tagger.run()

            input_path.write_text(json.dumps(second_payload, ensure_ascii=False), encoding="utf-8")
            changed_tagger = BadcaseHumanTagger(
                TaggerConfig(
                    input_path=input_path,
                    output_path=output_path,
                    session_path=session_path,
                ),
                input_func=lambda prompt: "诊断二",
                output_stream=StringIO(),
            )
            with self.assertRaises(SessionStateError):
                changed_tagger.run()
        finally:
            for path in (output_path, session_path, input_path):
                if path.exists():
                    path.unlink()
            lock_path = session_path.with_name(f"{session_path.name}.lock")
            if lock_path.exists():
                lock_path.unlink()
            if artifact_dir.exists():
                artifact_dir.rmdir()


if __name__ == "__main__":
    unittest.main()
