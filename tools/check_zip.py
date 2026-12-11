"""Inspect a downloaded zip WITHOUT extracting it: sizes, compression ratio (zip-bomb check),
nested archives, executables/scripts, unsafe paths, encryption, and a summary of file types.
Only if nothing is wrong, --extract copies out the listed file types (nothing is ever run).

usage: py -I tools/check_zip.py <zip> [--list] [--extract <dest folder> obj,mtl,txt]"""
import collections, os, sys, zipfile

BAD = {".exe", ".dll", ".bat", ".cmd", ".com", ".scr", ".ps1", ".vbs", ".js", ".jse", ".msi", ".lnk",
       ".py", ".pyc", ".sh", ".jar", ".hta", ".reg", ".wsf", ".cpl", ".sys", ".so", ".dylib", ".app", ".apk"}
ARCH = {".zip", ".7z", ".rar", ".gz", ".tar", ".bz2", ".xz"}
LIMIT_TOTAL = 200 * 1024 * 1024      # 200 MB uncompressed max
LIMIT_RATIO = 100                    # suspicious compression ratio

path = sys.argv[1]
z = zipfile.ZipFile(path)
infos = z.infolist()
total = sum(i.file_size for i in infos)
comp = sum(i.compress_size for i in infos) or 1
exts = collections.Counter(os.path.splitext(i.filename)[1].lower() for i in infos if not i.is_dir())
problems = []
for i in infos:
    n = i.filename
    e = os.path.splitext(n)[1].lower()
    if n.startswith(("/", "\\")) or ".." in n.replace("\\", "/").split("/") or ":" in n:
        problems.append("unsafe path: " + n)
    if e in BAD:
        problems.append("executable/script: " + n)
    if e in ARCH:
        problems.append("nested archive: " + n)
    if i.compress_size and i.file_size / i.compress_size > LIMIT_RATIO:
        problems.append(f"ratio {i.file_size / i.compress_size:.0f}x: {n}")
    if i.flag_bits & 0x1:
        problems.append("encrypted: " + n)
if total > LIMIT_TOTAL:
    problems.append(f"total uncompressed {total / 1e6:.0f} MB too big")
print(f"{os.path.basename(path)}: {len(infos)} entries, {comp / 1e6:.2f} MB -> {total / 1e6:.2f} MB (x{total / comp:.1f})")
print("  types:", dict(exts.most_common()))
print("  PROBLEMS:" if problems else "  no problems found", *problems[:20], sep="\n    ")
if "--list" in sys.argv:
    for i in infos:
        print("   ", i.filename, i.file_size)
if "--extract" in sys.argv and not problems:
    k = sys.argv.index("--extract")
    dest, allowed = sys.argv[k + 1], tuple("." + x for x in sys.argv[k + 2].split(","))
    n = 0
    for i in infos:
        if i.is_dir() or not i.filename.lower().endswith(allowed):
            continue
        out = os.path.join(dest, *i.filename.replace("\\", "/").split("/"))
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with z.open(i) as src, open(out, "wb") as dst:
            dst.write(src.read())
        n += 1
    print(f"  extracted {n} files of type {allowed} to {dest}")
