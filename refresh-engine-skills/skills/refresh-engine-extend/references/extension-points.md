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
abstract methods and signatures of each ABC. All extension objects subclass
their corresponding ABC, except that
an operation may instead be a plain async function and an event handler may
instead be a plain async function.

`AsyncEventPublisher` is the queued concrete publisher. This list describes
the public type names, not undocumented constructor arguments or lifecycle
behavior.
