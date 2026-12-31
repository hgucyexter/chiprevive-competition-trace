"""全量离线测试总入口：运行全部 Python 套件并汇总（任一失败即非零退出）。

套件与预期用例数（数字仅用于汇总核对，真实通过以各套件输出为准）：
  run_tests（原有 14）
  test_eprj3（eprj3 48）
  test_observability（M6，6）
  test_process_capability（M5，10）
  test_mcp_gov（M2，18）
  test_multiagent（M3，13）
  test_real_writer（M1，10）
  test_lcsc_contract（v1.1 MCP 契约桩 14）
  test_v11（v1.1 自动查料与报告诊断 10）
  test_v12（v1.2 满级回升 D1–D31 新增 71）
建议：PYTHONDONTWRITEBYTECODE=1 python3 tests/run_all.py
"""
import os
import sys
import runpy

HERE = os.path.dirname(os.path.abspath(__file__))

# (模块文件, 预期用例数)
MODULES = [
    ('run_tests.py', 14),
    ('test_eprj3.py', 48),
    ('test_observability.py', 6),
    ('test_process_capability.py', 10),
    ('test_mcp_gov.py', 18),
    ('test_multiagent.py', 13),
    ('test_real_writer.py', 10),
    ('test_lcsc_contract.py', 14),
    ('test_v11.py', 10),
    ('test_v12.py', 71),
    ('test_v13.py', 25),
    ('test_v14.py', 25),
    ('test_v15.py', 20),
    ('test_v16.py', 6),
    ('test_v17.py', 8),
    ('test_v18.py', 11),
]


def main():
    # 边界 6：离线护栏必须在无 token/key 的环境下运行——在线能力（真 MCP /
    # 真 LLM）由专项验收单独覆盖，护栏只验证契约与逻辑，不随启动环境漂移。
    os.environ.pop('LCSC_MCP_TOKEN', None)
    os.environ.pop('LLM_API_KEY', None)
    grand = 0
    for mod, expected in MODULES:
        print("\n" + "=" * 64)
        print("RUN", mod)
        print("=" * 64)
        try:
            runpy.run_path(os.path.join(HERE, mod), run_name='__main__')
        except SystemExit as exc:
            if exc.code not in (0, None):
                print("套件失败:", mod, "exit", exc.code)
                sys.exit(1)
        grand += expected
    print("\n" + "#" * 64)
    print(f"全部 {len(MODULES)} 个 Python 套件通过，预期用例累计：{grand}")
    print("#" * 64)


if __name__ == '__main__':
    main()
