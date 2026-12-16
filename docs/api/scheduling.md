# Scheduling

<!-- api: refresh_engine.SchedulerConfig -->

## `SchedulerConfig` {#refresh_engine.SchedulerConfig}

*class* · `refresh_engine.SchedulerConfig`

```python
class SchedulerConfig:
    def __init__(
        self,
        *,
        callback: Callable[[], Awaitable[object]],
        interval: float,
        events: EventPublisher | None = None,
        run_immediately: bool = False,
    ) -> None: ...
```

Settings for an interval scheduler.

**Attributes**

- `callback` (`Callable[[], Awaitable[object]]`): Zero-argument callable returning an awaitable.
- `interval` (`float`): Seconds between scheduled runs.
- `events` (`EventPublisher | None`): Publisher for scheduler events, or `None` for a new default publisher.
- `run_immediately` (`bool`): Start the first run without waiting for the interval.

<!-- /api -->

<!-- api: refresh_engine.AsyncScheduler -->

## `AsyncScheduler` {#refresh_engine.AsyncScheduler}

*class* · `refresh_engine.AsyncScheduler`

```python
class AsyncScheduler:
    def __init__(self, config: SchedulerConfig, /) -> None: ...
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

- `config` (`SchedulerConfig`): Callback, interval, and scheduler settings.

!!! example "Example"

    ```python
    scheduler = AsyncScheduler(
        SchedulerConfig(
            callback=lambda: engine.refresh(
                RefreshRequest(trigger=TriggerSource.SCHEDULED)
            ),
            interval=300,
            run_immediately=True,
        )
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
async def stop(self, options: ShutdownOptions = _DEFAULT_SHUTDOWN, /) -> None: ...
```

Stop the schedule.

Stopping a stopped scheduler has no effect, and concurrent calls are safe.

**Parameters**

- `options` (`ShutdownOptions`, default `_DEFAULT_SHUTDOWN`): By default, wait for the active run to finish. Use
    `cancel=True` to cancel an active run, and `wait=False` to stop
    from code that a scheduled run may wait for,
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
