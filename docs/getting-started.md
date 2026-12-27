# Getting started with Acadia-PySDK

## Prerequisites

- Python 3.10 or newer and `uv`.
- Docker for `make build`.
- Acadia-HAL next to this repository, only to regenerate bindings.

```bash
make setup
```

## Build

```bash
make build   # sdist and wheel in ./dist
make gen     # regenerate bindings from ../Acadia-HAL/protos
```

## Run

```bash
python examples/01_connect_and_discover.py <client-ip>:50052
make gui
```

## Test

```bash
make test
make lint
make typecheck
```

## Troubleshooting

- The Client's HalService listener defaults to port 50052; the examples in the old README use 50051, which is the Server's gRPC port in the Client config.
