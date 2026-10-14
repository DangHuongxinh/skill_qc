"""Shared helpers for android-parallel-test-runner scripts (Python 3.9+, stdlib only)."""
import fcntl
import json
import os
import re
import subprocess
import sys

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS = ("Passed", "Failed", "Pending", "N/A")


def die(msg, code=1):
    print(msg, file=sys.stderr)
    sys.exit(code)


def load_json(path, default=None):
    if not os.path.exists(path):
        if default is not None:
            return default
        die("Không thấy file: " + path)
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_json(path, data):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def append_jsonl(path, obj):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.write(json.dumps(obj, ensure_ascii=False) + "\n")
        fcntl.flock(f, fcntl.LOCK_UN)


def read_jsonl(path):
    out = []
    if not os.path.exists(path):
        return out
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    out.append(json.loads(line))
                except ValueError:
                    pass
    return out


def all_results(run_dir):
    """Every result line of the run, all devices, in file order."""
    d = os.path.join(run_dir, "results")
    out = []
    if os.path.isdir(d):
        for name in sorted(os.listdir(d)):
            if name.endswith(".jsonl"):
                out.extend(read_jsonl(os.path.join(d, name)))
    return out


def adb(serial, *args, timeout=60, check=False):
    cmd = ["adb"] + (["-s", serial] if serial else []) + list(args)
    p = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, timeout=timeout)
    out = p.stdout.decode("utf-8", "replace")
    if check and p.returncode != 0:
        die("adb lỗi: %s\n%s" % (" ".join(cmd), p.stderr.decode("utf-8", "replace")))
    return out


def sh(serial, command, timeout=60):
    return adb(serial, "shell", command, timeout=timeout).replace("\r", "")


# ---------- environment mapping ----------
def env_versions(env_name):
    """'Android 9/11/12/13' -> [9, 11, 12, 13]; 'Android 14/15' -> [14, 15]."""
    return [int(x) for x in re.findall(r"\d+", env_name or "")]


def pick_env(android_major, env_names):
    """Choose the environment column for a device: exact version first, then nearest."""
    best, best_d = None, None
    for e in env_names:
        vs = env_versions(e)
        if not vs:
            continue
        d = min(abs(v - android_major) for v in vs)
        if best_d is None or d < best_d:
            best, best_d = e, d
    return best


def norm(s):
    return re.sub(r"\s+", " ", str(s or "")).strip()
