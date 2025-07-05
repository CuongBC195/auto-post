import os
from alembic.config import Config
from alembic import command

def run_upgrade():
    alembic_cfg = Config("alembic.ini")
    command.upgrade(alembic_cfg, "head")

if __name__ == "__main__":
    # Ensure we are in the project root directory
    project_root = os.path.abspath(os.path.join(os.path.dirname(__file__)))
    os.chdir(project_root)
    run_upgrade()
