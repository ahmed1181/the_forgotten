"""Run the whole Phase 0 benchmark matrix, one process per configuration (clean GL state each time).

    py tools/bench/run_all.py [OUT.jsonl] [--quick]

Writes one JSON line per run and prints a table. Close other programs and plug the laptop in first
(Intel GPUs clock down on battery). Takes about 10 minutes.
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))

RUNS = [
    # name, args
    ("low 720p", ["--tier", "low"]),
    ("medium 720p", ["--tier", "medium"]),
    ("high 720p", ["--tier", "high"]),
    ("ultra 720p", ["--tier", "ultra"]),
    ("low 1080p", ["--tier", "low", "--res", "1920x1080"]),
    ("medium 1080p", ["--tier", "medium", "--res", "1920x1080"]),
    ("medium 720p, one draw call per tree", ["--tier", "medium", "--naive"]),
    ("medium 720p, 8000 trees", ["--tier", "medium", "--trees", "8000"]),
    ("medium 720p, rain", ["--tier", "medium", "--rain"]),
    ("medium 720p, render scale 0.5", ["--tier", "medium", "--override", '{"scale": 0.5}']),
    ("medium 720p, render scale 1.0", ["--tier", "medium", "--override", '{"scale": 1.0}']),
    ("medium 720p, no post (ssao/bloom/rays/fxaa off)",
     ["--tier", "medium", "--override", '{"ssao": 0, "bloom": false, "rays": false, "fxaa": false}']),
    ("high 720p, retro look", ["--tier", "high", "--look", "retro"]),
]


def main(argv):
    quick = "--quick" in argv
    argv = [a for a in argv if a != "--quick"]
    out = argv[0] if argv else os.path.join(ROOT, "docs", "phase0", "bench_results.jsonl")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    rows = []
    for name, args in RUNS:
        cmd = [sys.executable, os.path.join(HERE, "bench.py"), *args, "--frames", "300" if quick else "900"]
        print("running:", name, flush=True)
        p = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)
        txt = p.stdout
        try:
            res = json.loads(txt[txt.index("{"):])
        except ValueError:
            print("  FAILED:", (p.stderr or txt)[-600:])
            continue
        res["name"] = name
        rows.append(res)
        with open(out, "a", encoding="utf-8") as f:
            f.write(json.dumps(res) + "\n")
        print(f"  {res['fps_avg']:6.1f} fps avg  {res['fps_1pct_low']:6.1f} 1% low  cpu {res['cpu_ms_avg']:5.2f} ms"
              f"  gpu {res['gpu_ms_total']:5.2f} ms  draws {res['draw_calls_avg']:.0f}  selftest {res['vs_selftest']}",
              flush=True)
    print()
    print(f"{'configuration':48s} {'avg':>6s} {'1%low':>6s} {'cpu ms':>7s} {'gpu ms':>7s} {'draws':>6s}")
    for r in rows:
        print(f"{r['name']:48s} {r['fps_avg']:6.1f} {r['fps_1pct_low']:6.1f} {r['cpu_ms_avg']:7.2f} "
              f"{r['gpu_ms_total']:7.2f} {r['draw_calls_avg']:6.0f}")


if __name__ == "__main__":
    main(sys.argv[1:])
