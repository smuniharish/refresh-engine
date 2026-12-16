# Application workflow

Use this route when connecting an application's source and derived data to
refresh-engine.

1. Identify which resources are represented in the derived data and which
   async operation applies each refresh result.
2. Implement `ResourceSource` and any other required extension objects by
   subclassing their ABCs. The operation itself may be an async function, bound
   async method, or instance with an async `__call__`. It receives a single
   `RefreshOperationContext`, including the action and current snapshot.
3. Build the engine with `RefreshEngine(RefreshEngineConfig(source=...,
   operation=...))` and run each refresh with
   `await engine.refresh(RefreshRequest(...))`. The
   [integration template](../assets/integration_template.py) shows the exact
   abstract signatures of every extension ABC.
4. Keep application-specific source and destination behavior in the
   integration, not in the skill's sample.

For examples of project domains, see the package's public examples and
documentation.
