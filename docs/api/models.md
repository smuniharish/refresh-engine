# Models and configuration

All models are immutable. Collections passed to a model are copied into immutable
containers.

## Resources and state

<!-- api: refresh_engine.Resource -->

## `Resource` {#refresh_engine.Resource}

*class* · `refresh_engine.Resource`

```python
class Resource:
    def __init__(
        self,
        resource_id: str,
        *,
        metadata: Mapping[str, Any] = dict(),
        version: str | None = None,
        dependencies: AbstractSet[str] | None = None,
        cheap_indicator: str | None = None,
        cheap_indicator_reliable: bool = False,
    ) -> None: ...
```

Stable identity and lightweight discovery metadata of one resource.

**Attributes**

- `resource_id` (`str`): Stable, unique identifier of the resource.
- `metadata` (`Mapping[str, Any]`): Application metadata available without reading the resource.
    Built-in containers are copied and frozen at every depth.
- `version` (`str | None`): Optional version label reported by discovery.
- `dependencies` (`AbstractSet[str] | None`): IDs of resources this resource depends on, or `None` when
    discovery does not report dependencies.
- `cheap_indicator` (`str | None`): Optional inexpensive change signal, such as an ETag or a
    modification token.
- `cheap_indicator_reliable` (`bool`): Whether an unchanged `cheap_indicator` proves the
    resource is unchanged, allowing the engine to skip its snapshot. Must be
    a `bool`.

**Raises**

- `ConfigurationError`: If a field has an invalid type or `metadata` contains
    a reference cycle.

<!-- /api -->

<!-- api: refresh_engine.ResourceSnapshot -->

## `ResourceSnapshot` {#refresh_engine.ResourceSnapshot}

*class* · `refresh_engine.ResourceSnapshot`

```python
class ResourceSnapshot:
    def __init__(
        self,
        resource_id: str,
        *,
        content: Any = None,
        metadata: Mapping[str, Any] = dict(),
        version: str | None = None,
        version_token: str | None = None,
        etag: str | None = None,
        dependencies: AbstractSet[str] | None = None,
    ) -> None: ...
```

Observable state of a resource used for fingerprinting and refreshing.

**Attributes**

- `resource_id` (`str`): ID of the snapshotted resource.
- `content` (`Any`): Resource payload passed to the refresh operation. It is kept by
    reference and must be treated as read-only.
- `metadata` (`Mapping[str, Any]`): Snapshot metadata, persisted with the resource state.
    Built-in containers are copied and frozen at every depth.
- `version` (`str | None`): Optional version label; overrides the discovery version.
- `version_token` (`str | None`): Optional token that changes whenever the content changes.
- `etag` (`str | None`): Optional entity tag reported by the source.
- `dependencies` (`AbstractSet[str] | None`): IDs of resources this resource depends on, or `None` to keep
    the dependencies reported by discovery.

**Raises**

- `ConfigurationError`: If a field has an invalid type or `metadata` contains
    a reference cycle.

<!-- /api -->

<!-- api: refresh_engine.DiscoveryResult -->

## `DiscoveryResult` {#refresh_engine.DiscoveryResult}

*class* · `refresh_engine.DiscoveryResult`

```python
class DiscoveryResult:
    def __init__(
        self,
        resources: AsyncIterable[Resource] | Iterable[Resource],
        *,
        complete: bool = True,
        diagnostics: tuple[str, ...] = (),
    ) -> None: ...
```

Resources produced by one discovery and whether the listing is complete.

**Attributes**

- `resources` (`AsyncIterable[Resource] | Iterable[Resource]`): Discovered resources, as a synchronous or asynchronous iterable.
    Asynchronous iterables are consumed as a stream.
- `complete` (`bool`): Whether the discovery is known to contain every existing resource.
    Only a complete discovery allows the engine to infer deletions. Must be
    a `bool`; strings and integers are rejected rather than interpreted.
- `diagnostics` (`tuple[str, ...]`): Human-readable notes reported as refresh warnings.

**Raises**

- `ConfigurationError`: If `complete` is not a `bool`.

<!-- /api -->

<!-- api: refresh_engine.ResourceFingerprint -->

## `ResourceFingerprint` {#refresh_engine.ResourceFingerprint}

*class* · `refresh_engine.ResourceFingerprint`

```python
class ResourceFingerprint:
    def __init__(self, algorithm: str, value: str) -> None: ...
```

Deterministic digest of a snapshot, namespaced by the algorithm that made it.

**Attributes**

- `algorithm` (`str`): Name of the fingerprint algorithm, for example
    `sha256:composite`.
- `value` (`str`): Digest produced by the algorithm.

<!-- /api -->

<!-- api: refresh_engine.ResourceState -->

## `ResourceState` {#refresh_engine.ResourceState}

*class* · `refresh_engine.ResourceState`

```python
class ResourceState:
    def __init__(
        self,
        resource_id: str,
        fingerprint: ResourceFingerprint,
        *,
        version: str | None = None,
        cheap_indicator: str | None = None,
        snapshot_metadata: Mapping[str, Any] = dict(),
        dependencies: AbstractSet[str] = frozenset(),
        refreshed_at: datetime = utc_now(),
    ) -> None: ...
```

Last successfully refreshed state of a resource, as kept by a state store.

**Attributes**

- `resource_id` (`str`): ID of the resource.
- `fingerprint` (`ResourceFingerprint`): Fingerprint of the snapshot that was last refreshed.
- `version` (`str | None`): Version label of that snapshot.
- `cheap_indicator` (`str | None`): Cheap change indicator reported alongside that snapshot.
- `snapshot_metadata` (`Mapping[str, Any]`): Metadata of that snapshot. Built-in containers are
    copied and frozen at every depth.
- `dependencies` (`AbstractSet[str]`): IDs of resources this resource depended on.
- `refreshed_at` (`datetime`): When the resource was last refreshed successfully. Defaults to the
    current UTC time.

**Raises**

- `ConfigurationError`: If a field has an invalid type or `snapshot_metadata`
    contains a reference cycle.

<!-- /api -->

## Requests and results

<!-- api: refresh_engine.RefreshRequest -->

## `RefreshRequest` {#refresh_engine.RefreshRequest}

*class* · `refresh_engine.RefreshRequest`

```python
class RefreshRequest:
    def __init__(
        self,
        *,
        mode: RefreshMode = RefreshMode.INCREMENTAL,
        resource_ids: AbstractSet[str] = frozenset(),
        selector: ResourceSelector | None = None,
        trigger: TriggerSource = TriggerSource.MANUAL,
        metadata: Mapping[str, Any] = dict(),
        correlation_id: str | None = None,
        requested_at: datetime = utc_now(),
    ) -> None: ...
```

A normalized request to refresh resources.

The single input of [`RefreshEngine.refresh`](engine.md#refresh_engine.RefreshEngine.refresh).
`TARGETED` requests select resources with `resource_ids`, `selector`, or both;
the other modes select resources by change and accept neither.

**Attributes**

- `mode` (`RefreshMode`): Which resources the refresh selects.
- `resource_ids` (`AbstractSet[str]`): IDs to refresh in `TARGETED` mode. A single string is treated
    as one ID.
- `selector` (`ResourceSelector | None`): Selector evaluated against discovered resources in `TARGETED`
    mode.
- `trigger` (`TriggerSource`): What initiated the request.
- `metadata` (`Mapping[str, Any]`): Application metadata attached to the request.
    Built-in containers are copied and frozen at every depth.
- `correlation_id` (`str | None`): Identifier propagated to every lifecycle event.
- `requested_at` (`datetime`): When the request was created. Defaults to the current UTC time.

**Raises**

- `ConfigurationError`: If the mode, IDs, or selector are inconsistent, or
    `metadata` contains a reference cycle.

<!-- /api -->

<!-- api: refresh_engine.RefreshOperationContext -->

## `RefreshOperationContext` {#refresh_engine.RefreshOperationContext}

*class* · `refresh_engine.RefreshOperationContext`

```python
class RefreshOperationContext:
    def __init__(
        self,
        *,
        resource: Resource,
        snapshot: ResourceSnapshot | None,
        action: PlanAction,
        request: RefreshRequest,
    ) -> None: ...
```

Input passed to an operation on each attempt.

**Attributes**

- `resource` (`Resource`): Resource being refreshed or deleted.
- `snapshot` (`ResourceSnapshot | None`): Current snapshot for a refresh; `None` for a deletion.
- `action` (`PlanAction`): Planned operation.
- `request` (`RefreshRequest`): Request that caused the operation.

<!-- /api -->

<!-- api: refresh_engine.RefreshResult -->

## `RefreshResult` {#refresh_engine.RefreshResult}

*class* · `refresh_engine.RefreshResult`

```python
class RefreshResult:
    def __init__(
        self,
        *,
        refresh_id: str,
        request: RefreshRequest,
        status: RefreshStatus,
        started_at: datetime,
        completed_at: datetime,
        duration: float,
        discovered_count: int = 0,
        added_count: int = 0,
        modified_count: int = 0,
        dependency_changed_count: int = 0,
        unchanged_count: int = 0,
        deleted_count: int = 0,
        impacted_count: int = 0,
        refreshed_count: int = 0,
        skipped_count: int = 0,
        errors: tuple[RefreshIssue, ...] = (),
        warnings: tuple[str, ...] = (),
        executions: tuple[ResourceExecutionResult, ...] = (),
    ) -> None: ...
```

Outcome and statistics of one refresh.

Change counts describe successfully observed resources and cannot exceed
discovery. A cancelled or failed run may have incomplete counts, and targeted
runs need not observe all discovered resources. Successful executions count
even if a later persistence failure prevents committing state.

The `errors`, `warnings`, and `executions` collections are stored as tuples.
Lists supplied at construction are copied.
Success and skipped results have no errors. Partial and failed results record
at least one error. Warnings are non-fatal and can appear with any status.

**Attributes**

- `refresh_id` (`str`): Unique identifier shared with the refresh's lifecycle events.
- `request` (`RefreshRequest`): The request that ran; a coalesced request when several were merged.
- `status` (`RefreshStatus`): Overall outcome.
- `started_at` (`datetime`): When the refresh started.
- `completed_at` (`datetime`): When the refresh finished.
- `duration` (`float`): Elapsed seconds.
- `discovered_count` (`int`): Resources yielded by discovery.
- `added_count` (`int`): Observed resources without previous state.
- `modified_count` (`int`): Observed resources whose fingerprint changed.
- `dependency_changed_count` (`int`): Observed resources whose dependencies changed.
- `unchanged_count` (`int`): Observed resources without changes.
- `deleted_count` (`int`): Resources with previous state that a complete discovery no
    longer reported.
- `impacted_count` (`int`): Unchanged resources refreshed because something they depend
    on changed (`DEPENDENCY_AWARE` mode only).
- `refreshed_count` (`int`): Planned operations, including deletions, that succeeded.
- `skipped_count` (`int`): Discovered resources that required no operation.
- `errors` (`tuple[RefreshIssue, ...]`): Failures, at most one per resource.
- `warnings` (`tuple[str, ...]`): Non-fatal diagnostics, such as suppressed deletion inference.
- `executions` (`tuple[ResourceExecutionResult, ...]`): Outcome of each planned operation.

**Raises**

- `ConfigurationError`: If a value or relationship described above is invalid.

### `failed_count` {#refresh_engine.RefreshResult.failed_count}

*property* · `refresh_engine.RefreshResult.failed_count`

```python
@property
def failed_count(self) -> int: ...
```

Number of recorded failures; equal to `len(errors)`.

<!-- /api -->

<!-- api: refresh_engine.RefreshIssue -->

## `RefreshIssue` {#refresh_engine.RefreshIssue}

*class* · `refresh_engine.RefreshIssue`

```python
class RefreshIssue:
    def __init__(
        self,
        *,
        phase: RefreshPhase,
        message: str,
        resource_id: str | None = None,
        exception_type: str | None = None,
    ) -> None: ...
```

A failure recorded during a refresh.

**Attributes**

- `phase` (`RefreshPhase`): Lifecycle phase in which the failure occurred.
- `message` (`str`): Human-readable description of the failure.
- `resource_id` (`str | None`): Affected resource, or `None` for a refresh-level failure.
- `exception_type` (`str | None`): Name of the exception class that caused the failure, if any.

<!-- /api -->

<!-- api: refresh_engine.ResourceExecutionResult -->

## `ResourceExecutionResult` {#refresh_engine.ResourceExecutionResult}

*class* · `refresh_engine.ResourceExecutionResult`

```python
class ResourceExecutionResult:
    def __init__(
        self,
        *,
        resource_id: str,
        action: PlanAction,
        succeeded: bool,
        attempts: int,
        duration: float,
        error: RefreshIssue | None = None,
    ) -> None: ...
```

Outcome of one planned operation.

**Attributes**

- `resource_id` (`str`): ID of the resource.
- `action` (`PlanAction`): Operation that was planned.
- `succeeded` (`bool`): Whether the operation completed successfully.
- `attempts` (`int`): Number of operation attempts; `0` if the operation never started.
- `duration` (`float`): Seconds spent on the resource, including retries.
- `error` (`RefreshIssue | None`): Failure details when `succeeded` is `False`.

<!-- /api -->

## Configuration

<!-- api: refresh_engine.ShutdownOptions -->

## `ShutdownOptions` {#refresh_engine.ShutdownOptions}

*class* · `refresh_engine.ShutdownOptions`

```python
class ShutdownOptions:
    def __init__(self, *, cancel: bool = False, wait: bool = True) -> None: ...
```

Whether to cancel active work and wait for shutdown.

**Attributes**

- `cancel` (`bool`): Cancel active work rather than letting it finish.
- `wait` (`bool`): Wait for shutdown to finish before returning.

<!-- /api -->

<!-- api: refresh_engine.RefreshConfig -->

## `RefreshConfig` {#refresh_engine.RefreshConfig}

*class* · `refresh_engine.RefreshConfig`

```python
class RefreshConfig:
    def __init__(
        self,
        *,
        max_concurrency: int = 10,
        overlap_policy: OverlapPolicy = OverlapPolicy.COALESCE,
        failure_policy: FailurePolicy = FailurePolicy.BEST_EFFORT,
        retry: RetryConfig = RetryConfig(),
        timeout: TimeoutConfig = TimeoutConfig(),
    ) -> None: ...
```

Execution settings of a refresh engine.

**Attributes**

- `max_concurrency` (`int`): Maximum concurrent snapshot reads and concurrent
    operations.
- `overlap_policy` (`OverlapPolicy`): How concurrent requests are handled.
- `failure_policy` (`FailurePolicy`): How resource failures affect the refresh.
- `retry` (`RetryConfig`): Retry policy for operations.
- `timeout` (`TimeoutConfig`): Timeouts for each phase.

**Raises**

- `ConfigurationError`: If a value is invalid.

<!-- /api -->

<!-- api: refresh_engine.RetryConfig -->

## `RetryConfig` {#refresh_engine.RetryConfig}

*class* · `refresh_engine.RetryConfig`

```python
class RetryConfig:
    def __init__(
        self,
        *,
        max_attempts: int = 1,
        initial_delay: float = 0.1,
        max_delay: float = 5.0,
        exponential_base: float = 2.0,
        jitter: float = 0.0,
        retryable_exceptions: tuple[type[Exception], ...] = (Exception,),
        retrying: AsyncRetrying | None = None,
    ) -> None: ...
```

Retry policy for refresh operations.

Delays grow exponentially, `initial_delay * exponential_base ** (attempt - 1)`,
plus a random jitter of up to `jitter` seconds, and never exceed `max_delay`.

**Attributes**

- `max_attempts` (`int`): Total attempts per operation, including the first one.
- `initial_delay` (`float`): Seconds to wait before the second attempt.
- `max_delay` (`float`): Upper bound for any single delay, in seconds.
- `exponential_base` (`float`): Growth factor applied to each subsequent delay.
- `jitter` (`float`): Maximum random seconds added to each delay.
- `retryable_exceptions` (`tuple[type[Exception], ...]`): Exception types that trigger a retry.
- `retrying` (`AsyncRetrying | None`): Optional tenacity policy that replaces the fields above.

**Raises**

- `ConfigurationError`: If a value is out of range.

<!-- /api -->

<!-- api: refresh_engine.TimeoutConfig -->

## `TimeoutConfig` {#refresh_engine.TimeoutConfig}

*class* · `refresh_engine.TimeoutConfig`

```python
class TimeoutConfig:
    def __init__(
        self,
        *,
        discovery: float | None = None,
        snapshot: float | None = None,
        operation: float | None = None,
        overall: float | None = None,
    ) -> None: ...
```

Timeouts, in seconds, for each refresh phase; `None` disables a timeout.

**Attributes**

- `discovery` (`float | None`): Time allowed to start and fully consume a discovery.
- `snapshot` (`float | None`): Time allowed for each snapshot read.
- `operation` (`float | None`): Time allowed for each operation attempt.
- `overall` (`float | None`): Time allowed for discovery through execution of one refresh. State
    persistence runs afterwards and is not bounded by this timeout.

**Raises**

- `ConfigurationError`: If a timeout is not a positive finite number.

<!-- /api -->

## Enumerations

<!-- api: refresh_engine.RefreshMode -->

## `RefreshMode` {#refresh_engine.RefreshMode}

*class* · `refresh_engine.RefreshMode`

```python
class RefreshMode(StrEnum): ...
```

Which resources a refresh selects for an operation.

### `INCREMENTAL` {#refresh_engine.RefreshMode.INCREMENTAL}

*attribute* · `refresh_engine.RefreshMode.INCREMENTAL`

```python
INCREMENTAL = auto()
```

Added, modified, and dependency-changed resources, plus safe deletions.

### `FULL` {#refresh_engine.RefreshMode.FULL}

*attribute* · `refresh_engine.RefreshMode.FULL`

```python
FULL = auto()
```

Every discovered resource regardless of change, plus safe deletions.

### `TARGETED` {#refresh_engine.RefreshMode.TARGETED}

*attribute* · `refresh_engine.RefreshMode.TARGETED`

```python
TARGETED = auto()
```

Only resources chosen by `resource_ids` or `selector`, regardless of change.

### `DEPENDENCY_AWARE` {#refresh_engine.RefreshMode.DEPENDENCY_AWARE}

*attribute* · `refresh_engine.RefreshMode.DEPENDENCY_AWARE`

```python
DEPENDENCY_AWARE = auto()
```

Incremental changes plus every discovered resource that transitively depends
on a change.

<!-- /api -->

<!-- api: refresh_engine.TriggerSource -->

## `TriggerSource` {#refresh_engine.TriggerSource}

*class* · `refresh_engine.TriggerSource`

```python
class TriggerSource(StrEnum): ...
```

What initiated a refresh request; used for observability only.

### `MANUAL` {#refresh_engine.TriggerSource.MANUAL}

*attribute* · `refresh_engine.TriggerSource.MANUAL`

```python
MANUAL = auto()
```

An explicit call from application code.

### `SCHEDULED` {#refresh_engine.TriggerSource.SCHEDULED}

*attribute* · `refresh_engine.TriggerSource.SCHEDULED`

```python
SCHEDULED = auto()
```

An interval scheduler.

### `EVENT` {#refresh_engine.TriggerSource.EVENT}

*attribute* · `refresh_engine.TriggerSource.EVENT`

```python
EVENT = auto()
```

An application or infrastructure event.

### `QUERY` {#refresh_engine.TriggerSource.QUERY}

*attribute* · `refresh_engine.TriggerSource.QUERY`

```python
QUERY = auto()
```

A user or API query for specific resources.

### `EXTERNAL` {#refresh_engine.TriggerSource.EXTERNAL}

*attribute* · `refresh_engine.TriggerSource.EXTERNAL`

```python
EXTERNAL = auto()
```

A scheduler or system outside the application's event loop.

<!-- /api -->

<!-- api: refresh_engine.OverlapPolicy -->

## `OverlapPolicy` {#refresh_engine.OverlapPolicy}

*class* · `refresh_engine.OverlapPolicy`

```python
class OverlapPolicy(StrEnum): ...
```

How an engine handles a request while another refresh is running.

### `COALESCE` {#refresh_engine.OverlapPolicy.COALESCE}

*attribute* · `refresh_engine.OverlapPolicy.COALESCE`

```python
COALESCE = auto()
```

Merge the request into a compatible queued request, otherwise queue it.

### `QUEUE` {#refresh_engine.OverlapPolicy.QUEUE}

*attribute* · `refresh_engine.OverlapPolicy.QUEUE`

```python
QUEUE = auto()
```

Run every request separately, in submission order.

### `SKIP_IF_RUNNING` {#refresh_engine.OverlapPolicy.SKIP_IF_RUNNING}

*attribute* · `refresh_engine.OverlapPolicy.SKIP_IF_RUNNING`

```python
SKIP_IF_RUNNING = auto()
```

Return a `SKIPPED` result immediately while any refresh is running or queued.

### `CANCEL_PREVIOUS` {#refresh_engine.OverlapPolicy.CANCEL_PREVIOUS}

*attribute* · `refresh_engine.OverlapPolicy.CANCEL_PREVIOUS`

```python
CANCEL_PREVIOUS = auto()
```

Cancel the running and queued refreshes, then run the new request.

<!-- /api -->

<!-- api: refresh_engine.FailurePolicy -->

## `FailurePolicy` {#refresh_engine.FailurePolicy}

*class* · `refresh_engine.FailurePolicy`

```python
class FailurePolicy(StrEnum): ...
```

How resource-level failures affect the rest of a refresh.

### `BEST_EFFORT` {#refresh_engine.FailurePolicy.BEST_EFFORT}

*attribute* · `refresh_engine.FailurePolicy.BEST_EFFORT`

```python
BEST_EFFORT = auto()
```

Continue after failures and persist the state of every successful resource.

### `FAIL_FAST` {#refresh_engine.FailurePolicy.FAIL_FAST}

*attribute* · `refresh_engine.FailurePolicy.FAIL_FAST`

```python
FAIL_FAST = auto()
```

Stop starting new work after the first failure and persist no state.

<!-- /api -->

<!-- api: refresh_engine.RefreshStatus -->

## `RefreshStatus` {#refresh_engine.RefreshStatus}

*class* · `refresh_engine.RefreshStatus`

```python
class RefreshStatus(StrEnum): ...
```

Overall outcome of a refresh.

### `SUCCESS` {#refresh_engine.RefreshStatus.SUCCESS}

*attribute* · `refresh_engine.RefreshStatus.SUCCESS`

```python
SUCCESS = auto()
```

Every in-scope resource was observed and every planned operation succeeded.

### `PARTIAL` {#refresh_engine.RefreshStatus.PARTIAL}

*attribute* · `refresh_engine.RefreshStatus.PARTIAL`

```python
PARTIAL = auto()
```

Some resources failed, but at least one in-scope resource was handled.

### `FAILED` {#refresh_engine.RefreshStatus.FAILED}

*attribute* · `refresh_engine.RefreshStatus.FAILED`

```python
FAILED = auto()
```

The refresh could not complete, or every in-scope resource failed.

### `CANCELLED` {#refresh_engine.RefreshStatus.CANCELLED}

*attribute* · `refresh_engine.RefreshStatus.CANCELLED`

```python
CANCELLED = auto()
```

The refresh was superseded or cancelled by an engine shutdown.

### `SKIPPED` {#refresh_engine.RefreshStatus.SKIPPED}

*attribute* · `refresh_engine.RefreshStatus.SKIPPED`

```python
SKIPPED = auto()
```

The request was not run because another refresh was already running.

<!-- /api -->

<!-- api: refresh_engine.PlanAction -->

## `PlanAction` {#refresh_engine.PlanAction}

*class* · `refresh_engine.PlanAction`

```python
class PlanAction(StrEnum): ...
```

Operation requested for a resource.

### `REFRESH` {#refresh_engine.PlanAction.REFRESH}

*attribute* · `refresh_engine.PlanAction.REFRESH`

```python
REFRESH = auto()
```

Apply the current snapshot of a discovered resource.

### `DELETE` {#refresh_engine.PlanAction.DELETE}

*attribute* · `refresh_engine.PlanAction.DELETE`

```python
DELETE = auto()
```

Remove a resource that is absent from a complete discovery.

<!-- /api -->

<!-- api: refresh_engine.RefreshPhase -->

## `RefreshPhase` {#refresh_engine.RefreshPhase}

*class* · `refresh_engine.RefreshPhase`

```python
class RefreshPhase(StrEnum): ...
```

Lifecycle phase in which a refresh issue occurred.

### `DISCOVERY` {#refresh_engine.RefreshPhase.DISCOVERY}

*attribute* · `refresh_engine.RefreshPhase.DISCOVERY`

```python
DISCOVERY = auto()
```

Discovering resources.

### `SNAPSHOT` {#refresh_engine.RefreshPhase.SNAPSHOT}

*attribute* · `refresh_engine.RefreshPhase.SNAPSHOT`

```python
SNAPSHOT = auto()
```

Reading a resource snapshot.

### `FINGERPRINT` {#refresh_engine.RefreshPhase.FINGERPRINT}

*attribute* · `refresh_engine.RefreshPhase.FINGERPRINT`

```python
FINGERPRINT = auto()
```

Fingerprinting a snapshot.

### `PLANNING` {#refresh_engine.RefreshPhase.PLANNING}

*attribute* · `refresh_engine.RefreshPhase.PLANNING`

```python
PLANNING = auto()
```

Selecting and ordering the resources to refresh.

### `EXECUTION` {#refresh_engine.RefreshPhase.EXECUTION}

*attribute* · `refresh_engine.RefreshPhase.EXECUTION`

```python
EXECUTION = auto()
```

Running refresh or delete operations.

### `PERSISTENCE` {#refresh_engine.RefreshPhase.PERSISTENCE}

*attribute* · `refresh_engine.RefreshPhase.PERSISTENCE`

```python
PERSISTENCE = auto()
```

Loading or committing state through the state store.

<!-- /api -->
