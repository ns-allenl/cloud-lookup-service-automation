"""
pytest configuration
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

# Import pytest hooks from testrail_integration
from testrail_integration import pytest_addoption, pytest_configure

pytest_plugins = []
