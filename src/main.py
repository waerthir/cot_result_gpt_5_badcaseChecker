"""项目根入口的兼容提示脚本。"""


def main() -> int:
    """输出可用模块入口并提醒用户按模块分别运行。

    功能说明：
    由于项目已拆分为多个独立模块入口，
    该脚本不再直接执行业务逻辑，而是明确提示用户使用对应的入口脚本。

    参数：
    - 无。

    返回：
    - int: 固定返回 `1`，表示当前入口仅用于提示，不执行实际业务。

    异常：
    - 无：当前函数仅输出提示信息，不主动抛出业务异常。
    """

    print("请直接运行对应入口脚本，而不是使用统一的 src/main.py。")
    print("Badcase Extractor 入口：python src/run_badcase_extractor.py <输入json> <输出json>")
    print(
        "Badcase Human Tagger 入口：python src/run_badcase_human_tagger.py <输入json> <输出json> [--session-json 会话路径]"
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
