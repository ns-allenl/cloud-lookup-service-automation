import os
import pytest
from pytest_robin.conftest import ConfigManager, str_to_bool

PYTEST_FILE = """
    def test_inner(levelFlag, testrailFlag):
        config_manager = ConfigManager(request.config)
        assert config_manager.getoption('tr-slack-notify-level', 'slack_notify_level', 'TESTRUN', default='all') == 'warn'
        assert config_manager.getoption('tr-disable-testrail-notifications', 'disable_testrail', 'TESTRUN', is_bool=True,default=False) == False
"""

@pytest.fixture
def test_getoption_cli_overrides_config(request,pytester):
    pytester.makepyfile(PYTEST_FILE)
    result = pytester.runpytest('--robin', "--tr-env=localtest","--tr-slack-notify-level=warn" "--tr-disable-testrail-notifications false")
    result.assert_outcomes(passed=1)
    

def test_getoption_config_file_value(request):
    config_manager = ConfigManager(os.path.join(os.path.dirname(os.path.abspath(__file__)), "cfg", "slack-conf.cfg"),
                                   request.config)
    assert config_manager.getoption('tr-slack-notify-level', 'slack_notify_level', 'TESTRUN', default='all') == 'error'
    assert config_manager.getoption('tr-disable-testrail-notifications', 'disable_testrail', 'TESTRUN', is_bool=True, default=False) == True
    assert config_manager.getoption('tr-slack-notes', 'slack_notes', 'TESTRUN') == 'slack notes'
    assert config_manager.getoption('tr-testplan-id', 'testplan_id', 'TESTRUN') == '55379'
    assert config_manager.getoption('tr-milestone-id', 'milestone_id', 'TESTRUN') == '678'

def test_str_to_bool():
    assert str_to_bool('true')== True
    assert str_to_bool('True')== True
    assert str_to_bool('false')== False
    assert str_to_bool('False')== False
