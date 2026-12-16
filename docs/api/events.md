# Events

`EventHandler` is an abstract base class for asynchronous handlers. Async
functions, bound methods, and instances with an async `__call__` are also accepted;
`EventHandlerCallable` and `EventHandlerLike`
describe the accepted handler types. `AsyncEventPublisher` is the concrete
in-process publisher. Its subscription and publication methods are synchronous;
`drain()` is asynchronous.

<!-- api: refresh_engine.EventKind -->

## `EventKind` {#refresh_engine.EventKind}

*class* · `refresh_engine.EventKind`

```python
class EventKind(StrEnum): ...
```

Kinds of lifecycle events.

### `REFRESH_STARTED` {#refresh_engine.EventKind.REFRESH_STARTED}

*attribute* · `refresh_engine.EventKind.REFRESH_STARTED`

```python
REFRESH_STARTED = auto()
```

A refresh started. Attributes: `mode`, `trigger`, and `metadata` (the
request metadata, when not empty).

### `DISCOVERY_STARTED` {#refresh_engine.EventKind.DISCOVERY_STARTED}

*attribute* · `refresh_engine.EventKind.DISCOVERY_STARTED`

```python
DISCOVERY_STARTED = auto()
```

Discovery started.

### `DISCOVERY_COMPLETED` {#refresh_engine.EventKind.DISCOVERY_COMPLETED}

*attribute* · `refresh_engine.EventKind.DISCOVERY_COMPLETED`

```python
DISCOVERY_COMPLETED = auto()
```

Discovery finished. Attributes: `discovered`, `complete`, `duration`.

### `SNAPSHOT_STARTED` {#refresh_engine.EventKind.SNAPSHOT_STARTED}

*attribute* · `refresh_engine.EventKind.SNAPSHOT_STARTED`

```python
SNAPSHOT_STARTED = auto()
```

Snapshot reading and fingerprinting started. Attributes: `resources`.

### `RESOURCE_SNAPSHOT_FAILED` {#refresh_engine.EventKind.RESOURCE_SNAPSHOT_FAILED}

*attribute* · `refresh_engine.EventKind.RESOURCE_SNAPSHOT_FAILED`

```python
RESOURCE_SNAPSHOT_FAILED = auto()
```

A snapshot or fingerprint failed for one resource. Attributes: `phase`,
`error_type`.

### `SNAPSHOT_COMPLETED` {#refresh_engine.EventKind.SNAPSHOT_COMPLETED}

*attribute* · `refresh_engine.EventKind.SNAPSHOT_COMPLETED`

```python
SNAPSHOT_COMPLETED = auto()
```

Snapshot reading and fingerprinting finished. Attributes: `snapshotted`,
`cheap_matches`, `failed`, `duration`.

### `DETECTION_COMPLETED` {#refresh_engine.EventKind.DETECTION_COMPLETED}

*attribute* · `refresh_engine.EventKind.DETECTION_COMPLETED`

```python
DETECTION_COMPLETED = auto()
```

Changes were classified. Attributes: `added`, `modified`,
`dependency_changed`, `unchanged`, `deleted`.

### `PLANNING_COMPLETED` {#refresh_engine.EventKind.PLANNING_COMPLETED}

*attribute* · `refresh_engine.EventKind.PLANNING_COMPLETED`

```python
PLANNING_COMPLETED = auto()
```

The operation plan was built. Attributes: `refresh`, `delete`, `impacted`.

### `EXECUTION_STARTED` {#refresh_engine.EventKind.EXECUTION_STARTED}

*attribute* · `refresh_engine.EventKind.EXECUTION_STARTED`

```python
EXECUTION_STARTED = auto()
```

Operations started. Attributes: `operations`.

### `RESOURCE_REFRESH_STARTED` {#refresh_engine.EventKind.RESOURCE_REFRESH_STARTED}

*attribute* · `refresh_engine.EventKind.RESOURCE_REFRESH_STARTED`

```python
RESOURCE_REFRESH_STARTED = auto()
```

An operation started for one resource. Attributes: `action`.

### `RESOURCE_REFRESH_COMPLETED` {#refresh_engine.EventKind.RESOURCE_REFRESH_COMPLETED}

*attribute* · `refresh_engine.EventKind.RESOURCE_REFRESH_COMPLETED`

```python
RESOURCE_REFRESH_COMPLETED = auto()
```

An operation succeeded. Attributes: `action`, `attempts`, `duration`.

### `RESOURCE_REFRESH_FAILED` {#refresh_engine.EventKind.RESOURCE_REFRESH_FAILED}

*attribute* · `refresh_engine.EventKind.RESOURCE_REFRESH_FAILED`

```python
RESOURCE_REFRESH_FAILED = auto()
```

An operation failed after its final attempt. Attributes: `action`,
`attempts`, `duration`, `phase`, `error_type`.

### `RESOURCE_REFRESH_SKIPPED` {#refresh_engine.EventKind.RESOURCE_REFRESH_SKIPPED}

*attribute* · `refresh_engine.EventKind.RESOURCE_REFRESH_SKIPPED`

```python
RESOURCE_REFRESH_SKIPPED = auto()
```

A planned operation did not run. Attributes: `action`, `reason`.

### `EXECUTION_COMPLETED` {#refresh_engine.EventKind.EXECUTION_COMPLETED}

*attribute* · `refresh_engine.EventKind.EXECUTION_COMPLETED`

```python
EXECUTION_COMPLETED = auto()
```

Operations finished. Attributes: `succeeded`, `failed`, `duration`.

### `STATE_PERSISTED` {#refresh_engine.EventKind.STATE_PERSISTED}

*attribute* · `refresh_engine.EventKind.STATE_PERSISTED`

```python
STATE_PERSISTED = auto()
```

State changes were committed. Attributes: `written`, `deleted`, `duration`.

### `REFRESH_COMPLETED` {#refresh_engine.EventKind.REFRESH_COMPLETED}

*attribute* · `refresh_engine.EventKind.REFRESH_COMPLETED`

```python
REFRESH_COMPLETED = auto()
```

A refresh finished with status `success` or `partial`.

### `REFRESH_FAILED` {#refresh_engine.EventKind.REFRESH_FAILED}

*attribute* · `refresh_engine.EventKind.REFRESH_FAILED`

```python
REFRESH_FAILED = auto()
```

A refresh finished with status `failed`.

### `REFRESH_CANCELLED` {#refresh_engine.EventKind.REFRESH_CANCELLED}

*attribute* · `refresh_engine.EventKind.REFRESH_CANCELLED`

```python
REFRESH_CANCELLED = auto()
```

A refresh was cancelled.

### `REFRESH_SKIPPED` {#refresh_engine.EventKind.REFRESH_SKIPPED}

*attribute* · `refresh_engine.EventKind.REFRESH_SKIPPED`

```python
REFRESH_SKIPPED = auto()
```

A request was skipped because another refresh was running.

### `SCHEDULER_STARTED` {#refresh_engine.EventKind.SCHEDULER_STARTED}

*attribute* · `refresh_engine.EventKind.SCHEDULER_STARTED`

```python
SCHEDULER_STARTED = auto()
```

A scheduler started. Attributes: `interval`.

### `SCHEDULER_STOPPED` {#refresh_engine.EventKind.SCHEDULER_STOPPED}

*attribute* · `refresh_engine.EventKind.SCHEDULER_STOPPED`

```python
SCHEDULER_STOPPED = auto()
```

A scheduler stopped.

### `SCHEDULER_RUN_FAILED` {#refresh_engine.EventKind.SCHEDULER_RUN_FAILED}

*attribute* · `refresh_engine.EventKind.SCHEDULER_RUN_FAILED`

```python
SCHEDULER_RUN_FAILED = auto()
```

A scheduled callback raised an exception. Attributes: `error_type`.

<!-- /api -->

<!-- api: refresh_engine.RefreshEvent -->

## `RefreshEvent` {#refresh_engine.RefreshEvent}

*class* · `refresh_engine.RefreshEvent`

```python
class RefreshEvent:
    def __init__(
        self,
        kind: EventKind,
        *,
        refresh_id: str | None = None,
        resource_id: str | None = None,
        correlation_id: str | None = None,
        timestamp: datetime = utc_now(),
        attributes: Mapping[str, Any] = dict(),
        error: BaseException | None = None,
        _context: Context = copy_context(),
        _sequence: int = _next_sequence(),
        _lifecycle: Lifecycle | None = None,
    ) -> None: ...
```

One lifecycle event.

Terminal refresh events (`REFRESH_COMPLETED`, `REFRESH_FAILED`,
`REFRESH_CANCELLED`, and `REFRESH_SKIPPED`) carry the attributes `status`,
`mode`, `trigger`, `duration`, and the result counts.

**Attributes**

- `kind` (`EventKind`): What happened.
- `refresh_id` (`str | None`): Refresh the event belongs to; `None` for scheduler events.
- `resource_id` (`str | None`): Affected resource, if any.
- `correlation_id` (`str | None`): Correlation ID of the originating request, if any.
- `timestamp` (`datetime`): When the event occurred, in UTC. Defaults to the current time.
- `attributes` (`Mapping[str, Any]`): Event-specific values, documented on each
    [`EventKind`](#refresh_engine.EventKind). Built-in containers are
    copied and frozen at every depth.
- `error` (`BaseException | None`): The exception behind a failure event, if any.

**Raises**

- `ConfigurationError`: If `attributes` contains a reference cycle.

<!-- /api -->

<!-- api: refresh_engine.EventHandler -->

## `EventHandler` {#refresh_engine.EventHandler}

*class* · `refresh_engine.EventHandler`

```python
class EventHandler(ABC): ...
```

Base class for asynchronous event handlers.

<!-- /api -->

<!-- api: refresh_engine.EventHandlerCallable -->

## `EventHandlerCallable` {#refresh_engine.EventHandlerCallable}

*type alias* · `refresh_engine.EventHandlerCallable`

```python
type EventHandlerCallable = Callable[[RefreshEvent], Coroutine[Any, Any, object]]
```

An async function, bound method, or callable instance with an async `__call__`.

Also accepts a `functools.partial` of any of these.

<!-- /api -->

<!-- api: refresh_engine.EventHandlerLike -->

## `EventHandlerLike` {#refresh_engine.EventHandlerLike}

*type alias* · `refresh_engine.EventHandlerLike`

```python
type EventHandlerLike = EventHandler | EventHandlerCallable
```

<!-- /api -->

<!-- api: refresh_engine.EventPublisher -->

## `EventPublisher` {#refresh_engine.EventPublisher}

*class* · `refresh_engine.EventPublisher`

```python
class EventPublisher(ABC): ...
```

Contract for delivering lifecycle events to handlers.

### `has_subscribers` {#refresh_engine.EventPublisher.has_subscribers}

*property* · `refresh_engine.EventPublisher.has_subscribers`

```python
@property
def has_subscribers(self) -> bool: ...
```

Whether publishing an event can reach a handler.

The engine skips building events while this is `False`. The default
implementation always returns `True`.

### `subscribe` {#refresh_engine.EventPublisher.subscribe}

*method* · `refresh_engine.EventPublisher.subscribe`

```python
@abstractmethod
def subscribe(self, handler: EventHandlerLike) -> None: ...
```

Register `handler` to receive subsequently delivered events.

### `unsubscribe` {#refresh_engine.EventPublisher.unsubscribe}

*method* · `refresh_engine.EventPublisher.unsubscribe`

```python
@abstractmethod
def unsubscribe(self, handler: EventHandlerLike) -> None: ...
```

Stop delivering events to `handler`.

### `publish` {#refresh_engine.EventPublisher.publish}

*method* · `refresh_engine.EventPublisher.publish`

```python
@abstractmethod
def publish(self, event: RefreshEvent) -> None: ...
```

Schedule delivery of `event` without blocking or raising handler errors.

Called from the event loop thread.

### `drain` {#refresh_engine.EventPublisher.drain}

*method* · `refresh_engine.EventPublisher.drain`

```python
@abstractmethod
async def drain(self) -> None: ...
```

Wait until every event published so far has been delivered.

Implementations must return without waiting when awaited directly by a
handler, which would otherwise wait for its own delivery.

<!-- /api -->

<!-- api: refresh_engine.EventPublisherConfig -->

## `EventPublisherConfig` {#refresh_engine.EventPublisherConfig}

*class* · `refresh_engine.EventPublisherConfig`

```python
class EventPublisherConfig:
    def __init__(self, *, max_errors: int = 100, capacity: int = 100000) -> None: ...
```

Capacity limits for an async publisher.

**Attributes**

- `max_errors` (`int`): Number of most recent handler exceptions to retain.
- `capacity` (`int`): Maximum undelivered events, excluding reserved slots.

<!-- /api -->

<!-- api: refresh_engine.AsyncEventPublisher -->

## `AsyncEventPublisher` {#refresh_engine.AsyncEventPublisher}

*class* · `refresh_engine.AsyncEventPublisher`

```python
class AsyncEventPublisher(EventPublisher):
    def __init__(
        self,
        config: EventPublisherConfig = _DEFAULT_EVENT_PUBLISHER,
        /,
    ) -> None: ...
```

Deliver events to handlers in publication order from a background task.

Every handler receives every delivered event in publication order, and
handlers receive each event in subscription order. Handler exceptions are
logged to the `refresh_engine` standard-library logger and kept in
[`errors`](#refresh_engine.AsyncEventPublisher.errors); they never reach the code
that published the event. Publishing is a no-op while there are no
subscribers, except for the closing events described below.

The queue of undelivered events is bounded, so a slow handler can neither
block a refresh nor grow memory without limit. While `capacity` events are
waiting, newly published events are dropped, except for refresh boundary
events (`REFRESH_STARTED`, the terminal `REFRESH_*` events, and scheduler
events), which may use up to
[`BOUNDARY_RESERVE`](#refresh_engine.AsyncEventPublisher.BOUNDARY_RESERVE)
additional slots. Dropped events are counted in
[`dropped`](#refresh_engine.AsyncEventPublisher.dropped), and the first drop
of each saturation episode is logged as a warning. Delivery is therefore
best-effort under sustained overload.

Lifecycles are never left half-delivered: once the publisher has queued a
`REFRESH_STARTED` or `RESOURCE_REFRESH_STARTED` event, it always queues the
event that closes it (the refresh's terminal event, or the resource's
completed, failed, or skipped event), even when the queue is full. Handlers
that pair start and end events, such as tracing handlers, therefore never
lose the end of a lifecycle whose start they received. The publisher tracks
at most `capacity` open refresh and resource lifecycles, so the queue holds
at most `2 * capacity + BOUNDARY_RESERVE` events. A tracked lifecycle is
never evicted: while `capacity` lifecycles are open, the start of a new
refresh, and of a new resource within a tracked refresh, is not delivered.
These rejected starts are counted in
[`rejected_lifecycles`](#refresh_engine.AsyncEventPublisher.rejected_lifecycles)
and [`dropped`](#refresh_engine.AsyncEventPublisher.dropped), and the first
of each episode is logged as a warning. The other events of a refresh whose
start was not delivered are still delivered on a best-effort basis, without
the guarantee. Repeated start events of an open lifecycle are delivered
without using capacity. A lifecycle is released when its closing event is
published; a start published by application code that is never closed keeps
its slot.

The guarantee holds across unsubscribing: a handler that received the start
of a lifecycle also receives its closing event, even if it unsubscribed in
between, including when it was the last handler. Unsubscribing therefore
stops delivery of everything else at once, but of a lifecycle's end only
after that lifecycle closes. While lifecycles are open,
[`has_subscribers`](#refresh_engine.AsyncEventPublisher.has_subscribers)
stays `True` so that the engine keeps publishing their closing events.

If the background task is cancelled while a handler is running, that event
is kept and delivered again by the next background task, which
[`drain`](#refresh_engine.AsyncEventPublisher.drain) or the next
[`publish`](#refresh_engine.AsyncEventPublisher.publish) starts: the
interrupted handler receives it again from the start, and the handlers after
it receive it for the first time. A handler interrupted this way can
therefore see an event twice, and any side effects it performed before the
interruption can be repeated. Handlers that already returned are not called
again. A handler that raises `asyncio.CancelledError` while the background
task is not being cancelled has failed; the failure is logged and delivery
continues.

Handlers run in the publisher's background task with a fresh context, so
context variables of the code that published an event are not visible to
them; correlate events with their `refresh_id` and `correlation_id`.

`publish` and `drain` must be called from the event loop thread.
`subscribe` and `unsubscribe` are thread-safe.

**Parameters**

- `config` (`EventPublisherConfig`, default `_DEFAULT_EVENT_PUBLISHER`): Queue and error-history limits.

### `BOUNDARY_RESERVE` {#refresh_engine.AsyncEventPublisher.BOUNDARY_RESERVE}

*attribute* · `refresh_engine.AsyncEventPublisher.BOUNDARY_RESERVE`

```python
BOUNDARY_RESERVE: Final = 1024
```

Extra queue slots available only to refresh boundary events.

### `has_subscribers` {#refresh_engine.AsyncEventPublisher.has_subscribers}

*property* · `refresh_engine.AsyncEventPublisher.has_subscribers`

```python
@property
def has_subscribers(self) -> bool: ...
```

Whether a handler is subscribed or a tracked lifecycle is still open.

Open lifecycles keep this `True` after the last handler unsubscribes, so
their closing events are still published to the handlers that received
their start.

### `errors` {#refresh_engine.AsyncEventPublisher.errors}

*property* · `refresh_engine.AsyncEventPublisher.errors`

```python
@property
def errors(self) -> tuple[Exception, ...]: ...
```

The most recent exceptions raised by handlers, oldest first.

### `capacity` {#refresh_engine.AsyncEventPublisher.capacity}

*property* · `refresh_engine.AsyncEventPublisher.capacity`

```python
@property
def capacity(self) -> int: ...
```

Maximum number of undelivered events, excluding the boundary reserve.

### `queued` {#refresh_engine.AsyncEventPublisher.queued}

*property* · `refresh_engine.AsyncEventPublisher.queued`

```python
@property
def queued(self) -> int: ...
```

Number of events published but not yet taken for delivery.

An event whose delivery was interrupted is not counted; it is delivered
first by the next background task.

### `peak_queued` {#refresh_engine.AsyncEventPublisher.peak_queued}

*property* · `refresh_engine.AsyncEventPublisher.peak_queued`

```python
@property
def peak_queued(self) -> int: ...
```

Largest number of undelivered events observed so far.

### `dropped` {#refresh_engine.AsyncEventPublisher.dropped}

*property* · `refresh_engine.AsyncEventPublisher.dropped`

```python
@property
def dropped(self) -> int: ...
```

Number of events not delivered because the queue or tracking was full.

Includes the starts counted in
[`rejected_lifecycles`](#refresh_engine.AsyncEventPublisher.rejected_lifecycles).

### `open_lifecycles` {#refresh_engine.AsyncEventPublisher.open_lifecycles}

*property* · `refresh_engine.AsyncEventPublisher.open_lifecycles`

```python
@property
def open_lifecycles(self) -> int: ...
```

Number of refresh and resource lifecycles whose closing event is pending.

### `rejected_lifecycles` {#refresh_engine.AsyncEventPublisher.rejected_lifecycles}

*property* · `refresh_engine.AsyncEventPublisher.rejected_lifecycles`

```python
@property
def rejected_lifecycles(self) -> int: ...
```

Number of lifecycle starts not delivered because tracking was full.

### `subscribe` {#refresh_engine.AsyncEventPublisher.subscribe}

*method* · `refresh_engine.AsyncEventPublisher.subscribe`

```python
def subscribe(self, handler: EventHandlerLike) -> None: ...
```

Register `handler`; subscribing the same handler twice has no effect.

Handlers are matched by identity; a bound method matches the same method
of the same object.

**Raises**

- `TypeError`: If `handler` is not an async callable.

### `unsubscribe` {#refresh_engine.AsyncEventPublisher.unsubscribe}

*method* · `refresh_engine.AsyncEventPublisher.unsubscribe`

```python
def unsubscribe(self, handler: EventHandlerLike) -> None: ...
```

Remove `handler`; removing an unknown handler has no effect.

### `publish` {#refresh_engine.AsyncEventPublisher.publish}

*method* · `refresh_engine.AsyncEventPublisher.publish`

```python
def publish(self, event: RefreshEvent) -> None: ...
```

Queue `event` for delivery to the current subscribers.

Drops `event` instead when the queue is full; see the class description.

**Raises**

- `RuntimeError`: If called without a running event loop while there are
    subscribers.

### `drain` {#refresh_engine.AsyncEventPublisher.drain}

*method* · `refresh_engine.AsyncEventPublisher.drain`

```python
async def drain(self) -> None: ...
```

Wait until every queued event has been delivered.

Awaited directly by a handler, `drain` returns immediately; the remaining
events are delivered after the handler returns. If delivery was
interrupted, for example because the background task was cancelled, a new
background task first delivers the interrupted event again, as described
on the class, and then the remaining events. When no handler remains to
receive them, events stay queued and `drain` returns. Dropped events are
never delivered.

<!-- /api -->
