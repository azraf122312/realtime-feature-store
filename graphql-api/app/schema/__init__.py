"""Strawberry schema assembly."""

from __future__ import annotations

import strawberry

from app.schema.mutation import Mutation
from app.schema.query import Query

schema = strawberry.Schema(query=Query, mutation=Mutation)
