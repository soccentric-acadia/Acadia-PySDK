"""IVV-046: end-to-end tests against a REAL Acadia-Client binary.

These tests start the real ``acadia-client`` process (the C++ daemon) with a
temporary configuration that enables its inbound ``HalService`` on a free
loopback port, then drive it with this SDK. They prove the wire contract
between the two sides (ListModules/modes, RunSingleShot + subtests, streaming
modes, pause/resume/stop, auth) without a device.

The tests are skipped when no Client binary is available. Resolution:

- ``ACADIA_CLIENT_BIN`` — path to an ``acadia-client`` executable.
- ``../Acadia-Client/build/cross/bin/acadia-client`` (default workspace layout).
  When that binary is aarch64 and ``docker`` is available it is run through
  the ``acadia-client`` Docker image with ``--platform linux/arm64
  --network host`` (QEMU user emulation).

Environment:
- ``ACADIA_E2E_DOCKER``   — override the docker image name (default ``acadia-client``).
- ``ACADIA_E2E_FORCE_SKIP`` — set to 1 to skip unconditionally (CI without docker).
"""
from __future__ import annotations

import os
import shutil
import socket
import struct
import subprocess
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

import acadia_sdk
from acadia_sdk import exceptions

_PYSDK_ROOT = Path(__file__).resolve().parent.parent
_ACADIA_ROOT = _PYSDK_ROOT.parent
_DEFAULT_BIN = _ACADIA_ROOT / "Acadia-Client" / "build" / "cross" / "bin" / "acadia-client"
_MODULES_YAML = _ACADIA_ROOT / "Acadia-HAL" / "protos" / "registry" / "modules.yaml"

_TOKEN = "e2e-hal-service-token"


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _is_aarch64(path: Path) -> bool:
    try:
        with path.open("rb") as fh:
            header = fh.read(20)
    except OSError:
        return False
    if len(header) < 20 or header[:4] != b"\x7fELF":
        return False
    e_machine = struct.unpack("<H", header[18:20])[0]
    return e_machine == 183  # EM_AARCH64


def _client_binary() -> Path | None:
    env = os.environ.get("ACADIA_CLIENT_BIN")
    path = Path(env) if env else _DEFAULT_BIN
    return path if path.is_file() and os.access(path, os.X_OK) else None


def _wait_port(port: int, timeout: float = 20.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(0.3)
            if s.connect_ex(("127.0.0.1", port)) == 0:
                return True
        time.sleep(0.2)
    return False


class _RealClient:
    def __init__(self, binary: Path, workdir: Path, port: int, proc: subprocess.Popen[bytes],
                 logs: Path) -> None:
        self.binary = binary
        self.workdir = workdir
        self.port = port
        self.proc = proc
        self.logs = logs

    @property
    def address(self) -> str:
        return f"127.0.0.1:{self.port}"

    def stop(self) -> None:
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=5)


def _start_real_client(tmp_path: Path) -> _RealClient:
    binary = _client_binary()
    if binary is None:
        pytest.skip("no acadia-client binary (set ACADIA_CLIENT_BIN) — IVV-046 e2e skipped")
    if not _MODULES_YAML.is_file():
        pytest.skip(f"modules.yaml not found at {_MODULES_YAML} — e2e skipped")

    use_docker = _is_aarch64(binary)
    if use_docker and shutil.which("docker") is None:
        pytest.skip("aarch64 client binary requires docker/QEMU — e2e skipped")

    # Paths inside the config: /e2e/... when the daemon runs in a container
    # (tmp_path is mounted at /e2e, the workspace root at /workspace), plain
    # host paths otherwise.
    base = Path("/e2e") if use_docker else tmp_path
    modules_yaml = Path("/workspace/Acadia-HAL/protos/registry/modules.yaml") if use_docker \
        else _MODULES_YAML

    port = _free_port()
    (tmp_path / "spool").mkdir()
    conf = tmp_path / "client.conf"
    conf.write_text(
        "\n".join(
            [
                'server_address = "127.0.0.1"',
                f"server_port = {_free_port()}",  # no Server in this test — stream retries
                "insecure = true",
                'hal_service_bind = "127.0.0.1"',
                f"hal_service_port = {port}",
                f'hal_service_auth_token = "{_TOKEN}"',
                f'spool_path = "{base / "spool" / "spool.db"}"',
                f'client_id_path = "{base / "client_id"}"',
                f'modules_yaml_path = "{modules_yaml}"',
                f'diag_socket_path = "{base / "diag.sock"}"',
                "",
            ]
        ),
        encoding="utf-8",
    )

    logs = tmp_path / "client.log"
    log_fh = logs.open("wb")
    if use_docker:
        image = os.environ.get("ACADIA_E2E_DOCKER", "acadia-client")
        container_conf = f"/e2e/{conf.name}"
        try:
            bin_rel = binary.relative_to(_ACADIA_ROOT)
            container_bin = f"/workspace/{bin_rel}"
        except ValueError:
            container_bin = str(binary)
        cmd = [
            "docker", "run", "--rm", "--platform", "linux/arm64", "--network", "host",
            "-v", f"{_ACADIA_ROOT}:/workspace:ro",
            "-v", f"{tmp_path}:/e2e",
            image,
            "bash", "-c",
            f"{container_bin} --config {container_conf}",
        ]
        proc = subprocess.Popen(cmd, stdout=log_fh, stderr=subprocess.STDOUT)
    else:
        proc = subprocess.Popen(
            [str(binary), "--config", str(conf)], stdout=log_fh, stderr=subprocess.STDOUT
        )

    client = _RealClient(binary, tmp_path, port, proc, logs)
    if not _wait_port(port, timeout=25.0):
        client.stop()
        log_fh.close()
        tail = logs.read_text(errors="replace")[-2000:]
        pytest.fail(f"acadia-client HalService did not start on port {port}:\n{tail}")
    return client


@pytest.fixture(scope="module")
def real_client(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_RealClient]:
    if os.environ.get("ACADIA_E2E_FORCE_SKIP") == "1":
        pytest.skip("ACADIA_E2E_FORCE_SKIP=1")
    tmp = tmp_path_factory.mktemp("real-client-e2e")
    client = _start_real_client(tmp)
    try:
        yield client
    finally:
        client.stop()


# ---------------------------------------------------------------------------
# Discovery + capability
# ---------------------------------------------------------------------------


def test_listmodules_reports_all_modules_and_modes(real_client: _RealClient) -> None:
    with acadia_sdk.connect(real_client.address, token=_TOKEN, timeout=10) as dev:
        peripherals = dev.peripherals()
        # The real image registry has 54 modules (HAL modules.yaml).
        assert len(peripherals) >= 40, f"expected the HAL module set, got {len(peripherals)}"
        assert "cpu" in peripherals
        cpu = dev.peripheral("cpu")
        # IVV-005: modes are advertised from modules.yaml.
        assert "SINGLE_SHOT" in cpu.info.modes
        assert "LONG_TERM" in cpu.info.modes
        # Capabilities derive from the advertised modes (IVV-035).
        caps = cpu.capabilities()
        assert "oneshot" in caps
        assert "long_running" in caps


def test_auth_required_when_token_configured(real_client: _RealClient) -> None:
    # Wrong token → UNAUTHENTICATED translated to ConnectionError.
    with pytest.raises(exceptions.ConnectionError):
        acadia_sdk.connect(real_client.address, token="wrong-token", timeout=10)


# ---------------------------------------------------------------------------
# Single shot + subtests (IVV-012)
# ---------------------------------------------------------------------------


def test_run_oneshot_returns_aggregate_and_subtests(real_client: _RealClient) -> None:
    with acadia_sdk.connect(real_client.address, token=_TOKEN, timeout=10) as dev:
        cpu = dev.peripheral("cpu")
        result = cpu.run_oneshot(tests=[], timeout=60)
        # The real HAL self-test of the CPU module returns a TestResult with
        # per-test subtests; the aggregate status is one of the valid verdicts.
        assert result is not None
        # Subtests carry the per-test outcomes (IVV-012).
        assert len(result.subtests) > 1, "expected per-test subtests from the real client"


# ---------------------------------------------------------------------------
# Streaming modes
# ---------------------------------------------------------------------------


def test_monitor_stream(real_client: _RealClient) -> None:
    with acadia_sdk.connect(real_client.address, token=_TOKEN, timeout=10) as dev:
        cpu = dev.peripheral("cpu")
        samples: list[Any] = []
        gen = cpu.monitor(period_ms=300, duration_s=1.0)
        for sample in gen:
            samples.append(sample)
            if len(samples) >= 3:
                break
        gen.close()
        assert len(samples) >= 1, "monitor produced no samples"


def test_long_running_pause_resume_stop(real_client: _RealClient) -> None:
    with acadia_sdk.connect(real_client.address, token=_TOKEN, timeout=10) as dev:
        cpu = dev.peripheral("cpu")
        session = cpu.start_long_running(interval_ms=300, duration_s=10)
        first = cpu.query_long_running(timeout=15)
        assert first is not None
        assert cpu.pause() is True
        assert cpu.resume() is True
        cpu.stop_long_running()
        assert session is not None


def test_event_based_fires_on_condition(real_client: _RealClient) -> None:
    with acadia_sdk.connect(real_client.address, token=_TOKEN, timeout=10) as dev:
        cpu = dev.peripheral("cpu")
        # First learn which tests fail on this host (QEMU/container may fail
        # performance tests). Fire on a failing test with expected_pass=False.
        baseline = cpu.run_oneshot(tests=[], timeout=60)
        failing = [s.name for s in baseline.subtests if s.output.status.name != "TEST_STATUS_PASS"]
        if not failing:
            pytest.skip("no failing CPU test on this host — event condition cannot be exercised")
        gen = cpu.arm_event(test_name=failing[0], expected_pass=False, poll_interval_ms=200)
        event = next(gen)
        gen.close()
        assert event is not None
        assert event.name == failing[0]
