# Async submission

In async application code, build one `RefreshRequest` and await the engine:

```python
result = await engine.refresh(RefreshRequest(mode=RefreshMode.FULL))
```

`engine.refresh(request)` is the only execution entry point; it accepts exactly
one `RefreshRequest` and no keyword arguments. Do not add a thread scheduler
bridge to call it. This reference does not prescribe a scheduler lifecycle or
result semantics beyond awaiting the call.
