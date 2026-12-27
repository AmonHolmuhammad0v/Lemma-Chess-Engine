"""Три варианта src/eval.cpp для матчей: веса с набора настройки, подвижность у всех в виде готовой таблицы."""
import re, shutil, sys
from p1lib import *
W = np.load(ROOT / "research/P1/weights_tuning.npz"); OUT = Path(sys.argv[1]); OUT.mkdir(exist_ok=True)
for name, k in (("linear", "линейная"), ("sqrt", "корень"), ("table", "таблица")):
    f = ROOT / f"research/P1/eval_{name}.cpp"; shutil.copy(ROOT / "src/eval.cpp", f)
    v = W[k]; w = np.zeros(T.N_ALL); w[BASE] = v[:NB]; T.EVAL = f; T.write_weights(w)
    rows = []
    for t in range(1, 7):
        m = np.zeros(28)
        if t in OFF: m[:SIZE[t]] = v[NB + OFF[t]:NB + OFF[t] + SIZE[t]]
        rows.append("{" + ",".join(str(round(x)) for x in m) + "}")
    s = f.read_text()
    a = s.index("struct MobilityTable {"); b = s.index("const MobilityTable MOBILITY_TABLE;")
    s = s[:a] + f"// P1, форма: {k}. Готовые значения M(n), одинаковое устройство у всех трёх вариантов.\nstruct MobilityTable {{\n    int value[6][28] = {{" + ",\n        ".join(rows) + "};\n};\n" + s[b:]
    s = s.replace("const double MOBILITY_WEIGHT[6]", "[[maybe_unused]] const double MOBILITY_WEIGHT[6]").replace("const double MOBILITY_NORMAL[6]", "[[maybe_unused]] const double MOBILITY_NORMAL[6]")
    f.write_text(s); d = OUT / name; shutil.rmtree(d, ignore_errors=True); d.mkdir()
    for q in ("src", "Makefile", "tests"): (shutil.copytree if (ROOT / q).is_dir() else shutil.copy)(ROOT / q, d / q)
    shutil.copy(f, d / "src/eval.cpp")
