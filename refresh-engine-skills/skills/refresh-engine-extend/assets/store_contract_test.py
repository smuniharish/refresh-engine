"""Starting point for a StateStoreContract test.

Pytest collects the inherited contract tests because the class name starts
with `Test`. Return a fresh, empty store from `make_store()`.
"""

from refresh_engine import InMemoryStateStore, StateStore
from refresh_engine.testing import StateStoreContract


class TestCustomStateStore(StateStoreContract):
    """Run the state-store contract against one store implementation."""

    async def make_store(self) -> StateStore:
        """Return a fresh, empty store for one test."""
        # Replace with the custom store, connected to an empty test database.
        return InMemoryStateStore()
