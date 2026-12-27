# Acadia-PySDK

## Overview

Acadia-PySDK is a typed Python client (3.10+) for the Acadia HAL gRPC service. Test benches and scripts use it to discover a device's peripherals and run hardware tests.

## How it fits

![How Acadia-PySDK fits in](docs/diagrams/system.drawio.svg)

It connects over gRPC to the HalService that Acadia-Client hosts, and generates its bindings from the protos in Acadia-HAL.

## Getting started

See [Getting started](docs/getting-started.md).

More detail: [overview](docs/overview.md).

## License

Dual licensed: AGPL-3.0-only (see [LICENSE](LICENSE)), or a production license for closed-source products (contact info@soccentric.com). Third-party code keeps its own license.
