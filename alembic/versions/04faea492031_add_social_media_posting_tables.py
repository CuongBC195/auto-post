"""add_social_media_posting_tables

Revision ID: 04faea492031
Revises: emove_post_and_postmedia_add_prompt_and_m2m
Create Date: 2024-04-11 21:40:09.740932

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '04faea492031'
down_revision: Union[str, None] = 'emove_post_and_postmedia_add_prompt_and_m2m'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    try:
        # Check if table exists before creating
        conn = op.get_bind()
        inspector = sa.inspect(conn)
        tables = inspector.get_table_names()
        
        if "social_accounts" not in tables:
            op.create_table(
                'social_accounts',
                sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
                sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
                sa.Column('platform', sa.String(), nullable=False),
                sa.Column('account_name', sa.String(), nullable=False),
                sa.Column('account_id', sa.String(), nullable=True),
                sa.Column('access_token', sa.String(), nullable=True),
                sa.Column('refresh_token', sa.String(), nullable=True),
                sa.Column('token_expires_at', sa.DateTime(), nullable=True),
                sa.Column('is_active', sa.Boolean(), nullable=True),
                sa.Column('created_at', sa.DateTime(), nullable=True),
                sa.Column('updated_at', sa.DateTime(), nullable=True),
                sa.PrimaryKeyConstraint('id'),
                sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
            )
        
        if "platform_posts" not in tables:
            op.create_table(
                'platform_posts',
                sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
                sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
                sa.Column('social_account_id', postgresql.UUID(as_uuid=True), nullable=False),
                sa.Column('caption', sa.Text(), nullable=True),
                sa.Column('platform_post_id', sa.String(), nullable=True),
                sa.Column('platform', sa.String(), nullable=False),
                sa.Column('status', sa.String(), nullable=False),
                sa.Column('posted_at', sa.DateTime(), nullable=True),
                sa.Column('scheduled_at', sa.DateTime(), nullable=True),
                sa.Column('created_at', sa.DateTime(), nullable=True),
                sa.Column('updated_at', sa.DateTime(), nullable=True),
                sa.PrimaryKeyConstraint('id'),
                sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
                sa.ForeignKeyConstraint(['social_account_id'], ['social_accounts.id'], ondelete='CASCADE'),
            )
            
        if "youtube_metadata" not in tables:
            op.create_table(
                'youtube_metadata',
                sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
                sa.Column('platform_post_id', postgresql.UUID(as_uuid=True), nullable=False),
                sa.Column('title', sa.String(), nullable=True),
                sa.Column('description', sa.Text(), nullable=True),
                sa.Column('tags', postgresql.ARRAY(sa.String()), nullable=True),
                sa.Column('privacy_status', sa.String(), nullable=True, server_default='public'),
                sa.PrimaryKeyConstraint('id'),
                sa.ForeignKeyConstraint(['platform_post_id'], ['platform_posts.id'], ondelete='CASCADE'),
            )
            
        if "platform_post_media_asset" not in tables:
            op.create_table(
                'platform_post_media_asset',
                sa.Column('platform_post_id', postgresql.UUID(as_uuid=True), nullable=False),
                sa.Column('media_asset_id', postgresql.UUID(as_uuid=True), nullable=False),
                sa.Column('order_index', sa.Integer(), nullable=True),
                sa.PrimaryKeyConstraint('platform_post_id', 'media_asset_id'),
                sa.ForeignKeyConstraint(['platform_post_id'], ['platform_posts.id'], ondelete='CASCADE'),
                sa.ForeignKeyConstraint(['media_asset_id'], ['media_assets.id'], ondelete='CASCADE'),
            )
    except Exception as e:
        print(f"Error creating tables: {e}")


def downgrade() -> None:
    """Downgrade schema."""
    try:
        # Check tables before dropping
        conn = op.get_bind()
        inspector = sa.inspect(conn)
        tables = inspector.get_table_names()
        
        if "platform_post_media_asset" in tables:
            op.drop_table('platform_post_media_asset')
        
        if "youtube_metadata" in tables:
            op.drop_table('youtube_metadata')
        
        if "platform_posts" in tables:
            op.drop_table('platform_posts')
        
        if "social_accounts" in tables:
            op.drop_table('social_accounts')
    except Exception as e:
        print(f"Error dropping tables: {e}")
