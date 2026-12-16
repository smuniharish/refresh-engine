# Extension points

The planned public extension objects are ABCs:

- `ResourceSource`
- `RefreshOperation`
- `FingerprintStrategy`
- `StateStore`
- `StateTransaction`
- `ResourceSelector`
- `MetricsSink`
- `EventHandler`
- `EventPublisher`

The [extension template](../assets/extension_template.py) shows the exact
abstract methods and signatures of each ABC. Operations and event handlers may
also be async functions, bound async methods, or instances with an async `__call__`.
Other extension objects subclass their corresponding ABC.

`AsyncEventPublisher` is the queued concrete publisher. This list describes
the public type names, not undocumented constructor arguments or lifecycle
behavior.
