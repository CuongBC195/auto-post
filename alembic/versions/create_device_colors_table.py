"""create device_colors table

Revision ID: create_device_colors_table
Revises: 
Create Date: 2023-11-15 10:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID
import uuid


# revision identifiers, used by Alembic.
revision = 'create_device_colors_table'
down_revision = '6a7b8c9d0e1f'  # Cập nhật giá trị này theo migration trước đó
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Tạo bảng device_colors
    op.create_table(
        'device_colors',
        sa.Column('id', UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        sa.Column('device_info_id', UUID(as_uuid=True), nullable=False),
        sa.Column('color_id', UUID(as_uuid=True), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['device_info_id'], ['device_info.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['color_id'], ['colors.id'], ondelete='CASCADE'),
        sa.UniqueConstraint('device_info_id', 'color_id', name='uq_device_color')
    )
    
    # Tạo index cho các cột foreign key
    op.create_index(op.f('ix_device_colors_device_info_id'), 'device_colors', ['device_info_id'], unique=False)
    op.create_index(op.f('ix_device_colors_color_id'), 'device_colors', ['color_id'], unique=False)


def downgrade() -> None:
    # Xóa index
    op.drop_index(op.f('ix_device_colors_color_id'), table_name='device_colors')
    op.drop_index(op.f('ix_device_colors_device_info_id'), table_name='device_colors')
    
    # Xóa bảng
    op.drop_table('device_colors')