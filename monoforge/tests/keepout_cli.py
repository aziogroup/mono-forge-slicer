"""高さ付きの衝突ボリューム(bed_exclude_volumes)を、CLI のスライスが守るかを確かめる。

    python monoforge/tests/keepout_cli.py <orca-slicer の実行ファイル> [ケース名 ...]

ベッドの手前を、高さ 162mm から上で使えなくして(待機中のツールの下を想定)、
使えない範囲に入る物は失敗し、入らない物は成功することを見る。
プロファイルは、このリポジトリの resources/profiles/Custom の「MyToolChanger」を使う。
"""
import json
import re
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PROFILES = [REPO / "resources" / "profiles" / d for d in ("Custom", "OrcaFilamentLibrary")]
ZONE = "161.9..200;0x0,350x0,350x28.4,0x28.4|200..250;0x0,350x0,350x54.6,0x54.6|250..;0x0,350x0,350x71.8,0x71.8"


def flatten(name, index):
    data = json.loads(index[name].read_text(encoding="utf-8"))
    parent = data.pop("inherits", None)
    return {**(flatten(parent, index) if parent else {}), **data}


def box(x0, y0, x1, y1, z1, z0=0.0):
    v = [(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    faces = [(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
             (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)]
    return [[v[i] for i in f] for f in faces]


def write_stl(path, triangles):
    with open(path, "wb") as f:
        f.write(b"\0" * 80 + struct.pack("<I", len(triangles)))
        for a, b, c in triangles:
            f.write(struct.pack("<12fH", 0, 0, 0, *a, *b, *c, 0))


BACK = [box(120, 120, 150, 150, 290), box(180, 120, 210, 150, 290)]
TOWER = {"enable_prime_tower": "1", "prime_tower_width": "35", "wipe_tower_x": ["150"]}

UNPRINTABLE = -102 & 0xFF  # CLI_GCODE_PATH_IN_UNPRINTABLE_AREA。終了コードは下の8ビットだけを比べる

# 名前: (物の一覧, プロセスの上書き, 期待する結果)。期待は "ok" か、エラーに出る文字列か、終了コード
CASES = {
    "奥の高い物": ([box(150, 100, 190, 140, 290)], {}, "ok"),
    "手前の低い物": ([box(150, 5, 190, 45, 150)], {}, "ok"),
    "上だけ奥へ引っ込んだ物": ([box(150, 5, 190, 140, 150) + box(150, 100, 190, 140, 290, 150)], {}, "ok"),
    "境目のすぐ奥": ([box(150, 73, 190, 110, 290)], {}, "ok"),
    "手前の高い物": ([box(150, 20, 190, 60, 290)], {}, "collision volume"),
    "境目のすぐ手前": ([box(150, 70, 190, 110, 290)], {}, "collision volume"),
    "奥のタワー": (BACK, {**TOWER, "wipe_tower_y": ["200"]}, "ok"),
    "手前の高いタワー": (BACK, {**TOWER, "wipe_tower_y": ["20"]}, "exclusion area"),
    # タワーは上ほど細い。土台とブリムだけが範囲の下に入り、範囲の高さでは入らない
    "土台だけ手前のタワー": (BACK, {**TOWER, "wipe_tower_y": ["67"]}, "ok"),
    # 2色目は高さ100mmまで。タワーもそこで終わるので、手前に置いてよい
    "手前の低いタワー": ([BACK[0], box(180, 120, 210, 150, 100)], {**TOWER, "wipe_tower_y": ["20"]}, "ok"),
    "手前へ回り込む風よけ": ([box(150, 100, 190, 140, 290)],
                    {"draft_shield": "enabled", "skirt_loops": "1", "skirt_distance": "60"}, UNPRINTABLE),
}


def run(orca, name, tmp):
    parts, overrides, expected = CASES[name]
    index = {p.stem: p for d in PROFILES for p in d.rglob("*.json")}
    machine = {**flatten("MyToolChanger 0.4 nozzle", index), "from": "User", "name": "TC test",
               "printable_area": ["0x0", "350x0", "350x350", "0x350"], "printable_height": "300",
               "machine_start_gcode": "G28\nG90\nG1 Z5 F600\nG1 X175 Y175 F6000",
               "machine_end_gcode": "M107", "bed_exclude_volumes": ZONE}
    process = {**flatten("0.28mm Extra Draft @MyToolChanger", index), "from": "User", "name": "P test",
               "compatible_printers": ["TC test"], "wall_loops": "1", "sparse_infill_density": "0%",
               "top_shell_layers": "1", "bottom_shell_layers": "1", "skirt_loops": "0", **overrides}
    filament = {**flatten("Generic PLA @MyToolChanger", index), "from": "User", "name": "F test",
                "compatible_printers": ["TC test"]}
    for key, data in (("m", machine), ("p", process), ("f", filament)):
        (tmp / f"{key}.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    models = []
    for i, triangles in enumerate(parts):
        write_stl(tmp / f"part{i}.stl", triangles)
        models.append(str(tmp / f"part{i}.stl"))
    out = tmp / "out"
    out.mkdir()
    filaments = ";".join([str(tmp / "f.json")] * len(parts))
    ids = ",".join(str(i + 1) for i in range(len(parts)))
    cmd = [str(orca), "--slice", "0", "--arrange", "0", "--debug", "2", "--datadir", str(tmp / "data"),
           "--load-settings", f"{tmp / 'm.json'};{tmp / 'p.json'}", "--load-filaments", filaments,
           "--load-filament-ids", ids, "--outputdir", str(out), *models]
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=out, timeout=300)
    log = p.stdout + p.stderr
    gcode = list(out.glob("*.gcode"))
    if expected == "ok":
        good = p.returncode == 0 and len(gcode) == 1
    elif isinstance(expected, int):
        good = p.returncode & 0xFF == expected
    else:
        good = p.returncode != 0 and re.search(expected, log, re.IGNORECASE) is not None
    return good, p.returncode, log


def main(argv):
    orca = Path(argv[0]).resolve()
    names = argv[1:] or list(CASES)
    failed = []
    for name in names:
        start = time.time()
        with tempfile.TemporaryDirectory(prefix="keepout-", ignore_cleanup_errors=True) as d:
            good, code, log = run(orca, name, Path(d))
        print(f"{'OK  ' if good else 'NG  '} {name} (期待: {CASES[name][2]}、終了コード {code}、{time.time() - start:.0f}秒)", flush=True)
        if not good:
            failed.append(name)
            print("\n".join("     " + x for x in log.strip().splitlines()[-12:]), flush=True)
    print(f"{len(names) - len(failed)}/{len(names)} 件が期待どおり")
    return 1 if failed else 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
