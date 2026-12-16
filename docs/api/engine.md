# Engine

<!-- api: refresh_engine.RefreshEngine -->

## `RefreshEngine` {#refresh_engine.RefreshEngine}

*class* · `refresh_engine.RefreshEngine`

```python
class RefreshEngine:
    def __init__(self, config: RefreshEngineConfig, /) -> None: ...
```

Detect changes in a population of resources and refresh what changed.

Every refresh loads the previous state, discovers resources, observes them
(reading a snapshot and fingerprinting it, or reusing the previous state when a
reliable cheap indicator is unchanged), classifies changes, plans operations in
dependency order, runs them with bounded concurrency, and commits the state of
each successful resource.

An engine runs one refresh at a time; concurrent requests are handled by the
overlap policy of its [`RefreshConfig`](models.md#refresh_engine.RefreshConfig). Use the
engine from a single event loop and close it when done, preferably with
`async with`.

The source, operation, fingerprint strategy, and state store of a refresh run
in a copy of the context of the code that requested it, so context variables,
such as tracing spans or bound log fields, reach them. Requests merged by the
overlap policy run in the context of the first request.

**Parameters**

- `config` (`RefreshEngineConfig`): The engine's dependencies and execution settings.

**Raises**

- `TypeError`: If `config` is not a `RefreshEngineConfig`.

!!! example "Example"

    ```python
    config = RefreshEngineConfig(source=source, operation=operation)
    async with RefreshEngine(config) as engine:
        result = await engine.refresh(RefreshRequest())
        print(result.status, result.refreshed_count)
    ```

### `config` {#refresh_engine.RefreshEngine.config}

*property* · `refresh_engine.RefreshEngine.config`

```python
@property
def config(self) -> RefreshEngineConfig: ...
```

The configuration the engine was built from.

### `closed` {#refresh_engine.RefreshEngine.closed}

*property* · `refresh_engine.RefreshEngine.closed`

```python
@property
def closed(self) -> bool: ...
```

Whether the engine rejects new requests.

### `refresh` {#refresh_engine.RefreshEngine.refresh}

*method* · `refresh_engine.RefreshEngine.refresh`

```python
async def refresh(self, request: RefreshRequest, /) -> RefreshResult: ...
```

Run `request` and return its result.

Failures of discovery, snapshots, operations, and the state store are
reported in the result instead of being raised.

**Parameters**

- `request` (`RefreshRequest`): What to refresh and why.

**Returns**

- `RefreshResult`: The refresh result.

**Raises**

- `EngineClosedError`: If the engine is closing or closed.
- `RuntimeError`: If awaited directly by the source, operation, fingerprint
    strategy, or state store of one of this engine's refreshes, which
    would wait for itself.
- `TypeError`: If `request` is not a `RefreshRequest`.

### `close` {#refresh_engine.RefreshEngine.close}

*method* · `refresh_engine.RefreshEngine.close`

```python
async def close(self, *, cancel: bool = False, wait: bool = True) -> None: ...
```

Stop accepting requests, finish accepted ones, and deliver pending events.

Closing twice is safe.

**Parameters**

- `cancel` (`bool`, default `False`): Cancel the running and queued refreshes instead of letting them
    finish; their callers receive `CANCELLED` results.
- `wait` (`bool`, default `True`): Wait until the accepted refreshes have finished and their events
    have been delivered. Pass `False` to close from code that a refresh
    or an event handler waits for. Awaited directly by the source,
    operation, fingerprint strategy, or state store of one of this
    engine's refreshes, `close` never waits.

<!-- /api -->

<!-- api: refresh_engine.RefreshEngineConfig -->

## `RefreshEngineConfig` {#refresh_engine.RefreshEngineConfig}

*class* · `refresh_engine.RefreshEngineConfig`

```python
class RefreshEngineConfig:
    def __init__(
        self,
        *,
        source: ResourceSource,
        operation: RefreshOperationLike,
        fingerprint: FingerprintStrategy = CompositeHash(),
        store: StateStore = InMemoryStateStore(),
        config: RefreshConfig = RefreshConfig(),
        events: EventPublisher = AsyncEventPublisher(),
    ) -> None: ...
```

Everything a [`RefreshEngine`](#refresh_engine.RefreshEngine) is built from.

The configuration holds the engine's dependencies and its execution settings.
It is immutable and validated on construction. Defaults are created per
configuration, so engines built from different configurations never share a
store or publisher unless they are given the same one.

**Attributes**

- `source` (`ResourceSource`): Discovers resources and reads their snapshots.
- `operation` (`RefreshOperationLike`): Async callable that applies the refresh or delete side effect of
    one resource.
- `fingerprint` (`FingerprintStrategy`): Detects content changes; defaults to
    [`CompositeHash`](fingerprints.md#refresh_engine.CompositeHash).
- `store` (`StateStore`): Persists resource state; defaults to a new
    [`InMemoryStateStore`](stores.md#refresh_engine.InMemoryStateStore).
- `config` (`RefreshConfig`): Execution settings; defaults to
    [`RefreshConfig()`](models.md#refresh_engine.RefreshConfig).
- `events` (`EventPublisher`): Publisher for lifecycle events; defaults to a new
    [`AsyncEventPublisher`](events.md#refresh_engine.AsyncEventPublisher).

**Raises**

- `TypeError`: If a value does not implement its contract.

!!! example "Example"

    ```python
    config = RefreshEngineConfig(source=source, operation=operation)
    ```

<!-- /api -->
