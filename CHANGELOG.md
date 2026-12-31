# Changelog

Notable changes to this repository, newest first.

## Unreleased

- Add the proprietary license notice, contributing guide, security policy and this changelog.
- tests: real-Client end-to-end suite (ListModules+modes, oneshot+subtests, monitor, long-running pause/resume/stop, event condition, auth) — found and fixed handshake ListModules missing auth metadata (IVV-046)
- docs/examples/gui: use the Client HalService port 50052 (IVV-063)
- Streaming RPCs send auth metadata; capabilities derived from ModuleInfo.modes; session id captured for Stop/Pause/Resume; bounded_stream used for iterator streams; regenerated protos (IVV-034, IVV-035, IVV-036, IVV-037, IVV-038, IVV-039)

## 2026-12-27

- Standardise README and add getting started guide and system diagram

## 2026-12-23

- Write the company name as SOCCENTRIC
- Switch license from MIT to AGPL-3.0, with a production license option

## 2026-12-04

- ci: build and test in Docker without sudo; basecamp runs make only
- ci: tailor Basecamp pipeline to repo build flow [skip ci]
- build: make 'help' the default target

## 2026-12-03

- Remove .github folder [skip ci]
- Add Basecamp pipeline [skip ci]

## 2026-12-02

- docs: describe the Docker-based default make target
- build: make the Docker build the default make target
- build: ensure Docker image is built before app build

## 2026-12-01

- Initial public release of Acadia-PySDK
