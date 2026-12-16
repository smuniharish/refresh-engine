# Migrating to 3.0

`RefreshEngine(RefreshEngineConfig(...))` and `await engine.refresh(RefreshRequest(...))`
are unchanged. Update extension implementations and integrations that use the
signatures below. There are no compatibility wrappers; if you need more time,
keep your integration on its current 2.x version until it can be updated.

| Area | 2.x | 3.0 |
| --- | --- | --- |
| Refresh operation | `operation(resource, snapshot, action, request)` | `operation(context)` with [`RefreshOperationContext`](api/models.md#refresh_engine.RefreshOperationContext) |
| Metric sink | `increment(name, value, attributes)` or `observe(name, value, attributes)` | Pass one [`MetricMeasurement`](api/contracts.md#refresh_engine.MetricMeasurement) to either method |
| State transactions | `apply_changes(puts, deletes)` | Implement `apply_changes(changes)` and use [`StateChanges`](api/contracts.md#refresh_engine.StateChanges) fields `changes.puts` and `changes.deletes` |
| Scheduler | `AsyncScheduler(callback, interval=seconds, ...)` | `AsyncScheduler(SchedulerConfig(callback=callback, interval=seconds, ...))` |
| Event publisher | `AsyncEventPublisher(capacity=limit, ...)` | `AsyncEventPublisher(EventPublisherConfig(capacity=limit, ...))` |
| OpenTelemetry handler | `OpenTelemetryEventHandler(tracer=tracer, meter=meter, ...)` | `OpenTelemetryEventHandler(TelemetryConfig(tracer=tracer, meter=meter, ...))` |
| Engine and scheduler shutdown | `close(cancel=True)` or `stop(wait=False)` | `close(ShutdownOptions(cancel=True))` or `stop(ShutdownOptions(wait=False))` |

Import the new objects from `refresh_engine`, except `TelemetryConfig`, which
lives alongside `OpenTelemetryEventHandler` in `refresh_engine.otel` and requires
`refresh-engine[otel]`. `AsyncEventPublisher()`, `engine.close()`, and
`scheduler.stop()` still use their existing defaults when called without options.
Shutdown flags must be actual booleans.

Operations get `context.resource`, `context.snapshot`, `context.action`, and
`context.request`. For deletions the snapshot is `None`. When writing custom
metric sinks, accept `MetricMeasurement[int]` in `increment()` and
`MetricMeasurement[float]` in `observe()`; read its `name`, `value`, and
`attributes`. For example:

```python
await sink.increment(
    MetricMeasurement(name="updates", value=1, attributes={"action": "refresh"})
)
```

Keep selector predicates synchronous. Their ordinary return values still use
Python truthiness, but awaitables and asynchronous generators raise `TypeError`.
If selection needs I/O, perform it before the refresh and pass the resulting
resource IDs in the request. When constructing results directly in integrations
or tests, follow the [result invariants](concepts.md#results-statuses-and-issues).
