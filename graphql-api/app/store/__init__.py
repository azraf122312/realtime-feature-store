"""Backend store layer: registry, online serving, and monitoring.

The GraphQL resolvers depend only on these interfaces, never on Feast/Redis
directly. This keeps resolvers free of global state and makes them unit-testable
against the in-memory implementations.
"""
