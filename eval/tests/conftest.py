"""Pytest configuration for eval tests."""

import sys
from pathlib import Path

# Add eval to path
sys.path.insert(0, str(Path(__file__).parent.parent))

import pytest


@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for async tests."""
    import asyncio
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


# Pytest markers
pytestmark = pytest.mark.asyncio