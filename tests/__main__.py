"""在仓库根目录执行 python -m tests。测试依赖见 tests/requirements.txt。"""

import shutil
import subprocess
import unittest
from pathlib import Path


def main():
    tests = Path(__file__).resolve().parent
    suite = unittest.defaultTestLoader.discover(str(tests), top_level_dir=str(tests.parent))
    result = unittest.TextTestRunner().run(suite)

    node = shutil.which("node")
    if not node:
        raise SystemExit("未找到 Node.js，无法运行 HTTP 接口测试。")
    files = sorted(tests.rglob("*.test.mjs"))
    if not files:
        raise SystemExit("未找到 Node.js 测试文件。")
    js = subprocess.run([node, "--test", *files], cwd=tests.parent)
    return 0 if result.wasSuccessful() and js.returncode == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
