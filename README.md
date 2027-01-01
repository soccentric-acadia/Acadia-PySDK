# Acadia-PySDK

Python SDK for running Acadia hardware tests over gRPC.

Acadia-PySDK provides the package `acadia-sdk`, imported as `acadia_sdk`. It runs on a laptop, test bench or other machine and calls the `HalService` endpoint of Acadia-Client on the device (Raspberry Pi 5 and Compute Module 5). Use it for test scripts that do not need Acadia-Server.

## Features

- Connect to a device and list its peripherals
- Single tests, monitoring streams, event-triggered runs and long-running sessions
- Pause and resume of a running test
- Typed configuration and result classes for 54 hardware modules, generated from the Acadia-HAL protobuf files
- Exceptions for connection, configuration, timeout and test errors; a failed test is a normal result, not an exception
- Type hints throughout, checked with `mypy --strict`
- Optional TLS and bearer token
- Example runner with a PySide6 window, which can use a built-in fake device

## Status

- Tested by the repository: the API against an in-process fake `HalService`. No board is needed.
- `make e2e` runs the SDK against a real Acadia-Client binary. Those tests are skipped when the binary is not available.
- Not recorded: any test result against Raspberry Pi 5 and Compute Module 5 hardware.
- Acadia-Client returns one result with a `subtests` list. The fake device returns a `results` list, and the scripts in `examples/` read `results`, so those that print results need a change to run against a real client.
- There is no command-line tool. The package is not recorded as published on PyPI; install it from this repository.

## Quick start

You need:

- Python 3.10 or later
- [uv](https://docs.astral.sh/uv/) and Make for development, or only pip to use the SDK
- A device that runs Acadia-Client, reachable from your machine

```bash
git clone https://github.com/soccentric-acadia/Acadia-PySDK.git
cd Acadia-PySDK
make setup                # development environment in .venv
```

To install the SDK in your own environment instead:

```bash
pip install .
```

Then list the peripherals of a device (open the tunnel shown under Usage first):

```bash
.venv/bin/python examples/01_connect_and_discover.py 127.0.0.1:50052
```

## Usage

Acadia-Client listens on loopback by default, so this example uses an SSH tunnel:

```bash
ssh -L 50052:127.0.0.1:50052 <user>@<board-ip>
```

To connect over the network instead, set `hal_service_bind` and your own `hal_service_auth_token` on the client, and pass the same value as `token=`. Without TLS the token is sent unencrypted.

```python
import acadia_sdk

with acadia_sdk.connect("127.0.0.1:50052") as dev:
    print(dev.peripherals())
    result = dev.peripheral("imu").run_oneshot()
    for test in result.subtests:
        print(test.name, test.output.status.name)
        for key, value in test.output.metrics.items():
            print(" ", key, acadia_sdk.metric_value(value))
```

| Call | Purpose |
|---|---|
| `connect(address, timeout=5.0, tls=False, token=None)` | Open a connection and return a `Device`; the address must include the port |
| `dev.peripherals()`, `dev.module_info(id)` | List module ids, or read one entry |
| `dev.peripheral(id)` | Return a `Peripheral` |
| `run_oneshot()`, `self_test()` | Run once and return the result |
| `monitor(period_ms, duration_s)` | Yield results at an interval |
| `arm_event(...)` | Yield results when a condition is met |
| `start_long_running()`, `query_long_running()`, `stop_long_running()` | Control a background session |
| `pause()`, `resume()` | Pause or resume the running test |
| `metric_value(value)` | Convert a metric to a Python value |

The test calls are methods of `Peripheral`. A device runs one test at a time per connection. All SDK exceptions derive from `acadia_sdk.IVVError`. `connect()` takes `tls=True` for an encrypted connection.

## Commands

| Command | Purpose |
|---|---|
| `make setup` | Create `.venv` with uv and install the SDK in editable mode with development tools |
| `make test` | Run pytest with coverage |
| `make lint`, `make typecheck` | Run ruff, or `mypy --strict` |
| `make check` | Run lint, type check and tests |
| `make e2e` | Test against a real Acadia-Client binary; needs `../Acadia-Client` built and Docker |
| `make gui` | Start the example runner |
| `make build` | Build the sdist and wheel in Docker, into `dist` |
| `make gen` | Regenerate the bindings from `../Acadia-HAL/protos` |
| `make gen-check` | Fail if the committed bindings are out of date |
| `make docker-test` | Run the tests in a container, without Python on the host |
| `make clean`, `make distclean` | Remove build output, or the virtual environment as well |
| `make help` | List all targets |

`make gen` and `make gen-check` need Acadia-HAL checked out next to this repository.

## Testing

```bash
make check
```

The tests start a fake `HalService` on a local port and cover connection, discovery, each run mode and type conversion. They do not show that a module works on hardware. Set `ACADIA_CLIENT_BIN` to choose the client binary for `make e2e`.

## Repository layout

| Path | Contents |
|---|---|
| `src/acadia_sdk/` | The SDK; `_proto/` and `types/` are generated, do not edit them |
| `examples/` | Seven scripts, from discovery to a small application |
| `tests/` | Tests and the fake `HalService` |
| `tools/` | Binding generators |
| `gui/` | PySide6 example runner |
| `docker/` | Build image |
| `pyproject.toml` | Package metadata and dependencies |
| `docs/` | Guides and the system diagram |
| `bootstrap.sh` | Runs the CI stages (`make ci`) |

## How it fits

![How Acadia-PySDK fits in](docs/diagrams/system.drawio.svg)

It connects over gRPC to the HalService that Acadia-Client hosts, and generates its bindings from the protos in Acadia-HAL.

## Documentation

- [Getting started](docs/getting-started.md)
- [Overview](docs/overview.md)
- [Examples](examples/README.md)
- [Example runner](gui/README.md)
- [Changelog](CHANGELOG.md)

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Report security problems as described in [SECURITY.md](SECURITY.md), not in a public issue.

## License

Dual licensed: AGPL-3.0-only ([LICENSE](LICENSE)) or a [proprietary license](LICENSE-PROPRIETARY.md). Third-party code keeps its own license.
