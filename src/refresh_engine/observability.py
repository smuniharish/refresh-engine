"""Structured logging and metrics derived from lifecycle events.

Subscribe [`StructlogEventHandler`][refresh_engine.StructlogEventHandler] and
[`MetricsEventHandler`][refresh_engine.MetricsEventHandler] to an
[`AsyncEventPublisher`][refresh_engine.AsyncEventPublisher] to log and measure refreshes
without touching application code.
"""

from __future__ import annotations

import threading
from collections import defaultdict
from collections.abc import Callable, Mapping
from types import MappingProxyType
from typing import Any, Final

import structlog
from structlog.typing import FilteringBoundLogger

from refresh_engine._internal.redaction import (
    redact_exception as _redact_exception,
)
from refresh_engine._internal.redaction import redact_fields, withheld
from refresh_engine._internal.redaction import redact_text as _redact_text
from refresh_engine._internal.values import nonnegative_int, require_id, strict_bool
from refresh_engine.contracts import (
    MetricMeasurement,
    MetricsSink,
    _require_measurement,
)
from refresh_engine.errors import ConfigurationError
from refresh_engine.events import EventHandler, EventKind, RefreshEvent

__all__ = [
    "InMemoryMetrics",
    "MetricsEventHandler",
    "StructlogEventHandler",
    "default_redactor",
    "redact_exception",
    "redact_text",
]

_LOG_LEVELS: Final = frozenset({"debug", "info", "warning", "error", "critical"})
_DEFAULT_LEVELS: Final[Mapping[EventKind, str]] = MappingProxyType(
    {
        EventKind.RESOURCE_REFRESH_STARTED: "debug",
        EventKind.RESOURCE_REFRESH_COMPLETED: "debug",
        EventKind.RESOURCE_SNAPSHOT_FAILED: "warning",
        EventKind.RESOURCE_REFRESH_FAILED: "warning",
        EventKind.RESOURCE_REFRESH_SKIPPED: "warning",
        EventKind.REFRESH_FAILED: "error",
        EventKind.REFRESH_CANCELLED: "warning",
        EventKind.SCHEDULER_RUN_FAILED: "error",
    }
)
_RESERVED_FIELDS: Final = frozenset(
    {
        "correlation_id",
        "event",
        "exc_info",
        "exception",
        "occurred_at",
        "refresh_id",
        "resource_id",
    }
)
_TERMINAL: Final = frozenset(
    {
        EventKind.REFRESH_COMPLETED,
        EventKind.REFRESH_FAILED,
        EventKind.REFRESH_CANCELLED,
        EventKind.REFRESH_SKIPPED,
    }
)
_CHANGES: Final = ("added", "modified", "dependency_changed", "unchanged", "deleted")


def default_redactor(values: Mapping[str, Any]) -> dict[str, Any]:
    """Replace the values of credential-like keys with `"[REDACTED]"`.

    Keys are matched case-insensitively against common credential names such as
    `password`, `secret`, `token`, `api_key`, `authorization`, `cookie`,
    `credential`, `private_key`, `session_id`, `auth`, and `dsn`. Keys written in
    camelCase, kebab-case, or dotted form are split into words first, so
    `accessToken`, `x-api-key`, and `dbPwd` are redacted too. Nested mappings,
    lists, and tuples are redacted recursively.

    Args:
        values: Fields to redact.

    Returns:
        A new dictionary with sensitive values replaced.
    """
    return redact_fields(values)


def redact_text(text: str) -> str:
    """Redact credentials embedded in free text such as exception messages.

    Replaces the user information of URLs (`scheme://user:password@host`), the
    credentials of `Bearer`, `Basic`, `Digest`, and `Token` authorization values,
    and the values of `key=value` and `key: value` pairs whose key is
    credential-like by the rules of
    [`default_redactor`][refresh_engine.default_redactor], including quoted keys
    and values as written by `repr` and JSON.

    For raw `Cookie:` and `Set-Cookie:` headers, it redacts the rest of the line.

    Pattern-based redaction cannot recognize every secret; a bare credential
    without a recognizable key, URL, or authorization scheme is left unchanged.

    Args:
        text: Text to redact.

    Returns:
        The text with recognized credentials replaced by `"[REDACTED]"`.
    """
    return _redact_text(text)


def redact_exception(error: BaseException) -> str:
    """Format an exception with its traceback and redact it.

    The rendering includes the exception type, the traceback, chained causes and
    contexts, exception-group members, and notes, as printed by the `traceback`
    module, without local variables. The result is passed through
    [`redact_text`][refresh_engine.redact_text].

    Args:
        error: Exception to format.

    Returns:
        The redacted traceback text.
    """
    return _redact_exception(error)


class StructlogEventHandler(EventHandler):
    """Log lifecycle events as structlog events.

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

    Args:
        logger: Logger to use; defaults to `structlog.get_logger("refresh_engine")`.
        redactor: Function applied to every field mapping before logging.
        exception_redactor: Function that renders a failure event's exception as
            redacted text for the `exception` field. If it raises, the field holds
            only the exception type.
        raw_exceptions: Attach the unredacted exception as `exc_info` instead of
            the `exception` field.
        levels: Log level overrides by event kind. By default, per-resource start
            and success events log at `debug`; resource failures, skipped
            operations, and cancellations at `warning`; refresh and scheduler
            failures at `error`; and everything else at `info`.

    Raises:
        ConfigurationError: If a level is not a known log level or
            `raw_exceptions` is not a `bool`.
    """

    def __init__(
        self,
        logger: FilteringBoundLogger | None = None,
        *,
        redactor: Callable[[Mapping[str, Any]], Mapping[str, Any]] = default_redactor,
        levels: Mapping[EventKind, str] | None = None,
        exception_redactor: Callable[[BaseException], str] = redact_exception,
        raw_exceptions: bool = False,
    ) -> None:
        """Create a handler."""
        self._logger = (
            logger if logger is not None else structlog.get_logger("refresh_engine")
        )
        self._redactor = redactor
        self._exception_redactor = exception_redactor
        self._raw_exceptions = strict_bool(raw_exceptions, "raw_exceptions")
        merged = dict(_DEFAULT_LEVELS)
        for kind, level in (levels or {}).items():
            if level not in _LOG_LEVELS:
                raise ConfigurationError(
                    f"unknown log level {level!r}; use one of: "
                    + ", ".join(sorted(_LOG_LEVELS))
                )
            merged[EventKind(kind)] = level
        self._levels = merged

    async def __call__(self, event: RefreshEvent) -> None:
        """Log one event."""
        fields: dict[str, Any] = {}
        for key, value in event.attributes.items():
            fields[f"attr_{key}" if key in _RESERVED_FIELDS else key] = value
        if event.refresh_id is not None:
            fields["refresh_id"] = event.refresh_id
        if event.resource_id is not None:
            fields["resource_id"] = event.resource_id
        if event.correlation_id is not None:
            fields["correlation_id"] = event.correlation_id
        fields["occurred_at"] = event.timestamp.isoformat()
        safe = dict(self._redactor(fields))
        error = event.error
        if error is not None:
            if self._raw_exceptions:
                safe["exc_info"] = error
            else:
                safe["exception"] = self._render(error)
        log = getattr(self._logger, self._levels.get(event.kind, "info"))
        log(event.kind.value, **safe)

    def _render(self, error: BaseException) -> str:
        try:
            rendered = self._exception_redactor(error)
        except Exception:
            return withheld(error)
        if not isinstance(rendered, str):
            return withheld(error)
        return rendered


class MetricsEventHandler(EventHandler):
    """Translate lifecycle events into counters and observations.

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

    Args:
        sink: Destination for the metrics.
        prefix: Prefix of every metric name.

    Raises:
        ConfigurationError: If `prefix` is empty.
    """

    def __init__(self, sink: MetricsSink, *, prefix: str = "refresh_engine") -> None:
        """Create a handler that reports to `sink`."""
        if not isinstance(sink, MetricsSink):
            raise TypeError("sink must subclass MetricsSink")
        self._sink = sink
        self._prefix = require_id(prefix, "prefix")

    async def __call__(self, event: RefreshEvent) -> None:
        """Record the metrics derived from one event."""
        kind = event.kind
        values = event.attributes
        prefix = self._prefix
        if kind in _TERMINAL:
            status = str(values.get("status"))
            mode = str(values.get("mode"))
            await self._sink.increment(
                MetricMeasurement(
                    name=f"{prefix}.refreshes",
                    value=1,
                    attributes={
                        "status": status,
                        "mode": mode,
                        "trigger": str(values.get("trigger")),
                    },
                )
            )
            await self._observe(
                f"{prefix}.refresh.duration",
                values.get("duration"),
                {"status": status, "mode": mode},
            )
        elif kind is EventKind.DETECTION_COMPLETED:
            for change in _CHANGES:
                count = values.get(change)
                if isinstance(count, int) and count > 0:
                    await self._sink.increment(
                        MetricMeasurement(
                            name=f"{prefix}.resources.detected",
                            value=count,
                            attributes={"change": change},
                        )
                    )
        elif kind in (
            EventKind.RESOURCE_REFRESH_COMPLETED,
            EventKind.RESOURCE_REFRESH_FAILED,
            EventKind.RESOURCE_REFRESH_SKIPPED,
        ):
            outcome = {
                EventKind.RESOURCE_REFRESH_COMPLETED: "success",
                EventKind.RESOURCE_REFRESH_FAILED: "failure",
                EventKind.RESOURCE_REFRESH_SKIPPED: "skipped",
            }[kind]
            attributes = {"action": str(values.get("action")), "outcome": outcome}
            await self._sink.increment(
                MetricMeasurement(
                    name=f"{prefix}.operations", value=1, attributes=attributes
                )
            )
            await self._observe(
                f"{prefix}.operation.duration", values.get("duration"), attributes
            )
        elif kind is EventKind.RESOURCE_SNAPSHOT_FAILED:
            await self._sink.increment(
                MetricMeasurement(
                    name=f"{prefix}.snapshot.failures",
                    value=1,
                    attributes={"phase": str(values.get("phase"))},
                )
            )
        elif kind is EventKind.SCHEDULER_RUN_FAILED:
            await self._sink.increment(
                MetricMeasurement(name=f"{prefix}.scheduler.failures", value=1)
            )

    async def _observe(
        self, name: str, value: object, attributes: Mapping[str, str]
    ) -> None:
        if isinstance(value, int | float) and not isinstance(value, bool):
            await self._sink.observe(
                MetricMeasurement(name=name, value=float(value), attributes=attributes)
            )


type _SeriesKey = tuple[str, tuple[tuple[str, str], ...]]
_LABEL_ESCAPES: Final = str.maketrans({char: f"\\{char}" for char in "\\{},="})


class InMemoryMetrics(MetricsSink):
    """Thread-safe in-memory metric sink for tests and small deployments.

    Series are identified by their name and sorted attributes. Snapshot keys are
    displayed as `name{key=value,...}`; backslashes, braces, commas, and equals
    signs within names, keys, or values are escaped with a backslash.
    """

    def __init__(self) -> None:
        """Create an empty sink."""
        self._counters: defaultdict[_SeriesKey, int] = defaultdict(int)
        self._observations: defaultdict[_SeriesKey, list[float]] = defaultdict(list)
        self._lock = threading.Lock()

    async def increment(self, measurement: MetricMeasurement[int], /) -> None:
        """Add a non-negative integer measurement to a counter."""
        _require_measurement(measurement)
        value = nonnegative_int(measurement.value, "value")
        key = self._key(measurement)
        with self._lock:
            self._counters[key] += value

    async def observe(self, measurement: MetricMeasurement[float], /) -> None:
        """Record a numeric observation."""
        _require_measurement(measurement)
        key = self._key(measurement)
        with self._lock:
            self._observations[key].append(measurement.value)

    def snapshot(
        self,
    ) -> tuple[Mapping[str, int], Mapping[str, tuple[float, ...]]]:
        """Return immutable copies of the counters and observations."""
        with self._lock:
            counters = MappingProxyType(
                {self._display(key): value for key, value in self._counters.items()}
            )
            observations = MappingProxyType(
                {
                    self._display(key): tuple(values)
                    for key, values in self._observations.items()
                }
            )
        return counters, observations

    @staticmethod
    def _key[Value: (int, float)](measurement: MetricMeasurement[Value]) -> _SeriesKey:
        return measurement.name, tuple(sorted(measurement.attributes.items()))

    @staticmethod
    def _display(key: _SeriesKey) -> str:
        name, attributes = key
        name = name.translate(_LABEL_ESCAPES)
        if not attributes:
            return name
        labels = ",".join(
            f"{label.translate(_LABEL_ESCAPES)}={value.translate(_LABEL_ESCAPES)}"
            for label, value in attributes
        )
        return f"{name}{{{labels}}}"
