"""Launch a packaged window against a temporary board and check its tray lifecycle."""

import argparse
import os
import subprocess
import tempfile
import threading
import time
from pathlib import Path

from idea_collector.app import make_server
from idea_collector.store import Radar


def check(executable: Path):
    loaded = threading.Event()

    class TestBoard(Radar):
        def state(self):
            result = super().state()
            loaded.set()
            return result

    # WebView2 can briefly hold a profile lock after its parent exits on Windows.
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory:
        root = Path(directory)
        control = root / "tray"
        control.mkdir()
        with make_server(TestBoard(root / "board.db", seed=False)) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                child = subprocess.Popen(
                    [str(executable.resolve()), "--port", str(server.server_port),
                     "--tray-control", str(control)],
                    env={**os.environ, "IDEA_COLLECTOR_DATA_DIR": str(root),
                         "WEBVIEW2_USER_DATA_FOLDER": str(root / "WebView2")},
                )
                try:
                    deadline = time.monotonic() + 90
                    while not loaded.wait(0.25):
                        if child.poll() is not None:
                            raise RuntimeError(f"Window exited before loading: {child.returncode}")
                        if time.monotonic() >= deadline:
                            raise TimeoutError("Dashboard JavaScript did not request /api/state")
                    print("Window requested the test board state", flush=True)
                    # Exercise the full intro and the first tray activation after
                    # the handoff. A state request alone can occur before frame one.
                    try:
                        child.wait(timeout=8)
                    except subprocess.TimeoutExpired:
                        pass
                    else:
                        raise RuntimeError(f"Window exited during startup: {child.returncode}")
                    focus = control / "focus"
                    focus.touch()
                    deadline = time.monotonic() + 8
                    while focus.exists():
                        if child.poll() is not None or time.monotonic() >= deadline:
                            raise RuntimeError("Window did not handle the tray focus request")
                        time.sleep(0.1)
                    print("Window handled tray activation after startup", flush=True)
                finally:
                    (control / "focus").unlink(missing_ok=True)
                    control.rmdir()
                    try:
                        child.wait(timeout=30)
                    except subprocess.TimeoutExpired:
                        child.kill()
                        child.wait()
                        raise
                if child.returncode:
                    raise RuntimeError(f"Window exited with {child.returncode}")
            finally:
                server.shutdown()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path)
    check(parser.parse_args().executable)
