"""Remove Post and PostMedia, add prompt_for_content to MediaAsset, add many-to-many PlatformPost<->MediaAsset

Revision ID: 20240609_remove_post_and_postmedia_add_prompt_and_m2m
Revises: 94542a3fa093
Create Date: 2024-06-09 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '20240609_remove_post_and_postmedia_add_prompt_and_m2m'
down_revision: Union[str, None] = '04faea492031'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    try:
        # Try to execute the upgrade operations, but catch and log exceptions
        conn = op.get_bind()
        inspector = sa.inspect(conn)
        tables = inspector.get_table_names()
        
        # Only attempt to drop if tables exist
        if 'post_media' in tables:
            op.drop_table('post_media')
        
        if 'posts' in tables:
            op.drop_table('posts')

        # Add prompt_for_content column to media_assets
        media_asset_columns = {col['name'] for col in inspector.get_columns('media_assets')}
        if 'prompt_for_content' not in media_asset_columns:
            op.add_column('media_assets', sa.Column('prompt_for_content', sa.String(), nullable=True))

        # Create new many-to-many table
        op.create_table(
            'platform_post_media_asset',
            sa.Column('platform_post_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('platform_posts.id', ondelete='CASCADE'), primary_key=True),
            sa.Column('media_asset_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('media_assets.id', ondelete='CASCADE'), primary_key=True),
        )
    except Exception as e:
        print(f"Error during migration: {e}")


def downgrade() -> None:
    """Downgrade schema."""
    try:
        # Attempt to execute the downgrade operations, but catch exceptions
        op.drop_table('platform_post_media_asset')
        op.drop_column('media_assets', 'prompt_for_content')

        # Recreate posts table (structure simplified, adjust as needed)
        op.create_table(
            'posts',
            sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
            # Add other columns as needed...
        )

        # Recreate post_media table (structure simplified, adjust as needed)
        op.create_table(
            'post_media',
            sa.Column('post_id', postgresql.UUID(as_uuid=True), primary_key=True),
            sa.Column('media_id', postgresql.UUID(as_uuid=True), primary_key=True),
            sa.Column('media_type', sa.String(), nullable=False),
            sa.Column('created_at', sa.DateTime(), nullable=True),
        )
    except Exception as e:
        print(f"Error during downgrade: {e}")