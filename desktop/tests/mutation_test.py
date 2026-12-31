"""变异测试：对关键逻辑注入变异，确认测试能 KILLED（反假绿）。

对每个变异点，在临时副本中把源码的真实片段替换为变异片段，运行对应测试：
  - 测试失败（非零退出）=> KILLED（测试有效，能抓住该缺陷）
  - 测试仍通过（零退出）=> SURVIVED（假绿，必须补强测试）
全部变异须 KILLED；任一 SURVIVED 以非零退出。
用法：PYTHONDONTWRITEBYTECODE=1 python3 tests/mutation_test.py
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

# (id, 相对文件, 原始片段, 变异片段, 运行的测试文件)
MUTATIONS = [
    ("M1 M维无几何误给满分",
     "src/process_capability/m_score.py",
     "return SubScore('M', 0.0, 25, [",
     "return SubScore('M', 25.0, 25, [",
     "tests/test_process_capability.py"),
    ("M2 线宽门槛被置零",
     "src/process_capability/rules.py",
     "min_trace_width_mm=0.10,",
     "min_trace_width_mm=0.0,",
     "tests/test_process_capability.py"),
    ("M3 熔断失败不计数",
     "src/mcp_gov/circuit_breaker.py",
     "self._failures += 1",
     "self._failures += 0",
     "tests/test_mcp_gov.py"),
    ("M4 写工具默认放行",
     "src/mcp_gov/governance.py",
     "if not self.is_write_enabled(name):",
     "if False and not self.is_write_enabled(name):",
     "tests/test_mcp_gov.py"),
    ("M5 回滚变空操作",
     "src/multiagent/rollback.py",
     "ir.__dict__.update(restored.__dict__)",
     "pass  # mutated no-op",
     "tests/test_multiagent.py"),
    ("M6 文档不再真实置位",
     "src/repair.py",
     "setattr(ir.documents, key, True)",
     "setattr(ir.documents, key, False)",
     "tests/run_tests.py"),
    ("M7 参数校验恒真",
     "src/mcp_gov/validation.py",
     "if errors:",
     "if False and errors:",
     "tests/test_mcp_gov.py"),
    ("M8 Critic 允许同角色",
     "src/multiagent/critic.py",
     "if critic_role == generator_role:",
     "if False and critic_role == generator_role:",
     "tests/test_multiagent.py"),
    ("M9 真实写入跳过审批",
     "src/writers/real_writer.py",
     "if not change.approved:",
     "if False and not change.approved:",
     "tests/test_real_writer.py"),
    ("M10 线宽公式被常量化",
     "src/solver.py",
     "return w_mil * UM_PER_MIL / 1000.0",
     "return 0.5",
     "tests/run_tests.py"),
]


def main():
    work = tempfile.mkdtemp(prefix="chiprevive_mut_")
    base = os.path.join(work, "proj")
    shutil.copytree(ROOT, base,
                    ignore=shutil.ignore_patterns("__pycache__", ".git"))
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1",
               PYTHONPATH=os.path.join(base, "core"))
    for k in ('LLM_API_KEY', 'LLM_BASE_URL', 'LLM_MODEL',
              'LCSC_MCP_TOKEN', 'LCSC_MCP_REFRESH_TOKEN'):
        env.pop(k, None)

    killed = 0
    try:
        for mid, rel, old, new, test_file in MUTATIONS:
            fpath = os.path.join(base, rel)
            original = open(fpath, encoding="utf-8").read()
            if old not in original:
                print(f"ERROR 变异片段未找到: {mid}")
                return 2
            mutated = original.replace(old, new, 1)
            with open(fpath, "w", encoding="utf-8") as fh:
                fh.write(mutated)
            proc = subprocess.run(
                [sys.executable, os.path.join(base, test_file)],
                cwd=base, env=env, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL)
            status = "KILLED" if proc.returncode != 0 else "SURVIVED"
            print(f"{status:8s} {mid}")
            if proc.returncode == 0:
                print("  !! 变异存活，测试存在假绿")
            else:
                killed += 1
            with open(fpath, "w", encoding="utf-8") as fh:
                fh.write(original)
    finally:
        shutil.rmtree(work, ignore_errors=True)

    total = len(MUTATIONS)
    print(f"\n变异结果：{killed}/{total} KILLED")
    return 0 if killed == total else 1


if __name__ == "__main__":
    sys.exit(main())
