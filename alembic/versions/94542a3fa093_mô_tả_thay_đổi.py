"""mô tả thay đổi

Revision ID: 94542a3fa093
Revises: 04faea492031
Create Date: 2025-06-09 08:53:15.140854

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '94542a3fa093'
down_revision: Union[str, None] = '04faea492031'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None
"""mô tả thay đổi


Revision ID: 94542a3fa093
Revises: 04faea492031
Create Date: 2025-06-09 08:53:15.140854


"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql # Quan trọng: import postgresql dialect cho ENUM
# Import Python Enum từ model của bạn
from app.models.post import ScheduleStatusEnum


# revision identifiers, used by Alembic.
revision: str = '94542a3fa093'
down_revision: Union[str, None] = '04faea492031'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Định nghĩa tên kiểu ENUM trong PostgreSQL và các giá trị của nó
    pg_enum_name = 'schedule_status_enum' # Tên này phải khớp với tên trong model Post nếu dùng native Enum
    enum_values = [e.value for e in ScheduleStatusEnum]

    # Tạo kiểu ENUM trong PostgreSQL bằng lệnh SQL trực tiếp
    # Điều này cần thiết vì trong model Post, bạn đã dùng create_type=False cho SQLEnum
    enum_list_str = ", ".join(f"'{v}'" for v in enum_values)
    op.execute(f"CREATE TYPE {pg_enum_name} AS ENUM ({enum_list_str})")

    # Thêm cột 'schedule_status' vào bảng 'posts'
    # Sử dụng postgresql.ENUM và create_type=False để báo cho SQLAlchemy biết kiểu này đã tồn tại (do ta vừa tạo ở trên)
    op.add_column('posts', sa.Column('schedule_status',
                                     postgresql.ENUM(*enum_values, name=pg_enum_name, create_type=False),
                                     nullable=False,
                                     server_default=ScheduleStatusEnum.DRAFT.value)) # Giá trị mặc định là 'DRAFT'

    # Thay đổi kiểu dữ liệu của cột 'scheduled_time' thành TIMESTAMP WITH TIME ZONE
    op.alter_column('posts', 'scheduled_time',
               existing_type=sa.TIMESTAMP(), # Kiểu hiện tại (giả sử là TIMESTAMP không có timezone)
               type_=sa.TIMESTAMP(timezone=True), # Kiểu mới
               existing_nullable=True) # Giữ nguyên nullability

    # Thay đổi kiểu dữ liệu của cột 'created_at' thành TIMESTAMP WITH TIME ZONE
    op.alter_column('posts', 'created_at',
               existing_type=sa.TIMESTAMP(), # Kiểu hiện tại
               type_=sa.TIMESTAMP(timezone=True), # Kiểu mới
               existing_nullable=False, # Model của bạn định nghĩa nullable=False
               server_default=sa.text('now()')) # Thêm server_default mới

    # Thay đổi kiểu dữ liệu của cột 'updated_at' thành TIMESTAMP WITH TIME ZONE
    op.alter_column('posts', 'updated_at',
               existing_type=sa.TIMESTAMP(), # Kiểu hiện tại
               type_=sa.TIMESTAMP(timezone=True), # Kiểu mới
               existing_nullable=False, # Model của bạn định nghĩa nullable=False
               server_default=sa.text('now()')) # Thêm server_default mới


def downgrade() -> None:
    """Downgrade schema."""
    pg_enum_name = 'schedule_status_enum'

    # Hoàn tác thay đổi cho cột 'updated_at'
    op.alter_column('posts', 'updated_at',
               existing_type=sa.TIMESTAMP(timezone=True), # Kiểu hiện tại (có timezone)
               type_=sa.TIMESTAMP(), # Trở về kiểu không có timezone
               existing_nullable=False,
               server_default=None) # Xóa server_default (giả sử trước đó không có)

    # Hoàn tác thay đổi cho cột 'created_at'
    op.alter_column('posts', 'created_at',
               existing_type=sa.TIMESTAMP(timezone=True), # Kiểu hiện tại (có timezone)
               type_=sa.TIMESTAMP(), # Trở về kiểu không có timezone
               existing_nullable=False,
               server_default=None) # Xóa server_default

    # Hoàn tác thay đổi cho cột 'scheduled_time'
    op.alter_column('posts', 'scheduled_time',
               existing_type=sa.TIMESTAMP(timezone=True), # Kiểu hiện tại (có timezone)
               type_=sa.TIMESTAMP(), # Trở về kiểu không có timezone
               existing_nullable=True)

    # Xóa cột 'schedule_status'
    op.drop_column('posts', 'schedule_status')

    # Xóa kiểu ENUM trong PostgreSQL
    op.execute(f"DROP TYPE {pg_enum_name}")

