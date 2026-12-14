"""book translations for chat cards and store search"""

import sqlalchemy as sa

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("books", sa.Column("title_ru", sa.Text(), nullable=True))
    op.add_column("books", sa.Column("author_ru", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("books", "author_ru")
    op.drop_column("books", "title_ru")
