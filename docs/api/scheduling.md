# Scheduling

<!-- api: refresh_engine.AsyncScheduler -->

## `AsyncScheduler` {#refresh_engine.AsyncScheduler}

*class* · `refresh_engine.AsyncScheduler`

```python
class AsyncScheduler:
    def __init__(
        self,
        callback: Callable[[], Awaitable[object]],
        interval: float,
        *,
        events: EventPublisher | None = None,
        run_immediately: bool = False,
    ) -> None: ...
```

Run an async callback at a fixed interval on the running event loop.

Runs start on a fixed grid of `interval` seconds measured from `start()`. A run
that takes longer than the interval skips the missed slots instead of running
back to back, and runs never overlap. A callback exception is logged to the
`refresh_engine` standard-library logger, published as a
`SCHEDULER_RUN_FAILED` event, and does not stop the schedule.

The scheduler is an asynchronous context manager: it starts on entry and stops
on exit, cancelling an active run if the block raised.

**Parameters**

- `callback` (`Callable[[], Awaitable[object]]`): Zero-argument function returning an awaitable, typically
    `lambda: engine.refresh(RefreshRequest(trigger=TriggerSource.SCHEDULED))`.
- `interval` (`float`): Seconds between scheduled runs.
- `events` (`EventPublisher | None`, default `None`): Publisher for scheduler events. If `None`, create an
    [`AsyncEventPublisher`](events.md#refresh_engine.AsyncEventPublisher).
- `run_immediately` (`bool`, default `False`): Boolean flag to run the callback as soon as the scheduler
    starts instead of after the first interval.

**Raises**

- `ConfigurationError`: If `interval` is not a positive finite number or
    `run_immediately` is not a `bool`.
- `TypeError`: If `callback` is not callable or a non-`None` `events` value is not
    an `EventPublisher`.

!!! example "Example"

    ```python
    scheduler = AsyncScheduler(
        lambda: engine.refresh(RefreshRequest(trigger=TriggerSource.SCHEDULED)),
        interval=300,
        run_immediately=True,
    )
    async with engine, scheduler:
        await shutdown_requested.wait()
    ```

### `state` {#refresh_engine.AsyncScheduler.state}

*property* · `refresh_engine.AsyncScheduler.state`

```python
@property
def state(self) -> SchedulerState: ...
```

Current lifecycle state.

### `interval` {#refresh_engine.AsyncScheduler.interval}

*property* · `refresh_engine.AsyncScheduler.interval`

```python
@property
def interval(self) -> float: ...
```

Seconds between scheduled runs.

### `start` {#refresh_engine.AsyncScheduler.start}

*method* · `refresh_engine.AsyncScheduler.start`

```python
async def start(self) -> None: ...
```

Start the schedule and return without waiting for a run.

**Raises**

- `SchedulerError`: If the scheduler is not stopped.

### `pause` {#refresh_engine.AsyncScheduler.pause}

*method* · `refresh_engine.AsyncScheduler.pause`

```python
async def pause(self) -> None: ...
```

Skip scheduled runs until resumed; an active run continues.

**Raises**

- `SchedulerError`: If the scheduler is not running.

### `resume` {#refresh_engine.AsyncScheduler.resume}

*method* · `refresh_engine.AsyncScheduler.resume`

```python
async def resume(self) -> None: ...
```

Resume scheduled runs at the next interval boundary.

**Raises**

- `SchedulerError`: If the scheduler is not paused.

### `stop` {#refresh_engine.AsyncScheduler.stop}

*method* · `refresh_engine.AsyncScheduler.stop`

```python
async def stop(self, *, cancel: bool = False, wait: bool = True) -> None: ...
```

Stop the schedule.

Stopping a stopped scheduler has no effect, and concurrent calls are safe.

**Parameters**

- `cancel` (`bool`, default `False`): Cancel an active run instead of letting it finish.
- `wait` (`bool`, default `True`): Wait until the scheduler has stopped, including an active run.
    Pass `False` to stop from code that a scheduled run may wait for,
    such as an operation of the engine that the scheduler refreshes.
    Called from the scheduled callback itself, `stop` never waits.

<!-- /api -->

<!-- api: refresh_engine.SchedulerState -->

## `SchedulerState` {#refresh_engine.SchedulerState}

*class* · `refresh_engine.SchedulerState`

```python
class SchedulerState(StrEnum): ...
```

Lifecycle state of an [`AsyncScheduler`](#refresh_engine.AsyncScheduler).

### `STOPPED` {#refresh_engine.SchedulerState.STOPPED}

*attribute* · `refresh_engine.SchedulerState.STOPPED`

```python
STOPPED = auto()
```

Not started, or fully stopped.

### `RUNNING` {#refresh_engine.SchedulerState.RUNNING}

*attribute* · `refresh_engine.SchedulerState.RUNNING`

```python
RUNNING = auto()
```

Invoking the callback on every interval.

### `PAUSED` {#refresh_engine.SchedulerState.PAUSED}

*attribute* · `refresh_engine.SchedulerState.PAUSED`

```python
PAUSED = auto()
```

Started, but skipping scheduled runs until resumed.

### `STOPPING` {#refresh_engine.SchedulerState.STOPPING}

*attribute* · `refresh_engine.SchedulerState.STOPPING`

```python
STOPPING = auto()
```

Stopping; waiting for an active callback to finish.

<!-- /api -->
