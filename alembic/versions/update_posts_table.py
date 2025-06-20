"""update posts table

Revision ID: update_posts_table
Revises: 04faea492031
Create Date: 2024-06-12 22:19:16.143407

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = 'update_posts_table'
down_revision: Union[str, None] = '04faea492031'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    try:
        # Check if the 'posts' table exists
        conn = op.get_bind()
        inspector = sa.inspect(conn)
        if 'posts' in inspector.get_table_names():
            op.drop_column('posts', 'title')
            op.drop_column('posts', 'content')
            op.drop_column('posts', 'created_at')
            
            op.add_column('posts', sa.Column('caption', sa.String(), nullable=True))
            op.add_column('posts', sa.Column('media_type', sa.String(), nullable=True))
            op.add_column('posts', sa.Column('status', sa.String(), nullable=True))
            op.add_column('posts', sa.Column('platform', sa.String(), nullable=True))
            op.add_column('posts', sa.Column('posted_at', sa.DateTime(), nullable=True))
            op.add_column('posts', sa.Column('scheduled_at', sa.DateTime(), nullable=True))
            op.add_column('posts', sa.Column('metadata', postgresql.JSONB(astext_type=sa.Text()), nullable=True))
    except Exception as e:
        print(f"Skipping posts table updates: {e}")


def downgrade() -> None:
    """Downgrade schema."""
    try:
        # Check if the 'posts' table exists
        conn = op.get_bind()
        inspector = sa.inspect(conn)
        if 'posts' in inspector.get_table_names():
            op.drop_column('posts', 'caption')
            op.drop_column('posts', 'media_type')
            op.drop_column('posts', 'status')
            op.drop_column('posts', 'platform')
            op.drop_column('posts', 'posted_at')
            op.drop_column('posts', 'scheduled_at')
            op.drop_column('posts', 'metadata')
            
            op.add_column('posts', sa.Column('title', sa.String(), nullable=True))
            op.add_column('posts', sa.Column('content', sa.String(), nullable=True))
            op.add_column('posts', sa.Column('created_at', sa.DateTime(), nullable=True))
    except Exception as e:
        print(f"Skipping posts table downgrades: {e}") 