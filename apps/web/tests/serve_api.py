import os
from pathlib import Path

import uvicorn
from alembic import command
from alembic.config import Config
from dukaan_api.config import Settings
from dukaan_api.main import create_app
from dukaan_api.seed import seed

root = Path(__file__).resolve().parents[3]
database = Path(os.environ["E2E_DATABASE_PATH"])
database.parent.mkdir(parents=True, exist_ok=True)
if database.exists():
    raise RuntimeError("Browser fixture requires a fresh database path")
os.environ["DATABASE_URL"] = f"sqlite:///{database}"
os.environ["APP_ENV"] = "test"
os.environ["DEV_ADMIN_ENABLED"] = "true"
os.environ["DEV_STORE_ID"] = "demo-clothing"
command.upgrade(Config(str(root / "services" / "api" / "alembic.ini")), "head")
seed(os.environ["DATABASE_URL"], root / "data" / "demo")
uvicorn.run(create_app(Settings(_env_file=None)), host="127.0.0.1", port=8000)
