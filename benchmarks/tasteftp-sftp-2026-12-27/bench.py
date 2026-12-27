"""TASTEFTP · FileZilla · WinSCP · Cyberduck 같은 조건 SFTP 전송 측정.

같은 PC → 같은 서버, 같은 합성 파일, 동시 전송 2.
시작 = 전송 명령을 보낸 때(명령줄 프로그램은 프로세스 시작, FileZilla 는 이미 떠 있는 창에 '대기열 처리' 메뉴 명령).
끝 = 모든 대상 파일이 제 크기가 된 때(다운로드는 PC 에서 20 ms, 업로드는 서버에서 50 ms 간격으로 감시).
명령줄 프로그램은 실행 · 접속 시간이 들어가고, FileZilla 는 앱을 켜는 시간이 빠진다.
환경 변수: BENCH_HOST BENCH_USER BENCH_KEY BENCH_HOSTKEY BENCH_REMOTE_SRC BENCH_REMOTE_DST, WinSCP 는 BENCH_PPK.
"""
import ctypes, ctypes.wintypes as wt, hashlib, json, os, re, shutil, sqlite3, subprocess, sys, threading, time

SCRATCH = os.path.dirname(os.path.abspath(__file__))
UP = os.path.join(SCRATCH, "up")
DOWN = os.path.join(SCRATCH, "down")
REMOTE_SRC = os.environ["BENCH_REMOTE_SRC"]
REMOTE_DST = os.environ["BENCH_REMOTE_DST"]
HOST = os.environ["BENCH_HOST"]
USER = os.environ["BENCH_USER"]
HOSTKEY = os.environ["BENCH_HOSTKEY"]
TASTEFTP = os.path.join(SCRATCH, "apps", os.environ.get("BENCH_TASTEFTP", "tasteftp"), "tasteftp.exe")
FILEZILLA = os.path.join(SCRATCH, "apps", "filezilla", "filezilla.exe")
WINSCP = os.path.join(SCRATCH, "apps", "winscp", "WinSCP.com")
DUCK = os.path.join(SCRATCH, "apps", "duck", "PFiles64", "Cyberduck CLI", "duck.exe")
FZ_QUEUE = os.path.join(SCRATCH, "fzconf", "queue.sqlite3")
KEY = os.environ["BENCH_KEY"]
CONNECTIONS = 2
TIMEOUT = int(os.environ.get("BENCH_TIMEOUT", "600"))


def sha_table(name):
    table = {}
    with open(os.path.join(SCRATCH, name), encoding="utf-8") as f:
        for line in f:
            h, n = line.split()
            table[n.lstrip("*")] = h
    return table


BIG_SHA = sha_table("big.sha256")
SMALL_SHA = sha_table("small.sha256")


def dataset(name, limit=None):
    """(상대 경로, 바이트, sha256) 목록. 상대 경로의 폴더는 '' 또는 'small'."""
    if name == "big":
        return [("big.bin", 1073741824, BIG_SHA["big.bin"])]
    names = sorted(SMALL_SHA)[: limit or None]
    return [("small/" + n, 65536, SMALL_SHA[n]) for n in names]


def ssh(cmd, check=True):
    return subprocess.run(["ssh", "-F", "none", "-o", "BatchMode=yes", f"{USER}@{HOST}", cmd], capture_output=True, text=True, check=check).stdout


def prepare(direction):
    if direction == "download":
        shutil.rmtree(DOWN, ignore_errors=True)
        os.makedirs(os.path.join(DOWN, "small"))
    else:
        ssh(f"rm -rf {REMOTE_DST}/small {REMOTE_DST}/big.bin && mkdir -p {REMOTE_DST}/small")


def local_done(files):
    for rel, size, _ in files:
        try:
            if os.stat(os.path.join(DOWN, rel)).st_size != size:
                return False
        except FileNotFoundError:
            return False
    return True


class RemoteWatcher:
    """서버에서 대상 파일 크기를 50 ms 마다 보고, 다 차면 DONE 한 줄을 낸다. 줄이 도착한 때를 이 PC 시계로 잰다."""

    def __init__(self, files):
        spec = json.dumps([[rel, size] for rel, size, _ in files])
        script = (
            "import json,os,sys,time\n"
            f"files=json.loads({spec!r});base={REMOTE_DST!r}\n"
            "print('READY',flush=True)\n"
            "while True:\n"
            "  ok=True\n"
            "  for rel,size in files:\n"
            "    try:\n"
            "      if os.stat(base+'/'+rel).st_size!=size: ok=False;break\n"
            "    except FileNotFoundError: ok=False;break\n"
            "  if ok: print('DONE',flush=True);break\n"
            "  time.sleep(0.05)\n"
        )
        # 1,000개 목록은 Windows 명령줄 길이를 넘으므로 스크립트는 표준 입력으로 보낸다
        self.proc = subprocess.Popen(["ssh", "-F", "none", "-o", "BatchMode=yes", f"{USER}@{HOST}", "python3 -u -"],
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.proc.stdin.write(script)
        self.proc.stdin.close()
        assert self.proc.stdout.readline().strip() == "READY"
        self.done_at = None
        self.thread = threading.Thread(target=self._wait, daemon=True)
        self.thread.start()

    def _wait(self):
        line = self.proc.stdout.readline().strip()
        if line == "DONE":
            self.done_at = time.perf_counter()

    def wait(self, timeout):
        self.thread.join(timeout)
        if self.done_at is None:
            self.proc.kill()
        return self.done_at


def shlex_quote(s):
    return "'" + s.replace("'", "'\"'\"'") + "'"


def wait_local(files, timeout):
    end = time.perf_counter() + timeout
    while time.perf_counter() < end:
        if local_done(files):
            return time.perf_counter()
        time.sleep(0.02)
    return None


def verify(direction, files):
    if direction == "download":
        bad = 0
        for rel, _, digest in files:
            h = hashlib.sha256()
            with open(os.path.join(DOWN, rel), "rb") as f:
                for chunk in iter(lambda: f.read(1 << 20), b""):
                    h.update(chunk)
            bad += h.hexdigest() != digest
        return bad
    lines = "\n".join(f"{digest}  {rel}" for rel, _, digest in files) + "\n"
    out = subprocess.run(["ssh", "-F", "none", "-o", "BatchMode=yes", f"{USER}@{HOST}", f"cd {REMOTE_DST} && sha256sum -c --quiet - 2>&1 | grep -c FAILED || true"],
                         input=lines, capture_output=True, text=True).stdout.strip()
    return int(out or 0)


# ---------- TASTEFTP (명령줄 묶음 전송, 같은 전송 엔진) ----------

def run_tasteftp(direction, files):
    entries = []
    for rel, size, digest in files:
        if direction == "download":
            entries.append({"local": os.path.join(DOWN, rel).replace("\\", "/"), "remote": f"{REMOTE_SRC}/{rel}", "bytes": size, "sha256": digest})
        else:
            entries.append({"local": os.path.join(UP, rel).replace("\\", "/"), "remote": f"{REMOTE_DST}/{rel}", "bytes": size, "sha256": digest})
    manifest = os.path.join(SCRATCH, "manifest.json")
    with open(manifest, "w", encoding="utf-8") as f:
        json.dump({"direction": direction, "files": entries}, f)
    watcher = RemoteWatcher(files) if direction == "upload" else None
    t0 = time.perf_counter()
    proc = subprocess.Popen([TASTEFTP, "cli", "batch", "--config", os.path.join(SCRATCH, "conn.json"), "--manifest", manifest,
                             "--connections", str(CONNECTIONS), "--timeout", "900"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    done = watcher.wait(900) if watcher else wait_local(files, 900)
    out, _ = proc.communicate(timeout=900)
    t_exit = time.perf_counter()
    try:
        result = json.loads(out.strip().splitlines()[-1])
    except Exception:
        result = {"raw": out[-500:]}
    committed = re.search(r'"elapsedSeconds":([0-9.]+)', out)  # 엔진이 마지막 파일까지 안전하게 저장했다고 알린 때(프로그램 실행 시간 제외)
    return {"seconds": (done - t0) if done else None, "engineSeconds": float(committed[1]) if committed else None,
            "exitSeconds": t_exit - t0, "exitCode": proc.returncode, "ok": result.get("ok"),
            "error": result.get("errorCode")}


# ---------- FileZilla (GUI 대기열, 메뉴 명령으로 시작) ----------

user32 = ctypes.WinDLL("user32", use_last_error=True)
EnumWindowsProc = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)


def main_window(pid, timeout=30):
    end = time.time() + timeout
    while time.time() < end:
        found = []

        def cb(hwnd, _):
            p = wt.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
            if p.value == pid and user32.GetMenu(hwnd):
                found.append(hwnd)
            return True

        user32.EnumWindows(EnumWindowsProc(cb), 0)
        if found:
            return found[0]
        time.sleep(0.2)
    raise RuntimeError("FileZilla 창을 찾지 못함")


def menu_id(hwnd, text):
    menu = user32.GetMenu(hwnd)
    buf = ctypes.create_unicode_buffer(256)
    for i in range(user32.GetMenuItemCount(menu)):
        sub = user32.GetSubMenu(menu, i)
        for j in range(user32.GetMenuItemCount(sub)):
            user32.GetMenuStringW(sub, j, buf, 256, 0x400)
            if text in buf.value:
                return user32.GetMenuItemID(sub, j)
    raise RuntimeError("메뉴 없음: " + text)


def safe_path(path):
    return "1 0" + "".join(f" {len(s)} {s}" for s in path.strip("/").split("/"))


def write_fz_queue(direction, files):
    if os.path.exists(FZ_QUEUE):
        os.remove(FZ_QUEUE)
    shutil.copy(os.path.join(SCRATCH, "queue-empty.sqlite3"), FZ_QUEUE)
    db = sqlite3.connect(FZ_QUEUE)
    cur = db.cursor()
    cur.execute("INSERT INTO servers (host, port, user, keyfile, protocol, type, logontype, timezone_offset, max_connections, encoding, bypass_proxy, name)"
                " VALUES (?, 22, ?, ?, 1, 0, 5, 0, 0, 'Auto', 0, 'bench')", (HOST, USER, KEY))
    server = cur.lastrowid
    paths = {}
    for rel, size, _ in files:
        folder, name = (rel.rsplit("/", 1) if "/" in rel else ("", rel))
        base = UP if direction == "upload" else DOWN
        local = os.path.join(base, folder) if folder else base
        local = local.rstrip("\\") + "\\"
        remote = (REMOTE_DST if direction == 'upload' else REMOTE_SRC) + (f"/{folder}" if folder else "")
        if (local, remote) not in paths:
            cur.execute("INSERT INTO local_paths (path) VALUES (?)", (local,))
            lid = cur.lastrowid
            cur.execute("INSERT INTO remote_paths (path) VALUES (?)", (safe_path(remote),))
            paths[(local, remote)] = (lid, cur.lastrowid)
        lid, rid = paths[(local, remote)]
        cur.execute("INSERT INTO files (server, source_file, local_path, remote_path, size, priority, flags) VALUES (?, ?, ?, ?, ?, 2, ?)",
                    (server, name, lid, rid, size, 0x10 if direction == "download" else 0))
    db.commit()
    db.close()


def run_filezilla(direction, files):
    write_fz_queue(direction, files)
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = 7  # SW_SHOWMINNOACTIVE: 최소화, 포커스를 가져가지 않음
    proc = subprocess.Popen([FILEZILLA], startupinfo=si)
    hwnd = main_window(proc.pid)
    try:
        mid = menu_id(hwnd, "대기열 처리")
        time.sleep(3)  # 창 · 대기열 불러오기가 끝나도록
        watcher = RemoteWatcher(files) if direction == "upload" else None
        t0 = time.perf_counter()
        user32.PostMessageW(hwnd, 0x0111, mid, 0)  # WM_COMMAND
        done = watcher.wait(900) if watcher else wait_local(files, 900)
        time.sleep(1)
    finally:
        user32.PostMessageW(hwnd, 0x0010, 0, 0)  # WM_CLOSE — 실패해도 띄운 창은 닫는다
    try:
        proc.wait(30)
    except subprocess.TimeoutExpired:
        return {"seconds": (done - t0) if done else None, "error": "FileZilla 가 닫히지 않음", "pid": proc.pid}
    return {"seconds": (done - t0) if done else None, "error": None if done else "시간 초과"}


# ---------- WinSCP · Cyberduck (명령줄) ----------

def run_commands(commands, direction, files, cwd=None):
    """명령을 함께 띄우고 모든 대상 파일이 제 크기가 될 때까지 잰다."""
    watcher = RemoteWatcher(files) if direction == "upload" else None
    log = open(os.path.join(SCRATCH, "last-output.txt"), "w")
    t0 = time.perf_counter()
    procs = [subprocess.Popen(c, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT) for c in commands]
    done = watcher.wait(TIMEOUT) if watcher else wait_local(files, TIMEOUT)
    codes = [p.wait(120) for p in procs]
    t_exit = time.perf_counter()
    return {"seconds": (done - t0) if done else None, "exitSeconds": t_exit - t0, "exitCode": max(codes), "error": None if done else "시간 초과"}


def run_winscp(direction, files):
    """WinSCP 명령줄은 세션 하나로 전송하므로 작은 파일 묶음은 반씩 나눠 두 개를 함께 띄운다(동시 전송 2)."""
    names = [rel for rel, _, _ in files]
    small = "/" in names[0]
    halves = ["s[0-4]*", "s[5-9]*"] if small else ["big.bin"]
    sub = "small" if small else ""
    commands = []
    for i, mask in enumerate(halves):
        source = "*" if small else mask
        only = f'-filemask="{mask}" ' if small else ""
        prefix = sub + "/" if sub else ""
        if direction == "download":
            line = f'get {only}"{REMOTE_SRC}/{prefix}{source}" "{os.path.join(DOWN, sub, "")}"'
        else:
            line = f'put {only}"{os.path.join(UP, sub, source)}" "{REMOTE_DST}/{prefix}"'
        script = os.path.join(SCRATCH, f"winscp-{i}.txt")
        with open(script, "w", encoding="utf-8") as f:
            f.write("option batch abort\noption confirm off\n"
                    f'open sftp://{USER}@{HOST}/ -hostkey="ssh-ed25519 255 {HOSTKEY.removeprefix("SHA256:")}" -privatekey="{os.environ["BENCH_PPK"]}"\n'
                    f"{line}\nexit\n")
        commands.append([WINSCP, "/ini=nul", f"/script={script}"])
    return run_commands(commands, direction, files)


def run_cyberduck(direction, files):
    small = "/" in files[0][0]
    base = [DUCK, "--username", USER, "--identity", KEY, "--nokeychain", "-y", "--quiet", "--existing", "overwrite", "--parallel", str(CONNECTIONS)]
    if direction == "download":
        remote = f"{REMOTE_SRC}/small/" if small else f"{REMOTE_SRC}/big.bin"
        local = DOWN if small else os.path.join(DOWN, "big.bin")  # 폴더는 이 안에 같은 이름으로 만들어진다
        tail = ["--download", f"sftp://{HOST}{remote}", local]
    else:
        remote = f"{REMOTE_DST}/small/" if small else f"{REMOTE_DST}/big.bin"
        local = os.path.join(UP, "small", "") if small else os.path.join(UP, "big.bin")
        tail = ["--upload", f"sftp://{HOST}{remote}", local]
    return run_commands([base + tail], direction, files)


RUNNERS = {"tasteftp": run_tasteftp, "filezilla": run_filezilla, "winscp": run_winscp, "cyberduck": run_cyberduck}


def idle_times():
    """(쉰 시간, 전체 시간) — 측정 중 이 PC 가 다른 일로 바빴는지 적어 두려고 잰다."""
    i, k, u = wt.FILETIME(), wt.FILETIME(), wt.FILETIME()
    ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(i), ctypes.byref(k), ctypes.byref(u))
    v = lambda f: (f.dwHighDateTime << 32) + f.dwLowDateTime
    return v(i), v(k) + v(u)


def main():
    app, direction, name = sys.argv[1:4]
    limit = int(sys.argv[4]) if len(sys.argv) > 4 else None
    files = dataset(name, limit)
    prepare(direction)
    i0, a0 = idle_times()
    res = RUNNERS[app](direction, files)
    i1, a1 = idle_times()
    res["pcBusyPercent"] = round(100 * (1 - (i1 - i0) / (a1 - a0)))
    res.update(label=os.environ.get("BENCH_LABEL", "smoke"), app=app, direction=direction, dataset=name, files=len(files), bytes=sum(s for _, s, _ in files),
               mismatches=verify(direction, files) if res.get("seconds") else None, at=time.strftime("%Y-%m-%d %H:%M:%S"))
    if res.get("seconds"):
        res["MiBps"] = round(res["bytes"] / 1048576 / res["seconds"], 1)
    print(json.dumps(res, ensure_ascii=False))
    with open(os.path.join(SCRATCH, "results.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(res, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
