import sys
from p1lib import *
D = ROOT / "data"
if sys.argv[1] == "tune": build("tune", [D / f"selfplay{i}.csv" for i in ("", 2, 3, 4, 5)])
else: build(sys.argv[1], sys.argv[2:])
