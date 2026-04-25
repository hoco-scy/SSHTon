from __future__ import annotations

import asyncio
import contextlib
import os
import shutil
from collections.abc import Callable
from pathlib import Path

import yaml
from platformdirs import user_runtime_dir
from tenacity import retry, stop_after_attempt, wait_exponential

from sshton.models import AuthMode, TunnelProfile

LogCallback = Callable[[str], None]


class GotunEngine:
    def __init__(self, log_callback: LogCallback | None = None) -> None:
        self._process: asyncio.subprocess.Process | None = None
        self._reader_task: asyncio.Task[None] | None = None
        self._log_callback = log_callback
        self._runtime_dir = Path(user_runtime_dir(appname="SSHTon", appauthor=False))
        self._runtime_dir.mkdir(parents=True, exist_ok=True)

    @property
    def running(self) -> bool:
        return self._process is not None and self._process.returncode is None

    @retry(wait=wait_exponential(multiplier=1, min=1, max=8), stop=stop_after_attempt(3), reraise=True)
    async def start(self, profile: TunnelProfile, password: str | None = None) -> None:
        if self.running:
            raise RuntimeError("gotun sidecar is already running")

        gotun_bin = self._resolve_gotun_bin()
        config_path = self._write_runtime_config(profile, password)

        self._process = await asyncio.create_subprocess_exec(
            gotun_bin,
            "-c",
            str(config_path),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
        )
        self._emit(f"[engine] started gotun pid={self._process.pid}")

        if self._process.stdout is not None:
            self._reader_task = asyncio.create_task(self._read_output(self._process.stdout))

    async def stop(self) -> None:
        if not self.running:
            return

        assert self._process is not None
        self._process.terminate()
        try:
            await asyncio.wait_for(self._process.wait(), timeout=5)
        except TimeoutError:
            self._process.kill()
            await self._process.wait()

        if self._reader_task is not None:
            self._reader_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._reader_task
            self._reader_task = None

        self._emit("[engine] stopped gotun")
        self._process = None

    def _resolve_gotun_bin(self) -> str:
        override = os.getenv("SSHTON_GOTUN_BIN")
        if override:
            return override

        on_path = shutil.which("gotun") or shutil.which("gotun.exe")
        if on_path:
            return on_path

        local_win = Path("bin/gotun.exe")
        local_unix = Path("bin/gotun")
        if local_win.exists():
            return str(local_win)
        if local_unix.exists():
            return str(local_unix)

        raise FileNotFoundError("gotun binary not found. Set SSHTON_GOTUN_BIN or add gotun to PATH")

    def _write_runtime_config(self, profile: TunnelProfile, password: str | None) -> Path:
        payload: dict[str, object] = {
            "ssh": {
                "host": profile.host,
                "port": profile.ssh_port,
                "user": profile.username,
            },
            "forward": {
                "local": f"{profile.local_bind_host}:{profile.local_bind_port}",
                "remote": f"{profile.remote_host}:{profile.remote_port}",
            },
            "options": {
                "auto_reconnect": profile.auto_reconnect,
            },
        }

        if profile.auth_mode == AuthMode.KEY:
            if not profile.key_path:
                raise ValueError("key auth selected but key_path is empty")
            payload["ssh"]["private_key"] = profile.key_path  # type: ignore[index]
        elif password:
            payload["ssh"]["password"] = password  # type: ignore[index]

        config_path = self._runtime_dir / f"gotun-{profile.name}.yaml"
        serialized = yaml.safe_dump(payload, allow_unicode=False, sort_keys=False)
        config_path.write_text(serialized, encoding="utf-8")
        return config_path

    async def _read_output(self, stream: asyncio.StreamReader) -> None:
        while True:
            line = await stream.readline()
            if not line:
                return
            text = line.decode("utf-8", errors="replace").rstrip()
            self._emit(text)

    def _emit(self, message: str) -> None:
        if self._log_callback is None:
            return
        self._log_callback(message)
