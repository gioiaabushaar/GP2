"""merge linux checkpoints and challenge evidence

Revision ID: 0eca7590ce0e
Revises: 3bff67c07fe4, 98db5599fcef
Create Date: 2026-12-25 15:48:00.553656

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0eca7590ce0e'
down_revision: Union[str, Sequence[str], None] = ('3bff67c07fe4', '98db5599fcef')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
