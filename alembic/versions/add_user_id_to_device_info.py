"""add user_id to device_info

Revision ID: add_user_id_to_device_info
Revises: create_device_colors_table
Create Date: 2023-11-15 10:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID
import uuid


# revision identifiers, used by Alembic.
revision = 'add_user_id_to_device_info'
down_revision = 'create_device_colors_table'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Thêm cột user_id vào bảng device_info
    op.add_column('device_info', sa.Column('user_id', UUID(as_uuid=True), nullable=True))
    op.create_foreign_key(
        'fk_device_info_user_id_users',
        'device_info', 'users',
        ['user_id'], ['id']
    )


def downgrade() -> None:
    # Xóa foreign key constraint
    op.drop_constraint('fk_device_info_user_id_users', 'device_info', type_='foreignkey')
    # Xóa cột user_id
    op.drop_column('device_info', 'user_id')