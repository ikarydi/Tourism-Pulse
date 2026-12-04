"""add inside airbnb source

Revision ID: a8e3f61c2d47
Revises: e4a7c2d9b513
Create Date: 2026-12-04 20:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a8e3f61c2d47"
down_revision: str | Sequence[str] | None = "e4a7c2d9b513"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

sources_table = sa.table(
    "sources",
    sa.column("name", sa.String),
    sa.column("category", sa.String),
    sa.column("reliability", sa.Numeric),
    sa.column("notes", sa.Text),
    sa.column("is_active", sa.Boolean),
)

NEW_SOURCES = [
    {
        "name": "inside_airbnb",
        "category": "commercial",
        "reliability": "0.750",
        "is_active": True,
        "notes": (
            "Inside Airbnb quarterly snapshots (CC BY 4.0, credit required). "
            "Short-term-rental listing counts, shares, availability and median "
            "price per EU area. Aggregates only; no hosts or listing ids stored."
        ),
    },
]


def upgrade() -> None:
    """Upgrade schema."""
    op.bulk_insert(sources_table, NEW_SOURCES)


def downgrade() -> None:
    """Downgrade schema."""
    op.execute(
        sources_table.delete().where(
            sources_table.c.name.in_([source["name"] for source in NEW_SOURCES])
        )
    )
