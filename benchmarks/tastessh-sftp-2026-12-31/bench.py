"""TASTESSH · OpenSSH(· PuTTY) 같은 조건 SFTP 전송 측정.

같은 PC → 같은 LAN 서버, 같은 합성 파일, 모두 명령줄 도구.
시작 = 프로세스를 띄운 때, 끝 = 프로세스가 끝난 때(접속 · 전송 · 마무리 포함). 모든 도구가 같은 기준이다.
회차마다 대상 폴더를 비우고, 끝난 뒤(시간 밖에서) SHA-256 으로 대조한다.

사용: python bench.py setup | run <측정 횟수> | summary
환경 변수: BENCH_DIR(작업 폴더) BENCH_REMOTE(서버 시험 폴더) BENCH_HOST BENCH_USER BENCH_KEY, 선택 BENCH_PSFTP · BENCH_PPK
"""
import ctypes, hashlib, json, os, shutil, statistics, subprocess, sys, time

DIR, REMOTE = os.path.abspath(os.environ["BENCH_DIR"]), os.environ["BENCH_REMOTE"]
# Git Bash 가 윈도 경로로 바꾼 값이면 서버에서 엉뚱한 폴더를 지울 수 있다(MSYS2_ENV_CONV_EXCL=BENCH_REMOTE 로 막는다)
assert REMOTE.startswith("/") and " " not in REMOTE, REMOTE
HOST, USER, KEY = os.environ["BENCH_HOST"], os.environ["BENCH_USER"], os.environ["BENCH_KEY"]
CLI = r"C:\Program Files\tastedev\ssh\tastessh-cli.exe"
SSH_DIR = r"C:\Program Files\OpenSSH"
PSFTP, PPK = os.environ.get("BENCH_PSFTP"), os.environ.get("BENCH_PPK")
VAULT = os.path.join(DIR, "vault", "vault.json")
SRC, DOWN = os.path.join(DIR, "src"), os.path.join(DIR, "down")
RESULTS = os.path.join(DIR, "results.jsonl")
BYTES = {"big": 1 << 30, "small": 1000 * 65536}
APPS = ["tastessh", "openssh"] + (["putty"] if PSFTP else [])


def ssh(command, stdin=None):
    out = subprocess.run([SSH_DIR + r"\ssh.exe", "-F", "none", "-i", KEY, "-o", "BatchMode=yes", f"{USER}@{HOST}", command],
                         input=stdin, capture_output=True, text=True, encoding="utf-8")
    if out.returncode:
        raise RuntimeError(out.stderr)
    return out.stdout


def sha(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def digests(root, name):
    if name == "big":
        return {"big.bin": sha(os.path.join(root, "big.bin"))}
    base = os.path.join(root, "small")
    return {f"small/{n}": sha(os.path.join(base, n)) for n in sorted(os.listdir(base))}


def setup():
    os.makedirs(os.path.join(SRC, "small"), exist_ok=True)
    os.makedirs(os.path.dirname(VAULT), exist_ok=True)
    with open(os.path.join(SRC, "big.bin"), "wb") as f:
        for _ in range(1024):
            f.write(os.urandom(1 << 20))
    for i in range(1000):
        with open(os.path.join(SRC, "small", f"s{i:03}.bin"), "wb") as f:
            f.write(os.urandom(65536))
    table = {**digests(SRC, "big"), **digests(SRC, "small")}
    with open(os.path.join(DIR, "sha256.json"), "w") as f:
        json.dump(table, f)
    ssh(f"mkdir -p {REMOTE}/src {REMOTE}/dst")
    subprocess.run([SSH_DIR + r"\scp.exe", "-F", "none", "-q", "-r", "-i", KEY, os.path.join(SRC, "big.bin"), os.path.join(SRC, "small"),
                    f"{USER}@{HOST}:{REMOTE}/src/"], check=True)
    subprocess.run([CLI, "--data-file", VAULT, "host-add", "bench", HOST, "--username", USER], check=True)
    vault_key()
    subprocess.run([CLI, "--data-file", VAULT, "sftp", "bench", "--accept-new-host-key", "list", REMOTE], check=True, timeout=60)


def vault_key():
    """저장된 자격 증명으로 접속한다(--auth key 는 암호를 콘솔에서 물어 자동으로 못 돌린다).
    사용자 키를 복사하지 않도록 임시 키로 만든 자격 증명의 경로만 BENCH_KEY 로 바꾼다."""
    subprocess.run([CLI, "--data-file", VAULT, "identity-generate-key", "bench-key", "--unencrypted"], check=True, capture_output=True, timeout=60)
    subprocess.run([CLI, "--data-file", VAULT, "host-auth", "bench", "identity", "--identity", "bench-key"], check=True, capture_output=True, timeout=60)
    with open(VAULT, encoding="utf-8") as f:
        vault = json.load(f)
    vault["identities"][0]["kind"]["PrivateKey"]["path"] = KEY
    vault["identities"][0]["key"]["managed"] = False
    with open(VAULT, "w", encoding="utf-8") as f:
        json.dump(vault, f)


def command(app, direction, name):
    leaf = "big.bin" if name == "big" else "small"
    if direction == "download":
        source, target = f"{REMOTE}/src/{leaf}", os.path.join(DOWN, leaf)
    else:
        source, target = os.path.join(SRC, leaf), f"{REMOTE}/dst/{leaf}"
    verb, folder = ("get" if direction == "download" else "put"), name == "small"
    if app == "tastessh":
        return [CLI, "--data-file", VAULT, "sftp", "bench", verb, *(["-r"] if folder else []), source, target], None
    # sftp · psftp 는 배치 명령을 표준 입력으로 받는다. 대상이 없으면 이 이름으로 새로 만든다
    if app == "openssh":
        line = f'{verb} {"-r " if folder else ""}"{source}" "{target}"'.replace("\\", "/")
        return [SSH_DIR + r"\sftp.exe", "-F", "none", "-i", KEY, "-b", "-", f"{USER}@{HOST}"], line + "\n"
    line = f'{verb} {"-r " if folder else ""}"{source}" "{target}"'
    return [PSFTP, "-batch", "-i", PPK, "-b", os.path.join(DIR, "psftp.txt"), f"{USER}@{HOST}"], line + "\nquit\n"


def cpu_times():
    idle, kernel, user = ctypes.c_uint64(), ctypes.c_uint64(), ctypes.c_uint64()
    ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user))
    return idle.value, kernel.value + user.value  # kernel 은 idle 을 포함한다


def cpu_since(before):
    idle, total = (b - a for a, b in zip(before, cpu_times()))
    return round(100 * (1 - idle / total), 1)


def wait_quiet(limit=40, need=3, step=3):
    """다른 작업이 CPU 를 쓰는 동안에는 재지 않는다. 모든 도구에 같은 기준이다."""
    quiet = 0
    while quiet < need:
        before = cpu_times()
        time.sleep(step)
        quiet = quiet + 1 if cpu_since(before) < limit else 0


def once(app, direction, name, label):
    if direction == "download":
        shutil.rmtree(DOWN, ignore_errors=True)
        os.makedirs(DOWN)
    else:
        ssh(f"rm -rf {REMOTE}/dst && mkdir -p {REMOTE}/dst && sync -f {REMOTE}")
    args, script = command(app, direction, name)
    if app == "putty":
        with open(os.path.join(DIR, "psftp.txt"), "w") as f:
            f.write(script)
        script = None
    if label != "smoke":
        wait_quiet()
    before = cpu_times()
    start = time.perf_counter()
    done = subprocess.run(args, input=script, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
    seconds = time.perf_counter() - start
    cpu = cpu_since(before)
    with open(os.path.join(DIR, "sha256.json")) as f:
        want = {k: v for k, v in json.load(f).items() if k.startswith(name)}
    if direction == "download":
        try:
            got = digests(DOWN, name)
        except FileNotFoundError:
            got = {}
    else:
        listed = ssh(f"cd {REMOTE}/dst && find . -type f -print0 | xargs -0 -r sha256sum").splitlines()
        got = {line[66:].removeprefix("./"): line[:64] for line in listed}
    row = {"label": label, "app": app, "direction": direction, "dataset": name, "seconds": round(seconds, 3), "exitCode": done.returncode,
           "ok": done.returncode == 0 and got == want, "MiBps": round(BYTES[name] / 1048576 / seconds, 1), "pcCpu": cpu, "at": time.strftime("%Y-%m-%d %H:%M:%S")}
    if not row["ok"]:
        row["error"] = done.stderr[-400:]
    print(json.dumps(row, ensure_ascii=False), flush=True)
    with open(RESULTS, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def run(count):
    for name in ("big", "small"):
        for direction in ("download", "upload"):
            for app in APPS:
                once(app, direction, name, "warmup")
            for i in range(count):
                shift = i % len(APPS)
                for app in APPS[shift:] + APPS[:shift]:
                    once(app, direction, name, "measure")


def summary():
    with open(RESULTS, encoding="utf-8") as f:
        rows = [r for r in map(json.loads, f) if r["label"] == "measure"]
    print("| 방향 | 파일 | 도구 | 중앙값(초) | 범위(초) | MiB/s | 성공 |\n| --- | --- | --- | ---: | ---: | ---: | ---: |")
    for key in dict.fromkeys((r["direction"], r["dataset"], r["app"]) for r in rows):
        group = [r for r in rows if (r["direction"], r["dataset"], r["app"]) == key]
        s = [r["seconds"] for r in group]
        mid = statistics.median(s)
        print(f"| {key[0]} | {key[1]} | {key[2]} | {mid:.2f} | {min(s):.2f}~{max(s):.2f} | {BYTES[key[1]] / 1048576 / mid:.1f} | {sum(r['ok'] for r in group)}/{len(group)} |")


if __name__ == "__main__":
    {"setup": setup, "key": vault_key, "run": lambda: run(int(sys.argv[2])), "summary": summary,
     "once": lambda: once(*sys.argv[2:5], "smoke")}[sys.argv[1]]()
