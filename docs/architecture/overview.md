# Architecture overview

refresh-engine separates **what** is kept in sync, which is owned by the application,
from **how** it is kept in sync, which is owned by the engine.

![Architecture](../assets/diagrams/architecture-light.png#only-light)
![Architecture](../assets/diagrams/architecture-dark.png#only-dark)

## Responsibilities

The application provides:

- a **source** that discovers resources and reads their snapshots;
- an **operation** that applies refreshes and deletions to the destination;
- optionally, a **state store** for durable state, a **fingerprint strategy**, and
  **event handlers**.

The engine provides:

- **triggers**: direct calls and an interval scheduler;
- **overlap coordination**, which runs one refresh at a time and applies the overlap
  policy to concurrent requests;
- the **refresh pipeline**, which observes resources, detects changes, plans
  operations, and executes them with bounded concurrency, retries, and timeouts;
- **state management**, which commits the state of successful resources atomically;
- **lifecycle events**, delivered to handlers off the refresh path.

## Design principles

**Domain-neutral core.** The engine knows nothing about what a resource is. The
source and operation carry all domain knowledge, so the same engine refreshes
documents, configuration, files, plugin registries, or search indexes.

**Deletion and retry rules.** Only a complete discovery can schedule a deletion.
A failed operation does not mark the resource as refreshed. Best-effort mode skips
the dependents of a failed operation, while unrelated work can continue. Fail-fast
mode stops starting new work. Failed resources remain eligible for a later refresh.

**Skip unnecessary reads and writes.** The engine still lists the resources.
Reliable cheap indicators avoid reading unchanged snapshots, and incremental
mode uses fingerprints to avoid rerunning operations on unchanged resources.

**Results, not exceptions.** Operational failures, such as an unavailable source, a
broken snapshot, or a rejected write, are reported in the result with their phase,
resource, and exception type. Exceptions are reserved for programming errors such as
invalid arguments.

**Explicit ownership of concurrency.** Every background task has an owner and a
shutdown path. Engines and schedulers are asynchronous context managers, cancellation
propagates cooperatively, and shutdown either waits for running work or cancels it
deliberately. To close an engine from its refresh operation or stop a scheduler
from its callback, use `ShutdownOptions(wait=False)` to avoid waiting on your
own work. A source or operation that directly awaits a refresh on its own engine
gets an error instead of deadlocking. When queued requests coalesce, the engine
uses the first request's execution context.

**A small dependency footprint.** The engine relies on the standard library, plus
[tenacity](https://tenacity.readthedocs.io) for retries and
[structlog](https://www.structlog.org) for structured logging.

## Guarantees

1. A discovery failure fails the refresh before any change is detected; it is never
   treated as an empty source.
2. Deletions are inferred only from a complete discovery.
3. Only a successful operation advances a resource's last successful refresh time.
   The store can still record observation metadata or mark unchanged work for a
   retry. Fail-fast errors prevent state commits; they cannot undo writes already
   made by operations.
4. Every refresh commits at most one state transaction.
5. Fingerprints are deterministic and type-sensitive.
6. Operations run after the operations of everything they depend on, and at most
   `max_concurrency` operations run at once.
7. When events are enabled, each refresh has one terminal event. Delivery depends
   on the publisher; handler failures in the default publisher do not fail a refresh.
8. Every background task is owned and stopped deterministically.

The project validates these guarantees with unit, integration, and property-based
tests.

See [Lifecycle](lifecycle.md) for the phases of a single refresh.
