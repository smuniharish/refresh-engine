# Retries and telemetry

## Tenacity

The complete user-provided retry policy is passed as
`RetryConfig(retrying=AsyncRetrying(...))`:

```python
from tenacity import AsyncRetrying

from refresh_engine import RetryConfig

retry = RetryConfig(retrying=AsyncRetrying(...))
```

## OpenTelemetry

Install the optional extra with `pip install "refresh-engine[otel]"`; it adds the
OpenTelemetry API, and the application provides the SDK and exporters. The
handler is `OpenTelemetryEventHandler(TelemetryConfig(tracer=tracer, meter=meter))`;
both names are imported from `refresh_engine.otel`. Spans omit resource and
correlation IDs unless `record_identifiers=True` is set in `TelemetryConfig`.

## Events

Event-handler functions are async. `AsyncEventPublisher` is the queued
concrete publisher; pass an `EventPublisherConfig` to change capacity or error
retention. For custom objects, subclass the matching ABC; the
[extension template](../assets/extension_template.py) shows its abstract
methods.
