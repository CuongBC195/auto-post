"""update posts table

Revision ID: update_posts_table
Revises: 
Create Date: 2024-03-19

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = 'update_posts_table'
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    # Drop old columns
    op.drop_column('posts', 'title')
    op.drop_column('posts', 'content')
    op.drop_column('posts', 'brand')
    op.drop_column('posts', 'scheduled_time')
    op.drop_column('posts', 'is_content_generated')
    op.drop_column('posts', 'generation_prompt')
    op.drop_column('posts', 'background_image_id')

    # Add new columns
    op.add_column('posts', sa.Column('prompt_for_content', sa.Text(), nullable=True))
    op.add_column('posts', sa.Column('generated_content', sa.Text(), nullable=True))
    op.add_column('posts', sa.Column('final_content', sa.Text(), nullable=True))
    op.add_column('posts', sa.Column('brand_name', sa.String(), nullable=True))
    op.add_column('posts', sa.Column('platform', sa.String(), nullable=True))
    op.add_column('posts', sa.Column('facebook_post_format', sa.String(), nullable=True))
    op.add_column('posts', sa.Column('image_media_id', postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column('posts', sa.Column('video_media_id', postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column('posts', sa.Column('thumbnail_media_id', postgresql.UUID(as_uuid=True), nullable=True))

    # Add foreign key constraints
    op.create_foreign_key('fk_posts_image_media', 'posts', 'media_assets', ['image_media_id'], ['id'])
    op.create_foreign_key('fk_posts_video_media', 'posts', 'media_assets', ['video_media_id'], ['id'])
    op.create_foreign_key('fk_posts_thumbnail_media', 'posts', 'media_assets', ['thumbnail_media_id'], ['id'])

def downgrade():
    # Drop new columns and foreign keys
    op.drop_constraint('fk_posts_image_media', 'posts', type_='foreignkey')
    op.drop_constraint('fk_posts_video_media', 'posts', type_='foreignkey')
    op.drop_constraint('fk_posts_thumbnail_media', 'posts', type_='foreignkey')
    
    op.drop_column('posts', 'prompt_for_content')
    op.drop_column('posts', 'generated_content')
    op.drop_column('posts', 'final_content')
    op.drop_column('posts', 'brand_name')
    op.drop_column('posts', 'platform')
    op.drop_column('posts', 'facebook_post_format')
    op.drop_column('posts', 'image_media_id')
    op.drop_column('posts', 'video_media_id')
    op.drop_column('posts', 'thumbnail_media_id')

    # Restore old columns
    op.add_column('posts', sa.Column('title', sa.String(), nullable=True))
    op.add_column('posts', sa.Column('content', sa.Text(), nullable=True))
    op.add_column('posts', sa.Column('brand', sa.String(), nullable=True))
    op.add_column('posts', sa.Column('scheduled_time', sa.DateTime(), nullable=True))
    op.add_column('posts', sa.Column('is_content_generated', sa.Boolean(), server_default='false'))
    op.add_column('posts', sa.Column('generation_prompt', sa.Text(), nullable=True))
    op.add_column('posts', sa.Column('background_image_id', postgresql.UUID(as_uuid=True), nullable=True)) 