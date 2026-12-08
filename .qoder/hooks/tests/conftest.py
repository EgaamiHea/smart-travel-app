"""钩子测试装配：把 src/ 与 tests/ 加入 sys.path，无需 pip install。"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "src"
for p in (str(SRC), str(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)