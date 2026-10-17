import os
from pathlib import Path

import uvicorn
from alembic import command
from alembic.config import Config
from dukaan_api.assistant import Answer, AssistantFailure, Plan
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
settings = Settings(
    _env_file=None,
    storefront_enabled=True,
    chat_enabled=True,
    whatsapp_enabled=True,
    whatsapp_app_secret="browser-fixture-app-secret",
    whatsapp_verify_token="browser-fixture-verify-token-000000000",
    whatsapp_phone_number_id="10001",
    whatsapp_business_account_id="20001",
)


class BrowserModelFixture:
    def complete(self, messages, schema):
        last = messages[-1]["content"]
        if "failure-fixture" in last:
            raise AssistantFailure("MODEL_UNAVAILABLE")
        if issubclass(schema, Plan):
            return Plan(
                action="handover" if "shopkeeper" in last else "policies",
                product_ids=[],
                policy_topics=["exchange"],
            )
        return Answer(reply="BROWSER TEST FIXTURE: size exchange within 7 days.")


app = create_app(settings)
app.state.chat_model = BrowserModelFixture()
uvicorn.run(app, host="127.0.0.1", port=8000, access_log=False)
