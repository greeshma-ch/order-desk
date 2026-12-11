import io
import math
import os
import struct
import wave
from collections.abc import Generator

import backend.app.db.models  # noqa: F401
import pytest
from backend.app.config import Settings
from backend.app.db.base import Base
from backend.app.db.session import get_db
from backend.app.main import _IP_REQUEST_HISTORY, app
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool


def generate_test_wav(duration_seconds: float = 1.0, sample_rate: int = 16000) -> bytes:
    """Generates a valid 16kHz mono 16-bit PCM WAV byte string containing a sine wave."""
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        num_samples = int(duration_seconds * sample_rate)
        # 440 Hz sine tone
        for i in range(num_samples):
            sample = int(32767.0 * 0.5 * math.sin(2.0 * math.pi * 440.0 * i / sample_rate))
            wf.writeframesraw(struct.pack("<h", sample))
    return buffer.getvalue()


@pytest.fixture
def sample_wav_bytes() -> bytes:
    return generate_test_wav(1.0)


@pytest.fixture
def test_settings() -> Settings:
    return Settings(
        DATABASE_URL="sqlite:///:memory:",
        GNANI_BASE_URL="https://api.vachana.ai",
        GNANI_API_KEY_ID="test_api_key_id",
        GNANI_CREDIT_BUDGET_TOTAL=5000.0,
        GNANI_CREDIT_RESERVE=500.0,
        GNANI_DAILY_CREDIT_CAP=100.0,
        GNANI_COST_TTS_PER_1K_CHARS=2.70,
        GNANI_COST_STT_PER_MIN=0.45,
        GNANI_RATE_LIMIT_STT_RPM=50,
        GNANI_RATE_LIMIT_TTS_RPM=50,
        TTS_CACHE_MAX_MB=200,
    )


@pytest.fixture
def db_session() -> Generator[Session, None, None]:
    pg_url = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL", "")
    if pg_url.startswith("postgres://"):
        pg_url = pg_url.replace("postgres://", "postgresql://", 1)

    if pg_url.startswith("postgresql"):
        engine = create_engine(pg_url, pool_pre_ping=True)
        Base.metadata.drop_all(bind=engine)
        Base.metadata.create_all(bind=engine)
    else:
        engine = create_engine(
            "sqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=engine)

    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture(autouse=True)
def clear_ip_rate_limits():
    _IP_REQUEST_HISTORY.clear()
    yield
    _IP_REQUEST_HISTORY.clear()


@pytest.fixture
def client(db_session: Session) -> Generator[TestClient, None, None]:
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
