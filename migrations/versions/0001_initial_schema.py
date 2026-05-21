"""Initial LeanStock schema.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-05-21
"""
from alembic import op
from sqlmodel import SQLModel

import models  # noqa: F401 - registers SQLModel tables

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    SQLModel.metadata.create_all(bind)


def downgrade() -> None:
    bind = op.get_bind()
    SQLModel.metadata.drop_all(bind)
