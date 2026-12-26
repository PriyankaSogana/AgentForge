# AgentForge — Container-isolated Developer Execution

## What this patch adds
- `code_executor` runs only `python -m pytest`, `python -m compileall`, or
  `python -m unittest` in a Docker container.
- The container has no network, a read-only root filesystem, dropped Linux
  capabilities, `no-new-privileges`, a non-root UID/GID, PID/memory/CPU limits,
  a bounded `/tmp`, and only the authenticated user's workspace bind-mounted.
- The Docker image must be configured by immutable SHA-256 digest.
- Execution is disabled by default and the tool is not registered until the
  operator explicitly enables it and configures a pinned image.
- The tool requires the database-backed `code_execution` permission and is
  included in the Developer Agent specialist allowlist.

## Critical deployment boundary
Docker's daemon is a privileged host service. A container is a meaningful
isolation boundary for development, but ordinary Docker is not a complete
hostile multi-tenant sandbox. For production execution of untrusted code,
run this worker on a dedicated isolated host/VM and consider gVisor, Kata
Containers, or Firecracker. Do not expose the Docker socket to user containers.
The AgentForge API process needs access to the Docker CLI/daemon; treat that
host as privileged infrastructure.

The workspace is mounted read-write so tests can create artifacts. Only that
user's workspace path is mounted; no host project directory, credentials,
database socket, Docker socket, or network is mounted into the container.
The workspace should contain only files intended for that user to execute.

## Build and configure an execution image
Build a Python image in your trusted build environment with the test tooling
your projects need. Do not build it from user-supplied Dockerfiles. Tag it,
then resolve its immutable digest:

```bash
docker build -t agentforge-python-runner:1 .
docker image inspect agentforge-python-runner:1 --format '{{index .RepoDigests 0}}'
```

Use the returned `name@sha256:<64-hex>` value for
`CONTAINER_EXECUTION_IMAGE`. Ensure the image contains Python 3.12, pytest,
and any approved test dependencies. Containers run with `--network none`, so
runtime dependency downloads are intentionally unavailable.

Set the following in backend environment configuration:

```dotenv
CONTAINER_EXECUTION_ENABLED=true
CONTAINER_EXECUTION_IMAGE=your-image-name@sha256:REPLACE_WITH_REAL_DIGEST
CONTAINER_EXECUTION_TIMEOUT_SECONDS=60
CONTAINER_EXECUTION_MEMORY=512m
CONTAINER_EXECUTION_CPUS=1
CONTAINER_EXECUTION_PIDS_LIMIT=64
CONTAINER_EXECUTION_OUTPUT_LIMIT_BYTES=65536
CONTAINER_RUNTIME_BINARY=docker
```

Do not copy the placeholder digest. Use the exact digest from your trusted
image inspection. Keep execution disabled until Docker is installed, the
image exists locally, and isolation has been verified.

## Permission
Grant `code_execution` only to users who are approved to run code. No public
self-grant endpoint is added by this patch. Use the existing administrative
permission-management process.

## Install
Extract this ZIP into `backend/`, preserving paths and allowing replacement
of the listed files. It contains no `.env` or database files.

## Validate
```bash
python -m compileall -q core/security/container_executor.py tools/code_executor
pytest -q tests/test_container_execution_security.py
pytest -q
```

The unit tests validate command restrictions and Docker argument policy. They
do not claim to prove the security of your local Docker daemon or host.
