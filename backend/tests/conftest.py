import os
import tempfile
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

# Configure isolated test SQLite database & storage before importing app
_tmp_dir = tempfile.mkdtemp(prefix="eduvault_test_")
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_tmp_dir) / 'test_eduvault.db'}"
os.environ["LOCAL_STORAGE_DIR"] = str(Path(_tmp_dir) / "storage")
os.environ["APP_ENV"] = "test"

from app.core.database import Base, SessionLocal, engine  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.main import app  # noqa: E402
from app.models.billing import SubscriptionPlan  # noqa: E402
from app.models.user import User  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        db.add(
            User(
                email="superadmin@eduvault.org",
                password_hash=hash_password("SuperAdmin123!"),
                full_name="Test Super Admin",
                role="super_admin",
            )
        )
        db.add(
            SubscriptionPlan(
                code="inst_pro_test",
                name="Pro Institutional",
                target_type="institution",
                billing_interval="monthly",
                price_amount=299.0,
                currency="USD",
                student_limit=5000,
                features_json=["Transcripts", "QR Verification"],
            )
        )
        db.commit()
    finally:
        db.close()
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c
