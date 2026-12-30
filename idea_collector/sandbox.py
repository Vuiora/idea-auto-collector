"""Short-lived, offline Docker deployments of pinned public GitHub revisions."""

from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
import time
from http.client import HTTPSConnection
from uuid import uuid4

IMAGES = {
    "Python": "python:3.12-slim",
    "Node": "node:22-bookworm-slim",
    "Go": "golang:1.24-bookworm",
    "Static": "python:3.12-slim",
}
MAX_BYTES = 24 * 1024 * 1024
TIMEOUT = 90

# Only fixed commands, inside a disposable container. No checkout or extraction
# on the host. Do not evaluate README instructions, npm scripts or Dockerfiles.
_SETUP = """
umask 077
mkdir /tmp/project
cd /tmp/project
tar -xzf - --strip-components=1 --no-same-owner --no-same-permissions || exit 20
export HOME=/tmp PORT=8080 HOST=127.0.0.1
"""
_PY_PROBE = """
python -I - <<'PY'
import http.client, time
for _ in range(20):
    for port in (8080, 8000, 5000, 3000):
        try:
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=0.4)
            conn.request("GET", "/")
            if 200 <= conn.getresponse().status < 300:
                raise SystemExit(0)
        except (OSError, http.client.HTTPException):
            pass
    time.sleep(0.4)
raise SystemExit(22)
PY
"""
_SCRIPTS = {
    "Static": """
found=""
for dir in . dist public docs; do
    if [ -s "$dir/index.html" ]; then
        found="$dir"
        python -I -m http.server 8080 --bind 127.0.0.1 --directory "$dir" &
        break
    fi
done
[ -n "$found" ] || exit 21
"""
    + _PY_PROBE,
    "Python": """
found=""
for file in app.py server.py main.py; do
    if [ -f "$file" ]; then
        found="$file"
        python "$file" &
        break
    fi
done
if [ -z "$found" ]; then
    python - <<'PY'
import unittest
suite = unittest.defaultTestLoader.discover('tests' if __import__('os').path.isdir('tests') else '.')
if not suite.countTestCases():
    raise SystemExit(21)
result = unittest.TextTestRunner().run(suite)
raise SystemExit(10 if result.wasSuccessful() and result.testsRun > len(result.skipped) else 23)
PY
    exit $?
fi
"""
    + _PY_PROBE,
    "Node": """
found=""
for file in server.js app.js index.js server.mjs index.mjs; do
    if [ -f "$file" ]; then
        found="$file"
        node "$file" &
        break
    fi
done
if [ -z "$found" ]; then
    node --test --test-reporter=tap > /tmp/result || exit 23
    grep -Eq '^# pass [1-9]' /tmp/result || exit 21
    exit 10
fi
node -e '
(async()=>{
  for(let i=0;i<20;i++){
    for(const port of [8080,3000,8000,5000]){
      try{
        const r=await fetch("http://127.0.0.1:"+port+"/",{redirect:"manual",signal:AbortSignal.timeout(400)});
        if(r.ok)process.exit(0);
      }catch{}
    }
    await new Promise(r=>setTimeout(r,400));
  }
  process.exit(22);
})();'
""",
    "Go": """
export GOCACHE=/tmp/cache GOPATH=/tmp/go GOPROXY=off GOTOOLCHAIN=local
[ -f go.mod ] || exit 21
go test -count=1 -v ./... > /tmp/result || exit 23
grep -q '^--- PASS:' /tmp/result || exit 21
exit 10
""",
}
_RESULTS = {
    0: ("passed", "首页 HTTP 2xx"),
    10: ("passed", "容器内测试通过"),
    20: ("failed", "解包失败或超过临时空间"),
    21: ("skipped", "未发现支持的入口或可运行测试"),
    22: ("failed", "首页未返回 2xx，请检查入口、端口和离线依赖"),
    23: ("failed", "测试或编译失败，请检查离线依赖"),
}


def _docker(*args, timeout=8, capture=False, **kwargs):
    # Use only a local engine. Never pass credentials into a container.
    return subprocess.run(
        ["docker", *args],
        timeout=timeout,
        stdout=subprocess.PIPE if capture else subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        **kwargs,
    )


def check_engine():
    try:
        context = _docker("context", "inspect", capture=True)
        endpoint = json.loads(context.stdout)[0]["Endpoints"]["docker"]["Host"]
        if os.getenv("DOCKER_HOST") or not endpoint.startswith(
            ("unix:///", "npipe://")
        ):
            return "仅支持本机 Docker 上下文，请取消 DOCKER_HOST 覆盖"
        result = _docker("info", "--format", "{{.OSType}}", capture=True)
        if result.returncode == 0 and result.stdout.strip() == b"linux":
            return ""
    except (
        ValueError,
        KeyError,
        IndexError,
        TypeError,
        OSError,
        subprocess.SubprocessError,
    ):
        pass
    return "请启动本机 Docker 的 Linux 容器引擎"


def _download(row, output, cancel):
    from .github import _validate_name

    _validate_name(row["full_name"])
    if not re.fullmatch("[a-f0-9]{40}", row["sha"]):
        raise RuntimeError("提交编号无效")
    conn = HTTPSConnection("codeload.github.com", timeout=12)
    deadline = time.monotonic() + 45
    try:
        conn.request(
            "GET",
            f"/{row['full_name']}/tar.gz/{row['sha']}",
            headers={"User-Agent": "Idea-Auto-Collector"},
        )
        response = conn.getresponse()
        if response.status != 200:
            raise RuntimeError(f"下载失败，GitHub HTTP {response.status}")
        complete = False
        while not cancel.is_set():
            if time.monotonic() > deadline:
                raise RuntimeError("下载超时")
            chunk = response.read1(65536)
            if not chunk:
                complete = True
                break
            if output.tell() + len(chunk) > MAX_BYTES:
                raise RuntimeError("压缩包超过 24 MiB 限制")
            output.write(chunk)
        if not cancel.is_set() and (
            not output.tell() or not complete or response.length
        ):
            raise RuntimeError("下载不完整")
        output.seek(0)
    finally:
        conn.close()


def deploy(row, cancel):
    if cancel.is_set():
        return "cancelled", "已取消"
    profile = row["profile"]
    name = "collector-" + uuid4().hex
    with tempfile.TemporaryFile() as archive:
        _download(row, archive, cancel)
        if cancel.is_set():
            return "cancelled", "已取消"
        args = [
            "run",
            "--name",
            name,
            "--rm",
            "--init",
            "-i",
            "--pull=missing",
            "--network=none",
            "--read-only",
            "--user=65534:65534",
            "--security-opt=no-new-privileges",
            "--cap-drop=ALL",
            "--memory=768m",
            "--memory-swap=768m",
            "--cpus=1",
            "--pids-limit=96",
            "--tmpfs",
            "/tmp:rw,exec,nosuid,nodev,size=384m,mode=1777",
            "--log-driver=none",
            "--entrypoint=/bin/sh",
            IMAGES[profile],
            "-c",
            "set -e\n" + _SETUP + "set +e\n" + _SCRIPTS[profile],
        ]
        try:
            result = _docker(*args, stdin=archive, timeout=TIMEOUT)
        except (OSError, subprocess.SubprocessError) as exc:
            try:
                _docker("rm", "-f", name)
            except (OSError, subprocess.SubprocessError):
                raise RuntimeError(f"清理失败，请检查容器 {name}") from None
            if isinstance(exc, subprocess.TimeoutExpired):
                raise RuntimeError("部署或验证超时（90 秒）") from None
            raise RuntimeError("无法调用 Docker") from None
        return _RESULTS.get(
            result.returncode,
            ("failed", f"Docker 退出码 {result.returncode}，请检查镜像或资源"),
        )
