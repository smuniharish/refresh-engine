# Logging and metrics

<!-- api: refresh_engine.StructlogEventHandler -->

## `StructlogEventHandler` {#refresh_engine.StructlogEventHandler}

*class* · `refresh_engine.StructlogEventHandler`

```python
class StructlogEventHandler(EventHandler):
    def __init__(
        self,
        logger: FilteringBoundLogger | None = None,
        *,
        redactor: Callable[[Mapping[str, Any]], Mapping[str, Any]] = default_redactor,
        levels: Mapping[EventKind, str] | None = None,
        exception_redactor: Callable[[BaseException], str] = redact_exception,
        raw_exceptions: bool = False,
    ) -> None: ...
```

Log lifecycle events as structlog events.

Each event is logged with its kind as the event name (for example
`refresh_completed`), the fields `refresh_id`, `resource_id`, `correlation_id`,
and `occurred_at` when present, and the event attributes. Attributes that
collide with those fields are prefixed with `attr_`.

Failure events carry their exception as the field `exception`: the traceback
text, including chained exceptions, after `exception_redactor` has removed
credentials. Exception messages often contain connection strings, tokens, or
request details, so the raw exception object is attached as `exc_info` only
when `raw_exceptions=True`; that bypasses every redactor and should be
enabled only when log output is as protected as the credentials themselves.

The handler does not configure structlog; the application owns processors and
rendering.

**Parameters**

- `logger` (`FilteringBoundLogger | None`, default `None`): Logger to use; defaults to `structlog.get_logger("refresh_engine")`.
- `redactor` (`Callable[[Mapping[str, Any]], Mapping[str, Any]]`, default `default_redactor`): Function applied to every field mapping before logging.
- `exception_redactor` (`Callable[[BaseException], str]`, default `redact_exception`): Function that renders a failure event's exception as
    redacted text for the `exception` field. If it raises, the field holds
    only the exception type.
- `raw_exceptions` (`bool`, default `False`): Attach the unredacted exception as `exc_info` instead of
    the `exception` field.
- `levels` (`Mapping[EventKind, str] | None`, default `None`): Log level overrides by event kind. By default, per-resource start
    and success events log at `debug`; resource failures, skipped
    operations, and cancellations at `warning`; refresh and scheduler
    failures at `error`; and everything else at `info`.

**Raises**

- `ConfigurationError`: If a level is not a known log level or
    `raw_exceptions` is not a `bool`.

<!-- /api -->

<!-- api: refresh_engine.default_redactor -->

## `default_redactor` {#refresh_engine.default_redactor}

*function* · `refresh_engine.default_redactor`

```python
def default_redactor(values: Mapping[str, Any]) -> dict[str, Any]: ...
```

Replace the values of credential-like keys with `"[REDACTED]"`.

Keys are matched case-insensitively against common credential names such as
`password`, `secret`, `token`, `api_key`, `authorization`, `cookie`,
`credential`, `private_key`, `session_id`, `auth`, and `dsn`. Keys written in
camelCase, kebab-case, or dotted form are split into words first, so
`accessToken`, `x-api-key`, and `dbPwd` are redacted too. Nested mappings,
lists, and tuples are redacted recursively.

**Parameters**

- `values` (`Mapping[str, Any]`): Fields to redact.

**Returns**

- `dict[str, Any]`: A new dictionary with sensitive values replaced.

<!-- /api -->

<!-- api: refresh_engine.redact_text -->

## `redact_text` {#refresh_engine.redact_text}

*function* · `refresh_engine.redact_text`

```python
def redact_text(text: str) -> str: ...
```

Redact credentials embedded in free text such as exception messages.

Replaces the user information of URLs (`scheme://user:password@host`), the
credentials of `Bearer`, `Basic`, `Digest`, and `Token` authorization values,
and the values of `key=value` and `key: value` pairs whose key is
credential-like by the rules of
[`default_redactor`](#refresh_engine.default_redactor), including quoted keys
and values as written by `repr` and JSON.

For raw `Cookie:` and `Set-Cookie:` headers, it redacts the rest of the line.

Pattern-based redaction cannot recognize every secret; a bare credential
without a recognizable key, URL, or authorization scheme is left unchanged.

**Parameters**

- `text` (`str`): Text to redact.

**Returns**

- `str`: The text with recognized credentials replaced by `"[REDACTED]"`.

<!-- /api -->

<!-- api: refresh_engine.redact_exception -->

## `redact_exception` {#refresh_engine.redact_exception}

*function* · `refresh_engine.redact_exception`

```python
def redact_exception(error: BaseException) -> str: ...
```

Format an exception with its traceback and redact it.

The rendering includes the exception type, the traceback, chained causes and
contexts, exception-group members, and notes, as printed by the `traceback`
module, without local variables. The result is passed through
[`redact_text`](#refresh_engine.redact_text).

**Parameters**

- `error` (`BaseException`): Exception to format.

**Returns**

- `str`: The redacted traceback text.

<!-- /api -->

<!-- api: refresh_engine.MetricsEventHandler -->

## `MetricsEventHandler` {#refresh_engine.MetricsEventHandler}

*class* · `refresh_engine.MetricsEventHandler`

```python
class MetricsEventHandler(EventHandler):
    def __init__(
        self,
        sink: MetricsSink,
        *,
        prefix: str = "refresh_engine",
    ) -> None: ...
```

Translate lifecycle events into counters and observations.

| Metric | Kind | Attributes |
| --- | --- | --- |
| `{prefix}.refreshes` | counter | `status`, `mode`, `trigger` |
| `{prefix}.refresh.duration` | observation (seconds) | `status`, `mode` |
| `{prefix}.resources.detected` | counter | `change` |
| `{prefix}.operations` | counter | `action`, `outcome` |
| `{prefix}.operation.duration` | observation (seconds) | `action`, `outcome` |
| `{prefix}.snapshot.failures` | counter | `phase` |
| `{prefix}.scheduler.failures` | counter | none |

`outcome` is `success`, `failure`, or `skipped`; `change` is one of `added`,
`modified`, `dependency_changed`, `unchanged`, or `deleted`.

**Parameters**

- `sink` (`MetricsSink`): Destination for the metrics.
- `prefix` (`str`, default `'refresh_engine'`): Prefix of every metric name.

**Raises**

- `ConfigurationError`: If `prefix` is empty.

<!-- /api -->

<!-- api: refresh_engine.InMemoryMetrics -->

## `InMemoryMetrics` {#refresh_engine.InMemoryMetrics}

*class* · `refresh_engine.InMemoryMetrics`

```python
class InMemoryMetrics(MetricsSink): ...
```

Thread-safe in-memory metric sink for tests and small deployments.

Series are identified by their name and sorted attributes. Snapshot keys are
displayed as `name{key=value,...}`; backslashes, braces, commas, and equals
signs within names, keys, or values are escaped with a backslash.

### `increment` {#refresh_engine.InMemoryMetrics.increment}

*method* · `refresh_engine.InMemoryMetrics.increment`

```python
async def increment(self, measurement: MetricMeasurement[int], /) -> None: ...
```

Add a non-negative integer measurement to a counter.

### `observe` {#refresh_engine.InMemoryMetrics.observe}

*method* · `refresh_engine.InMemoryMetrics.observe`

```python
async def observe(self, measurement: MetricMeasurement[float], /) -> None: ...
```

Record a numeric observation.

### `snapshot` {#refresh_engine.InMemoryMetrics.snapshot}

*method* · `refresh_engine.InMemoryMetrics.snapshot`

```python
def snapshot(self) -> tuple[Mapping[str, int], Mapping[str, tuple[float, ...]]]: ...
```

Return immutable copies of the counters and observations.

<!-- /api -->

## OpenTelemetry

The optional adapter is available from `refresh_engine.otel`.

<!-- api: refresh_engine.otel.TelemetryConfig -->

## `TelemetryConfig` {#refresh_engine.otel.TelemetryConfig}

*class* · `refresh_engine.otel.TelemetryConfig`

```python
class TelemetryConfig:
    def __init__(
        self,
        *,
        tracer: Tracer,
        meter: Meter,
        prefix: str = "refresh_engine",
        record_identifiers: bool = False,
    ) -> None: ...
```

Caller-owned OpenTelemetry instruments and export settings.

**Attributes**

- `tracer` (`Tracer`): Tracer used for refresh and resource spans.
- `meter` (`Meter`): Meter used to create instruments.
- `prefix` (`str`): Namespace for metric names.
- `record_identifiers` (`bool`): Include resource and correlation IDs in spans.

<!-- /api -->

<!-- api: refresh_engine.otel.OpenTelemetryEventHandler -->

## `OpenTelemetryEventHandler` {#refresh_engine.otel.OpenTelemetryEventHandler}

*class* · `refresh_engine.otel.OpenTelemetryEventHandler`

```python
class OpenTelemetryEventHandler(EventHandler):
    def __init__(self, config: TelemetryConfig, /) -> None: ...
```

Export lifecycle metrics and one refresh/resource span per operation.

Only bounded, non-identifying attributes are recorded by default; spans carry
the generated refresh ID so related spans can be correlated. Set
`record_identifiers=True` to also record resource and correlation IDs on
spans, which may contain application data. Refresh metadata and error
messages are never recorded. Provider and exporter lifecycle remain owned by
the application.

A terminal refresh event ends the refresh span and every resource span of
that refresh that is still open, for example after a cancellation or an
overall timeout interrupted the operation; those resource spans get an error
status and the attribute `refresh_engine.resource.interrupted`. Resource
spans are only started while their refresh span is open. The default
[`AsyncEventPublisher`](events.md#refresh_engine.AsyncEventPublisher) always delivers
the event that closes a lifecycle whose start it delivered, even when its
queue is full, so every span is ended exactly once.

Duplicate, late, and out-of-order events never start or end a span twice.
Events published by the engine carry an identity shared by every event of
their refresh, and the handler remembers each finished refresh for as long as
any of its events exists, so a delayed `REFRESH_STARTED` of an unfinished
refresh is traced however many other refreshes finished meanwhile, even
through other publishers, while one of a finished refresh never starts a
span again. For events created by application code, which lack that
identity, the handler remembers the last 1,024 finished refresh IDs, and
ignores a `REFRESH_STARTED` created before the end of a refresh it has since
forgotten; such a start can be ignored when it is delivered after more than
1,024 other refreshes finished. Span bookkeeping runs even when recording a
metric or ending another span fails.

**Parameters**

- `config` (`TelemetryConfig`): Instruments and export settings.

<!-- /api -->

<!-- api: refresh_engine.otel.OpenTelemetryMetricsSink -->

## `OpenTelemetryMetricsSink` {#refresh_engine.otel.OpenTelemetryMetricsSink}

*class* · `refresh_engine.otel.OpenTelemetryMetricsSink`

```python
class OpenTelemetryMetricsSink(MetricsSink):
    def __init__(self, meter: Meter) -> None: ...
```

Write refresh-engine counters and observations to a supplied meter.

### `increment` {#refresh_engine.otel.OpenTelemetryMetricsSink.increment}

*method* · `refresh_engine.otel.OpenTelemetryMetricsSink.increment`

```python
async def increment(self, measurement: MetricMeasurement[int], /) -> None: ...
```

Add a value to a counter, creating the instrument on first use.

### `observe` {#refresh_engine.otel.OpenTelemetryMetricsSink.observe}

*method* · `refresh_engine.otel.OpenTelemetryMetricsSink.observe`

```python
async def observe(self, measurement: MetricMeasurement[float], /) -> None: ...
```

Record a value in a histogram, creating the instrument on first use.

<!-- /api -->
