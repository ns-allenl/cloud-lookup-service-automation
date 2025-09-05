"""
Core automation framework components
"""

# Import from modular architecture
from .data_manager import DataManager
from .test_framework import TestFramework, AutomationFramework
from .test_executor import TestCaseExecutor

__all__ = ['DataManager', 'TestFramework', 'TestCaseExecutor', 'AutomationFramework']
