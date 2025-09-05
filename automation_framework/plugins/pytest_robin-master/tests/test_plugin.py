# -*- coding: UTF-8 -*-
import json
from datetime import datetime

from mock import call, create_autospec
import pytest
import mock
import os
from pytest_robin import plugin
from pytest_robin.conftest import ConfigManager
from pytest_robin.plugin import PyRobinReportPlugin, SerivceVersion
from pylclient.restapi.client import RestClient as APIClient
import api.proto.servicediscoveryctserv.servicediscoveryctserv_pb2 as proto
import api.proto.remotecoretestservice.remotecoretestservice_pb2 as rproto

pytest_plugins = "pytester"

ASSIGN_USER_ID = 3
FAKE_NOW = datetime(2015, 1, 31, 19, 5, 42)
MILESTONE_NAME = "unitest-milestone"
MILESTONE_ID = 5
PROJECT_ID = 4
ROBIN_CFG = """
[TESTRUN]
assignedto_id = 1
project_id = 2
suite_id = 3
joburl=https://prf.jenkins.com/pytest-robin/104/
dc=FR6
sversion=78.2.1
test_type=FUNC_JENKINS
"""
PYTEST_FILE_ROBIN = """
    from pytest_robin.plugin import pyrobin

    @pyrobin.case('C1234', 'C5678')
    @pyrobin.defect('PF-418', 'PF-517')
    def test_func():
        pass

    @pyrobin.case('C8765', 'C4321')
    @pyrobin.defect('PF-418', 'PF-517')
    def test_other_func():
        pass

    @pyrobin.case(name='test login')
    @pyrobin.defect('PF-418', 'PF-517')
    def test_name_func():
        pass
"""
PYTEST_FILE = """
    def test_func():
        pass

    def test_other_func():
        pass

    def test_name_func():
        pass
"""
SUITE_ID = 1
TR_ID = 2
TR_NAME = "unitest_test_run"
TESTPLAN = {
    "id": 58,
    "is_completed": False,
    "entries": [{
        "id": "ce2f3c8f-9899-47b9-a6da-db59a66fb794",
        "name": "Test Run 5/23/2017",
        "runs": [{
            "id": 59,
            "name": "Test Run 5/23/2017",
            "is_completed": False,
        }]
    }, {
        "id": "084f680c-f87a-402e-92be-d9cc2359b9a7",
        "name": "Test Run 5/23/2017",
        "runs": [{
            "id": 60,
            "name": "Test Run 5/23/2017",
            "is_completed": True,
        }]
    }, {
        "id": "775740ff-1ba3-4313-a9df-3acd9d5ef967",
        "name": "Test Run 5/23/2017",
        "runs": [{
            "id": 61,
            "is_completed": False,
        }]
    }]
}

CUSTOM_COMMENT = "This is custom comment"


class MockSerivceVersion:
    def __init__(self):
        pass

    def get_sversion(self, *argv):
        return "0.0.0"


class MockSession:
    def __init__(self):
        self.name = "temp"


class Config:

    def __init__(self):
        pass

    def getoption(self, params):
        if params == '--tr-test-id':
            return 'Hello'
        if params == "--tr-project-id":
            return '2'
        if params == "tr-demo-id":
            return 'MAX'


@pytest.fixture
def api_client():
    spec = create_autospec(APIClient)
    spec.get_error = APIClient.get_error  # don't mock get_error
    spec.headers = {'content-type': 'application/json'}
    return spec


@pytest.fixture
def tr_plugin(request, api_client):
    config_manager = ConfigManager(os.path.join(os.path.dirname(os.path.abspath(__file__)), "cfg", "robin-test.cfg"),
                                   request.config)
    return PyRobinReportPlugin(api_client, config_manager)


@pytest.fixture
def pytest_test_items(testdir):
    testdir.makepyfile(PYTEST_FILE_ROBIN)
    return [item for item in testdir.getitems(PYTEST_FILE_ROBIN) if item.name != '']


@pytest.fixture
def pytest_test_items_no_marker(testdir):
    testdir.makepyfile(ROBIN_CFG)
    return [item for item in testdir.getitems(PYTEST_FILE) if item.name != '']


def test_pytest_runtest_call(request, api_client, pytest_test_items, testdir):
    config_manager = ConfigManager(os.path.join(os.path.dirname(os.path.abspath(__file__)), "cfg", "robin-test.cfg"),
                                   request.config)
    tr_plugin = PyRobinReportPlugin(api_client, config_manager)

    # --------------------------------
    # This part of code is a little tricky: it fakes the execution of pytest_runtest_call (generator)
    # by artificially send a stub object (Outcome)
    class Outcome:
        def __init__(self):
            testdir.makepyfile(PYTEST_FILE_ROBIN)
            self.result = testdir.runpytest()
            setattr(self.result, "when", "call")
            setattr(self.result, "longrepr", "An error")
            setattr(self.result, "outcome", "failed")
            setattr(self.result, "sections", [("hello", "world")])
            self.result.duration = 2

        def get_result(self):
            return self.result

    outcome = Outcome()
    f = tr_plugin.pytest_runtest_call(pytest_test_items[0])
    f.send(None)
    try:
        f.send(outcome)
    except StopIteration:
        pass


def test_pytest_runtest_makereport(request, api_client, pytest_test_items, testdir):
    config_manager = ConfigManager(os.path.join(os.path.dirname(os.path.abspath(__file__)), "cfg", "robin-test.cfg"),
                                   request.config)
    tr_plugin = PyRobinReportPlugin(api_client, config_manager)

    # --------------------------------
    # This part of code is a little tricky: it fakes the execution of pytest_runtest_makereport (generator)
    # by artificially send a stub object (Outcome)
    class Outcome:
        def __init__(self):
            testdir.makepyfile(PYTEST_FILE_ROBIN)
            self.result = testdir.runpytest()
            setattr(self.result, "when", "call")
            setattr(self.result, "longrepr", "An error")
            setattr(self.result, "outcome", "failed")
            setattr(self.result, "sections", [("hello", "world")])
            self.result.duration = 2

        def get_result(self):
            return self.result

    outcome = Outcome()
    f = tr_plugin.pytest_runtest_makereport(pytest_test_items[0], None)
    f.send(None)
    try:
        f.send(outcome)
    except StopIteration:
        pass


def test_pytest_runtest_makereport_no_marker(request, api_client, pytest_test_items_no_marker, testdir):
    config_manager = ConfigManager(os.path.join(os.path.dirname(os.path.abspath(__file__)), "cfg", "robin-test.cfg"),
                                   request.config)
    tr_plugin = PyRobinReportPlugin(api_client, config_manager)

    # --------------------------------
    # This part of code is a little tricky: it fakes the execution of pytest_runtest_makereport (generator)
    # by artificially send a stub object (Outcome)
    class Outcome:
        def __init__(self):
            testdir.makepyfile(PYTEST_FILE)
            self.result = testdir.runpytest()
            setattr(self.result, "when", "call")
            setattr(self.result, "longrepr", "An error")
            setattr(self.result, "outcome", "failed")
            setattr(self.result, "sections", [("hello", "world")])
            self.result.duration = 2

        def get_result(self):
            return self.result

    outcome = Outcome()
    f = tr_plugin.pytest_runtest_makereport(pytest_test_items_no_marker[0])
    f.send(None)
    try:
        f.send(outcome)
    except StopIteration:
        pass


def test_pytest_runtest_call_no_marker(request, api_client, pytest_test_items_no_marker, testdir):
    config_manager = ConfigManager(os.path.join(os.path.dirname(os.path.abspath(__file__)), "cfg", "robin-test.cfg"),
                                   request.config)
    tr_plugin = PyRobinReportPlugin(api_client, config_manager)

    # --------------------------------
    # This part of code is a little tricky: it fakes the execution of pytest_runtest_makereport (generator)
    # by artificially send a stub object (Outcome)
    class Outcome:
        def __init__(self):
            testdir.makepyfile(PYTEST_FILE)
            self.result = testdir.runpytest()
            setattr(self.result, "when", "call")
            setattr(self.result, "longrepr", "An error")
            setattr(self.result, "outcome", "failed")
            setattr(self.result, "sections", [("hello", "world")])
            self.result.duration = 2

        def get_result(self):
            return self.result

    outcome = Outcome()
    f = tr_plugin.pytest_runtest_call(pytest_test_items_no_marker[0])
    f.send(None)
    try:
        f.send(outcome)
    except StopIteration:
        pass


def test_pytest_runtest_makereport_no_marker(request, api_client, pytest_test_items, testdir):
    config_manager = ConfigManager(os.path.join(os.path.dirname(os.path.abspath(__file__)), "cfg", "robin-test.cfg"),
                                   request.config)
    tr_plugin = PyRobinReportPlugin(api_client, config_manager)

    # --------------------------------
    # This part of code is a little tricky: it fakes the execution of pytest_runtest_makereport (generator)
    # by artificially send a stub object (Outcome)
    class Outcome:
        def __init__(self):
            testdir.makepyfile(PYTEST_FILE)
            self.result = testdir.runpytest()
            setattr(self.result, "when", "call")
            setattr(self.result, "longrepr", "An error")
            setattr(self.result, "outcome", "failed")
            setattr(self.result, "sections", [("hello", "world")])
            self.result.duration = 2

        def get_result(self):
            return self.result

    outcome = Outcome()
    f = tr_plugin.pytest_runtest_makereport(pytest_test_items[0], None)
    f.send(None)
    try:
        f.send(outcome)
    except StopIteration:
        pass


def test_failed_outcome(tr_plugin):
    assert plugin.get_test_outcome('failed') == plugin.PYTEST_TO_ROBIN_STATUS['failed']


def test_successful_outcome(tr_plugin):
    passed_outcome = plugin.PYTEST_TO_ROBIN_STATUS['passed']
    assert plugin.get_test_outcome('passed') == passed_outcome


def test_error_outcome(tr_plugin):
    error_outcome = plugin.PYTEST_TO_ROBIN_STATUS['error']
    assert plugin.get_test_outcome('error') == error_outcome


def test_inprogress_outcome(tr_plugin):
    inprogress_outcome = plugin.PYTEST_TO_ROBIN_STATUS['inprogress']
    assert plugin.get_test_outcome('inprogress') == inprogress_outcome


def test_completed_outcome(tr_plugin):
    completed_outcome = plugin.PYTEST_TO_ROBIN_STATUS['completed']
    assert plugin.get_test_outcome('completed') == completed_outcome


def test_clean_test_ids():
    assert list(plugin.clean_test_ids(['C1234', 'C12345'])) == [1234, 12345]


def test_get_testrail_keys(pytest_test_items, testdir):
    items = plugin.get_testrail_keys(pytest_test_items)
    assert list(items[0][1]) == [1234, 5678]
    assert list(items[1][1]) == [8765, 4321]


@mock.patch('pytest_robin.plugin.SerivceVersion')
def test_session_start(get_sversion, request, api_client, pytest_test_items):
    mock_obj = MockSerivceVersion()
    get_sversion.return_value = mock_obj
    config_manager = ConfigManager(os.path.join(os.path.dirname(os.path.abspath(__file__)), "cfg", "robin-test.cfg"),
                                   request.config)
    my_plugin = PyRobinReportPlugin(api_client, config_manager)
    session = MockSession()
    my_plugin.pytest_sessionstart(session)
    assert my_plugin.payload.get("dcname") == "mini-stack"

@mock.patch('pytest_robin.plugin.SerivceVersion')
def test_session_start_invalid_test_type(get_sversion, request, api_client, pytest_test_items):
    mock_obj = MockSerivceVersion()
    get_sversion.return_value = mock_obj
    config_manager = ConfigManager(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                "cfg", "test-type_dummy.cfg"), request.config)
    my_plugin = PyRobinReportPlugin(api_client, config_manager)
    my_plugin.pytest_sessionstart(None)


@mock.patch('pytest_robin.plugin.SerivceVersion')
def test_session_start_kind_none(get_sversion, request, api_client, pytest_test_items):
    mock_obj = MockSerivceVersion()
    get_sversion.return_value = mock_obj
    config_manager = ConfigManager(os.path.join(os.path.dirname(os.path.abspath(__file__)), "cfg", "kind_dummy.cfg"),
                                   request.config)
    my_plugin = PyRobinReportPlugin(api_client, config_manager)
    my_plugin.pytest_sessionstart(None)


@mock.patch('pytest_robin.plugin.SerivceVersion')
def test_session_start_category_list(get_sversion, request, api_client, pytest_test_items):
    mock_obj = MockSerivceVersion()
    get_sversion.return_value = mock_obj
    config_manager = ConfigManager(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                "cfg", "test_category_list.cfg"), request.config)
    my_plugin = PyRobinReportPlugin(api_client, config_manager)
    my_plugin.pytest_sessionstart(None)


@mock.patch('pytest_robin.plugin.SerivceVersion')
def test_session_start_testrail_tr_ml_01(get_sversion, request, api_client, pytest_test_items):
    mock_obj = MockSerivceVersion()
    get_sversion.return_value = mock_obj
    config_manager = ConfigManager(os.path.join(os.path.dirname(os.path.abspath(__file__)), "cfg", "robin-test.cfg"),
                                   request.config)
    my_plugin = PyRobinReportPlugin(api_client, config_manager)
    my_plugin.pytest_sessionstart(None)


@mock.patch('pytest_robin.plugin.SerivceVersion')
def test_session_start_testrail_tr_ml_02(get_sversion, request, api_client, pytest_test_items):
    mock_obj = MockSerivceVersion()
    get_sversion.return_value = mock_obj
    config_manager = ConfigManager(os.path.join(os.path.dirname(os.path.abspath(__file__)), "cfg", "no_milestone_id.cfg"),
                                   request.config)
    my_plugin = PyRobinReportPlugin(api_client, config_manager)
    my_plugin.pytest_sessionstart(None)


def test_session_finish(request, api_client, pytest_test_items):
    config_manager = ConfigManager(os.path.join(os.path.dirname(os.path.abspath(__file__)), "cfg", "robin-test.cfg"),
                                   request.config)
    my_plugin = PyRobinReportPlugin(api_client, config_manager)
    api_client.get.return_value = [
        {"case_id": 1234}, {"case_id": 8765}
    ]
    session = MockSession()
    my_plugin.pytest_sessionfinish(session, None)


def test_logstart(request, api_client, pytest_test_items):
    config_manager = ConfigManager(os.path.join(os.path.dirname(os.path.abspath(__file__)), "cfg", "robin-test.cfg"),
                                   request.config)
    my_plugin = PyRobinReportPlugin(api_client, config_manager)
    api_client.get.return_value = [
        {"case_id": 1234}, {"case_id": 8765}
    ]
    print(pytest_test_items[0].__str__())
    my_plugin.pytest_runtest_call(pytest_test_items[0])


def test_update_execution_status(request, api_client, pytest_test_items):
    config_manager = ConfigManager(os.path.join(os.path.dirname(os.path.abspath(__file__)), "cfg", "robin-test.cfg"),
                                   request.config)
    my_plugin = PyRobinReportPlugin(api_client, config_manager)
    api_client.get.return_value = [
        {"case_id": 1234}, {"case_id": 8765}
    ]
    my_plugin.pytest_collection_modifyitems(None, None, pytest_test_items)
    my_plugin.pytest_runtest_makereport(pytest_test_items, None)


def test_runtest(request, api_client, pytest_test_items):
    config_manager = ConfigManager(os.path.join(os.path.dirname(os.path.abspath(__file__)), "cfg", "testrail_all.cfg"),
                                   request.config)
    my_plugin = PyRobinReportPlugin(api_client, config_manager)
    api_client.get.return_value = [
        {"case_id": 1234}, {"case_id": 8765}
    ]
    my_plugin.pytest_collection_modifyitems(None, None, pytest_test_items)
    my_plugin.pytest_runtest_call(pytest_test_items[0])


def test_runtest_custom_tag(request, api_client, pytest_test_items):
    config_manager = ConfigManager(os.path.join(os.path.dirname(os.path.abspath(__file__)), "cfg", "custom_tag.cfg"),
                                   request.config)
    my_plugin = PyRobinReportPlugin(api_client, config_manager)
    api_client.get.return_value = [
        {"case_id": 1234}, {"case_id": 8765}
    ]
    my_plugin.pytest_collection_modifyitems(None, None, pytest_test_items)
    my_plugin.pytest_runtest_call(pytest_test_items[0])


def test_runtest_custom_tag_all(request, api_client, pytest_test_items):
    config_manager = ConfigManager(os.path.join(os.path.dirname(os.path.abspath(__file__)), "cfg", "custom_all.cfg"),
                                   request.config)
    my_plugin = PyRobinReportPlugin(api_client, config_manager)
    api_client.get.return_value = [
        {"case_id": 1234}, {"case_id": 8765}
    ]
    my_plugin.pytest_collection_modifyitems(None, None, pytest_test_items)
    my_plugin.pytest_runtest_call(pytest_test_items[0])


def test_api_client_timeout(api_client):
    api_client.get.return_value = {"timeout": 50.0}
    api_client.get('/timeout', timeout='50')
    api_client.get.assert_called_with('/timeout', timeout='50')

    api_client.get('/timeout', timeout=50.0)
    api_client.get.assert_called_with('/timeout', timeout=50.0)

    api_client.get('/timeout', timeout=None)
    api_client.get.assert_called_with('/timeout', timeout=None)

    api_client.post_return_value = {"timeout": 50.0}
    api_client.post('/timeout', data={"body": "body"}, timeout='50')
    api_client.post.assert_called_with('/timeout', data={"body": "body"}, timeout='50')

    api_client.post('/timeout', data={"body": "body"}, timeout=50.0)
    api_client.post.assert_called_with('/timeout', data={"body": "body"}, timeout=50.0)

    api_client.post('/timeout', data={"body": "body"}, timeout=None)
    api_client.post.assert_called_with('/timeout', data={"body": "body"}, timeout=None)


def test_logstart_fail(request, api_client, pytest_test_items):
    config_manager = ConfigManager(os.path.join(os.path.dirname(os.path.abspath(__file__)), "cfg", "robin-test.cfg"),
                                   request.config)
    my_plugin = PyRobinReportPlugin(api_client, config_manager)
    api_client.get.return_value = [
        {"case_id": 1234}, {"case_id": 8765}
    ]
    print(pytest_test_items[0].__str__())
    my_plugin.pytest_runtest_call(pytest_test_items[0])


@mock.patch('pytest_robin.plugin.SerivceVersion')
def test_session_start_fail(get_sversion, request, api_client, pytest_test_items):
    mock_obj = MockSerivceVersion()
    get_sversion.return_value = mock_obj
    config_manager = ConfigManager(os.path.join(os.path.dirname(os.path.abspath(__file__)), "cfg", "robin-test.cfg"),
                                   request.config)
    my_plugin = PyRobinReportPlugin(api_client, config_manager)
    api_client.get.return_value = [
        {"case_id": 1234}, {"case_id": 8765}
    ]
    my_plugin.pytest_sessionstart(None)


def test_session_finish_fail(request, api_client, pytest_test_items):
    config_manager = ConfigManager(os.path.join(os.path.dirname(os.path.abspath(__file__)), "cfg", "robin-test.cfg"),
                                   request.config)
    my_plugin = PyRobinReportPlugin(api_client, config_manager)
    api_client.get.return_value = [
        {"case_id": 1234}, {"case_id": 8765}
    ]
    my_plugin.pytest_sessionfinish(None, None)


def test_configmanager_configfile():
    import os
    config = Config()
    config_manager = ConfigManager(os.path.join(os.path.dirname(os.path.abspath(__file__)), "cfg", "robin-test.cfg"),
                                   config)
    output = config_manager.getoption('tr-project-id', 'project_id', section='TESTRUN')
    assert output == '2'


def test_configmanager_params():
    config = Config()
    config_manager = ConfigManager("robin-test.cfg", config)
    output = config_manager.getoption('tr-test-id', 'test_id', section='TESTRUN')
    assert output == 'Hello'


def test_configmanager_default():
    config = Config()
    config_manager = ConfigManager("robin-test.cfg", config)
    output = config_manager.getoption('tr-demo-id', 'demo_id', section='TESTRUN', default='MAX')
    assert output == 'MAX'


# Service version class tests
def test_service_version_02():
    ser = SerivceVersion()
    res = ser.get_sversion("dlpsvc")
    assert res == "0.0.0"


@mock.patch("pylclient.servicediscovery.servicediscovery_rpc.Discovery.get_service_hosts")
@mock.patch("pytest_nsconfig.nsconfig.stack")
def test_service_version_03(stack, ser_hosts):
    stack.return_value = {
        "env": "ministack.local",
        "services": {
            "dlpsvc": {
                "hosts": [
                    {
                        "hostname": "dlpsvc01",
                        "proto": {
                            "dlpsvc": {
                            }
                        }
                    }
                ]
            }
        },
        "tenants": {
            "zeus": 1020
        }
    }
    ser_hosts.return_value = proto.HostList(
        hosts=[])
    ser = SerivceVersion()
    res = ser.get_sversion("dlpsvc")
    assert res == "0.0.0"


@mock.patch("pylclient.remoteexecute.remoteexecute_rpc.RemoteExecutionClient.execute")
@mock.patch("pylclient.servicediscovery.servicediscovery_rpc.Discovery.get_service_hosts")
@mock.patch("pytest_nsconfig.nsconfig.stack")
def test_service_version_04(stack, ser_hosts, run):
    stack.return_value = {
        "env": "ministack.local",
        "services": {
            "dlpsvc": {
                "hosts": [
                    {
                        "hostname": "dlpsvc01",
                        "proto": {
                            "dlpsvc": {
                            }
                        }
                    }
                ]
            }
        },
        "tenants": {
            "zeus": 1020
        }
    }
    ser_hosts.return_value = proto.HostList(
        hosts=[proto.HostInformation(environment="ministack.local",
                                     service="dlpsvc",
                                     hostname="dlpsvc01",
                                     port=8080)])
    run.return_value = rproto.CommandReply(result=None,
                                           exit_code=1, error_message="error")
    ser = SerivceVersion()
    res = ser.get_sversion("dlpsvc")
    assert res == "0.0.0"


@mock.patch("pylclient.remoteexecute.remoteexecute_rpc.RemoteExecutionClient.execute")
@mock.patch("pylclient.servicediscovery.servicediscovery_rpc.Discovery.get_service_hosts")
@mock.patch("pytest_nsconfig.nsconfig.stack")
def test_service_version_05(stack, ser_hosts, run):
    stack.return_value = {
        "env": "ministack.local",
        "services": {
            "dlpsvc": {
                "hosts": [
                    {
                        "hostname": "dlpsvc01",
                        "proto": {
                            "dlpsvc": {
                            }
                        }
                    }
                ]
            }
        },
        "tenants": {
            "zeus": 1020
        }
    }
    ser_hosts.return_value = proto.HostList(
        hosts=[proto.HostInformation(environment="ministack.local",
                                     service="dlpsvc",
                                     hostname="dlpsvc01",
                                     port=8080)])
    run.return_value = rproto.CommandReply(result="28.0.0\n",
                                           exit_code=0, error_message="")
    ser = SerivceVersion()
    res = ser.get_sversion("dlpsvc")
    assert res == "28.0.0"


@mock.patch("pylclient.remoteexecute.remoteexecute_rpc.RemoteExecutionClient.execute")
@mock.patch("pylclient.servicediscovery.servicediscovery_rpc.Discovery.get_service_hosts")
@mock.patch("pytest_nsconfig.nsconfig.stack")
def test_service_version_06(stack, ser_hosts, run):
    stack.return_value = {
        "env": "ministack.local",
        "services": {
            "dlpsvc": {
                "hosts": [
                    {
                        "hostname": "dlpsvc01",
                        "proto": {
                            "dlpsvc": {
                            }
                        }
                    }
                ]
            }
        },
        "tenants": {
            "zeus": 1020
        }
    }
    ser_hosts.return_value = proto.HostList(
        hosts=[proto.HostInformation(environment="ministack.local",
                                     service="dlpsvc",
                                     hostname="dlpsvc01",
                                     port=8080)])
    run.return_value = rproto.CommandReply(result="",
                                           exit_code=1, error_message="error")
    ser = SerivceVersion()
    res = ser.get_sversion("dlpsvc")
    assert res == "0.0.0"

@mock.patch("pylclient.servicediscovery.servicediscovery_rpc.Discovery.get_service_hosts", 
    side_effect=Exception('Test'))
@mock.patch("pytest_nsconfig.nsconfig.stack")
def test_service_version_07(stack, ser_hosts):
    stack.return_value = {}
    ser_hosts.return_value = {}
    ser = SerivceVersion()
    res = ser.get_sversion("dlpsvc")
    assert res == "0.0.0"

# Create metadata and testcases in testrail
def test_create_meta_01(testdir):
    testdir.makepyfile(PYTEST_FILE)
    result = testdir.runpytest('--robin', "--tr-env=localtest", '--tr-user-email=pdunna@netskope.com',
                               '--tr-project-id=2', '--tr-suite-id=2', '--tr-create-metadata',
                               '--tr-collect-format=yaml')
    assert result.ret == 0


def test_create_meta_02(testdir):
    testdir.makepyfile(PYTEST_FILE)
    result = testdir.runpytest('--robin', "--tr-env=localtest", '--tr-user-email=pdunna@netskope.com',
                               '--tr-project-id=2', '--tr-suite-id=2', '--tr-create-metadata',
                               '--tr-collect-format=json')
    assert result.ret == 0


def test_create_meta_03(testdir):
    testdir.makepyfile(PYTEST_FILE)
    result = testdir.runpytest('--robin', "--tr-env=localtest", '--tr-user-email=pdunna@netskope.com',
                               '--tr-project-id=2', '--tr-suite-id=2', '--tr-create-metadata',
                               '--tr-collect-format=csv')
    assert result.ret == 0


@mock.patch("pylclient.restapi.client.RestClient.post")
@mock.patch("pylclient.restapi.client.RestClient.get")
def test_create_cases_01(get, post, testdir):
    testdir.makepyfile(PYTEST_FILE)
    result = testdir.runpytest('--robin', "--tr-env=localtest", '--tr-user-email=pdunna@netskope.com',
                               '--tr-project-id=2', '--tr-suite-id=2', '--tr-create-metadata',
                               '--tr-collect-format=csv')
    testdir.makepyfile(PYTEST_FILE)
    get_var = json.dumps({"sections": [
        {
            "id": 87472,
            "suite_id": 266,
            "name": "Test Cases",
            "description": "dmeo",
            "parent_id": 0,
            "display_order": 1,
            "depth": 0
        },
        {
            "id": 90191,
            "suite_id": 266,
            "name": "test_create_cases_01.py",
            "description": "",
            "parent_id": 0,
            "display_order": 3,
            "depth": 0
        }
    ]})
    post_var = json.dumps({
        "action": "create_testrail_case",
        "payload": {
            "project_id": 2,
            "suite_id": 266,
            "section_id": 89966,
            "case": {
                "id": 1318560,
                "title": "testcase 01",
                "custom_summary": "summary demo 424242",
                "custom_steps": "step1, step2 4324234",
                "custom_expected": "as expected"
            }
        },
        "sections": [
            {
                "id": 87472,
                "suite_id": 266,
                "name": "Test Cases",
                "description": "dmeo",
                "parent_id": 0,
                "display_order": 1,
                "depth": 0
            },
            {
                "id": 90191,
                "suite_id": 266,
                "name": "test_create_cases_01.py",
                "description": "",
                "parent_id": 0,
                "display_order": 3,
                "depth": 0
            }]
    })
    from requests.models import Response
    get_response = Response()
    get_response.status_code = 200
    get_response._content = str.encode(get_var)

    post_response = Response()
    post_response.status_code = 200
    post_response._content = str.encode(post_var)

    get.return_value = get_response
    post.return_value = post_response
    result = testdir.runpytest('--robin', "--tr-env=localtest", '--tr-user-email=pdunna@netskope.com',
                               '--tr-project-id=2', '--tr-suite-id=2', '--tr-create-testcases',
                               '--tr-read-format=csv')
    assert result.ret == 0


@mock.patch("pylclient.restapi.client.RestClient.post")
@mock.patch("pylclient.restapi.client.RestClient.get")
def test_create_cases_02(get, post, testdir):
    testdir.makepyfile(PYTEST_FILE)
    get_var = json.dumps({"sections": [
        {
            "id": 87472,
            "suite_id": 266,
            "name": "Test Cases",
            "description": "dmeo",
            "parent_id": 0,
            "display_order": 1,
            "depth": 0
        },
        {
            "id": 90191,
            "suite_id": 266,
            "name": "test_create_cases_02.py",
            "description": "",
            "parent_id": 0,
            "display_order": 3,
            "depth": 0
        }
    ]})
    post_var = json.dumps({
        "action": "create_testrail_case",
        "payload": {
            "project_id": 2,
            "suite_id": 266,
            "section_id": 89966,
            "case": {
                "id": 1318560,
                "title": "testcase 01",
                "custom_summary": "summary demo 424242",
                "custom_steps": "step1, step2 4324234",
                "custom_expected": "as expected"
            }
        },
        "sections": [
            {
                "id": 87472,
                "suite_id": 266,
                "name": "Test Cases",
                "description": "dmeo",
                "parent_id": 0,
                "display_order": 1,
                "depth": 0
            },
            {
                "id": 90191,
                "suite_id": 266,
                "name": "test_create_cases_02.py",
                "description": "",
                "parent_id": 0,
                "display_order": 3,
                "depth": 0
            }]
    })
    from requests.models import Response
    get_response = Response()
    get_response.status_code = 200
    get_response._content = str.encode(get_var)

    post_response = Response()
    post_response.status_code = 200
    post_response._content = str.encode(post_var)

    get.return_value = get_response
    post.return_value = post_response
    result = testdir.runpytest('--robin', "--tr-env=localtest", '--tr-user-email=pdunna@netskope.com',
                               '--tr-project-id=2', '--tr-suite-id=2', '--tr-create-testcases',
                               '--tr-read-format=docstrings')
    assert result.ret == 0


@mock.patch("pylclient.restapi.client.RestClient.post")
@mock.patch("pylclient.restapi.client.RestClient.get")
def test_update_cases_01(get, post, testdir):
    testdir.makepyfile(PYTEST_FILE)
    result = testdir.runpytest('--robin', "--tr-env=localtest", '--tr-user-email=pdunna@netskope.com',
                               '--tr-project-id=2', '--tr-suite-id=2', '--tr-create-metadata',
                               '--tr-collect-format=csv')
    testdir.makepyfile(PYTEST_FILE)
    get_var = json.dumps({"sections": [
        {
            "id": 87472,
            "suite_id": 266,
            "name": "Test Cases",
            "description": "dmeo",
            "parent_id": 0,
            "display_order": 1,
            "depth": 0
        },
        {
            "id": 90191,
            "suite_id": 266,
            "name": "test_update_cases_01.py",
            "description": "",
            "parent_id": 0,
            "display_order": 3,
            "depth": 0
        }
    ],
        "cases": [
            {
                "id": 1318025,
                "title": "test_func",
                "section_id": 90191,
                "template_id": 1,
                "type_id": 3,
                "priority_id": 3,
                "milestone_id": "",
                "refs": "",
                "created_by": 282,
                "created_on": 1632401928,
                "updated_by": 282,
                "updated_on": 1632401928,
                "estimate": "",
                "estimate_forecast": "",
                "suite_id": 266,
                "display_order": 1,
                "is_deleted": 0,
                "custom_automation_type": 2,
                "custom_automatable": 1,
                "custom_testlink_id": "",
                "custom_automated": 1,
                "custom_globalsedemocase": "",
                "custom_solutiontestcaseowner": "",
                "custom_solutiontestcategory": "",
                "custom_solutiontestcustomer": "",
                "custom_saas": "",
                "custom_pdvcase": 2,
                "custom_deprecatedtestcase": False,
                "custom_ui_case": "",
                "custom_activity": "",
                "custom_browser": "",
                "custom_os": "",
                "custom_summary": "sampletests/tests/supported_plugins_demo/test_plugins.py::test_foo",
                "custom_preconds": "",
                "custom_steps": "NA",
                "custom_expected": "NA",
                "custom_steps_separated": "",
                "custom_mission": "",
                "custom_goals": ""
            },
            {
                "id": 1318026,
                "title": "test_other_func",
                "section_id": 90191,
                "template_id": 1,
                "type_id": 3,
                "priority_id": 3,
                "milestone_id": "",
                "refs": "",
                "created_by": 282,
                "created_on": 1632401933,
                "updated_by": 282,
                "updated_on": 1632401933,
                "estimate": "",
                "estimate_forecast": "",
                "suite_id": 266,
                "display_order": 2,
                "is_deleted": 0,
                "custom_automation_type": 2,
                "custom_automatable": 1,
                "custom_testlink_id": "",
                "custom_automated": 1,
                "custom_globalsedemocase": "",
                "custom_solutiontestcaseowner": "",
                "custom_solutiontestcategory": "",
                "custom_solutiontestcustomer": "",
                "custom_saas": "",
                "custom_pdvcase": 2,
                "custom_deprecatedtestcase": False,
                "custom_ui_case": "",
                "custom_activity": "",
                "custom_browser": "",
                "custom_os": "",
                "custom_summary": "sampletests/tests/supported_plugins_demo/test_plugins.py::test_bar",
                "custom_preconds": "",
                "custom_steps": "NA",
                "custom_expected": "NA",
                "custom_steps_separated": "",
                "custom_mission": "",
                "custom_goals": ""
            },
            {
                "id": 1318027,
                "title": "test_name_func",
                "section_id": 90191,
                "template_id": 1,
                "type_id": 3,
                "priority_id": 3,
                "milestone_id": "",
                "refs": "",
                "created_by": 282,
                "created_on": 1632401939,
                "updated_by": 282,
                "updated_on": 1632401939,
                "estimate": "",
                "estimate_forecast": "",
                "suite_id": 266,
                "display_order": 3,
                "is_deleted": 0,
                "custom_automation_type": 2,
                "custom_automatable": 1,
                "custom_testlink_id": "",
                "custom_automated": 1,
                "custom_globalsedemocase": "",
                "custom_solutiontestcaseowner": "",
                "custom_solutiontestcategory": "",
                "custom_solutiontestcustomer": "",
                "custom_saas": "",
                "custom_pdvcase": 2,
                "custom_deprecatedtestcase": False,
                "custom_ui_case": "",
                "custom_activity": "",
                "custom_browser": "",
                "custom_os": "",
                "custom_summary": "sampletests/tests/supported_plugins_demo/test_plugins.py::TestClass::test_buttons2",
                "custom_preconds": "",
                "custom_steps": "NA",
                "custom_expected": "NA",
                "custom_steps_separated": "",
                "custom_mission": "",
                "custom_goals": ""
            }]
    })
    post_var = json.dumps({
        "action": "update_testrail_case",
        "payload": {
            "project_id": 2,
            "suite_id": 266,
            "section_id": 89966,
            "case": {
                "id": 1318560,
                "title": "testcase 01",
                "custom_summary": "summary demo 424242",
                "custom_steps": "step1, step2 4324234",
                "custom_expected": "as expected"
            }
        },
        "sections": [
            {
                "id": 87472,
                "suite_id": 266,
                "name": "Test Cases",
                "description": "dmeo",
                "parent_id": 0,
                "display_order": 1,
                "depth": 0
            },
            {
                "id": 90191,
                "suite_id": 266,
                "name": "test_update_cases_01.py",
                "description": "",
                "parent_id": 0,
                "display_order": 3,
                "depth": 0
            }]
    })
    from requests.models import Response
    get_response = Response()
    get_response.status_code = 200
    get_response._content = str.encode(get_var)

    post_response = Response()
    post_response.status_code = 200
    post_response._content = str.encode(post_var)

    get.return_value = get_response
    post.return_value = post_response
    result = testdir.runpytest('--robin', "--tr-env=localtest", '--tr-user-email=pdunna@netskope.com',
                               '--tr-project-id=2', '--tr-suite-id=2', '--tr-update-testcases',
                               '--tr-read-format=csv')
    assert result.ret == 0


@mock.patch("pylclient.restapi.client.RestClient.post")
@mock.patch("pylclient.restapi.client.RestClient.get")
def test_update_cases_02(get, post, testdir):
    testdir.makepyfile(PYTEST_FILE)
    get_var = json.dumps({"sections": [
        {
            "id": 87472,
            "suite_id": 266,
            "name": "Test Cases",
            "description": "dmeo",
            "parent_id": 0,
            "display_order": 1,
            "depth": 0
        },
        {
            "id": 90191,
            "suite_id": 266,
            "name": "test_update_cases_02.py",
            "description": "",
            "parent_id": 0,
            "display_order": 3,
            "depth": 0
        }
    ],
        "cases": [
            {
                "id": 1318025,
                "title": "test_func",
                "section_id": 90191,
                "template_id": 1,
                "type_id": 3,
                "priority_id": 3,
                "milestone_id": "",
                "refs": "",
                "created_by": 282,
                "created_on": 1632401928,
                "updated_by": 282,
                "updated_on": 1632401928,
                "estimate": "",
                "estimate_forecast": "",
                "suite_id": 266,
                "display_order": 1,
                "is_deleted": 0,
                "custom_automation_type": 2,
                "custom_automatable": 1,
                "custom_testlink_id": "",
                "custom_automated": 1,
                "custom_globalsedemocase": "",
                "custom_solutiontestcaseowner": "",
                "custom_solutiontestcategory": "",
                "custom_solutiontestcustomer": "",
                "custom_saas": "",
                "custom_pdvcase": 2,
                "custom_deprecatedtestcase": False,
                "custom_ui_case": "",
                "custom_activity": "",
                "custom_browser": "",
                "custom_os": "",
                "custom_summary": "sampletests/tests/supported_plugins_demo/test_plugins.py::test_foo",
                "custom_preconds": "",
                "custom_steps": "NA",
                "custom_expected": "NA",
                "custom_steps_separated": "",
                "custom_mission": "",
                "custom_goals": ""
            },
            {
                "id": 1318026,
                "title": "test_other_func",
                "section_id": 90191,
                "template_id": 1,
                "type_id": 3,
                "priority_id": 3,
                "milestone_id": "",
                "refs": "",
                "created_by": 282,
                "created_on": 1632401933,
                "updated_by": 282,
                "updated_on": 1632401933,
                "estimate": "",
                "estimate_forecast": "",
                "suite_id": 266,
                "display_order": 2,
                "is_deleted": 0,
                "custom_automation_type": 2,
                "custom_automatable": 1,
                "custom_testlink_id": "",
                "custom_automated": 1,
                "custom_globalsedemocase": "",
                "custom_solutiontestcaseowner": "",
                "custom_solutiontestcategory": "",
                "custom_solutiontestcustomer": "",
                "custom_saas": "",
                "custom_pdvcase": 2,
                "custom_deprecatedtestcase": False,
                "custom_ui_case": "",
                "custom_activity": "",
                "custom_browser": "",
                "custom_os": "",
                "custom_summary": "sampletests/tests/supported_plugins_demo/test_plugins.py::test_bar",
                "custom_preconds": "",
                "custom_steps": "NA",
                "custom_expected": "NA",
                "custom_steps_separated": "",
                "custom_mission": "",
                "custom_goals": ""
            },
            {
                "id": 1318027,
                "title": "test_name_func",
                "section_id": 90191,
                "template_id": 1,
                "type_id": 3,
                "priority_id": 3,
                "milestone_id": "",
                "refs": "",
                "created_by": 282,
                "created_on": 1632401939,
                "updated_by": 282,
                "updated_on": 1632401939,
                "estimate": "",
                "estimate_forecast": "",
                "suite_id": 266,
                "display_order": 3,
                "is_deleted": 0,
                "custom_automation_type": 2,
                "custom_automatable": 1,
                "custom_testlink_id": "",
                "custom_automated": 1,
                "custom_globalsedemocase": "",
                "custom_solutiontestcaseowner": "",
                "custom_solutiontestcategory": "",
                "custom_solutiontestcustomer": "",
                "custom_saas": "",
                "custom_pdvcase": 2,
                "custom_deprecatedtestcase": False,
                "custom_ui_case": "",
                "custom_activity": "",
                "custom_browser": "",
                "custom_os": "",
                "custom_summary": "sampletests/tests/supported_plugins_demo/test_plugins.py::TestClass::test_buttons2",
                "custom_preconds": "",
                "custom_steps": "NA",
                "custom_expected": "NA",
                "custom_steps_separated": "",
                "custom_mission": "",
                "custom_goals": ""
            }]
    })
    post_var = json.dumps({
        "action": "update_testrail_case",
        "payload": {
            "project_id": 2,
            "suite_id": 266,
            "section_id": 89966,
            "case": {
                "id": 1318560,
                "title": "testcase 01",
                "custom_summary": "summary demo 424242",
                "custom_steps": "step1, step2 4324234",
                "custom_expected": "as expected"
            }
        },
        "sections": [
            {
                "id": 87472,
                "suite_id": 266,
                "name": "Test Cases",
                "description": "dmeo",
                "parent_id": 0,
                "display_order": 1,
                "depth": 0
            },
            {
                "id": 90191,
                "suite_id": 266,
                "name": "test_update_cases_02.py",
                "description": "",
                "parent_id": 0,
                "display_order": 3,
                "depth": 0
            }]
    })
    from requests.models import Response
    get_response = Response()
    get_response.status_code = 200
    get_response._content = str.encode(get_var)

    post_response = Response()
    post_response.status_code = 200
    post_response._content = str.encode(post_var)

    get.return_value = get_response
    post.return_value = post_response
    result = testdir.runpytest('--robin', "--tr-env=localtest", '--tr-user-email=pdunna@netskope.com',
                               '--tr-project-id=2', '--tr-suite-id=2', '--tr-update-testcases',
                               '--tr-read-format=docstrings')
    assert result.ret == 0


@mock.patch("pylclient.restapi.client.RestClient.post")
@mock.patch("pylclient.restapi.client.RestClient.get")
def test_update_cases_03(get, post, testdir):
    testdir.makepyfile(PYTEST_FILE)
    result = testdir.runpytest('--robin', "--tr-env=localtest", '--tr-user-email=pdunna@netskope.com',
                               '--tr-project-id=2', '--tr-suite-id=2', '--tr-create-metadata',
                               '--tr-collect-format=json')
    testdir.makepyfile(PYTEST_FILE)
    get_var = json.dumps({"sections": [
        {
            "id": 87472,
            "suite_id": 266,
            "name": "Test Cases",
            "description": "dmeo",
            "parent_id": 0,
            "display_order": 1,
            "depth": 0
        },
        {
            "id": 90191,
            "suite_id": 266,
            "name": "test_update_cases_03.py",
            "description": "",
            "parent_id": 0,
            "display_order": 3,
            "depth": 0
        }
    ],
        "cases": [
            {
                "id": 1318025,
                "title": "test_func",
                "section_id": 90191,
                "template_id": 1,
                "type_id": 3,
                "priority_id": 3,
                "milestone_id": "",
                "refs": "",
                "created_by": 282,
                "created_on": 1632401928,
                "updated_by": 282,
                "updated_on": 1632401928,
                "estimate": "",
                "estimate_forecast": "",
                "suite_id": 266,
                "display_order": 1,
                "is_deleted": 0,
                "custom_automation_type": 2,
                "custom_automatable": 1,
                "custom_testlink_id": "",
                "custom_automated": 1,
                "custom_globalsedemocase": "",
                "custom_solutiontestcaseowner": "",
                "custom_solutiontestcategory": "",
                "custom_solutiontestcustomer": "",
                "custom_saas": "",
                "custom_pdvcase": 2,
                "custom_deprecatedtestcase": False,
                "custom_ui_case": "",
                "custom_activity": "",
                "custom_browser": "",
                "custom_os": "",
                "custom_summary": "sampletests/tests/supported_plugins_demo/test_plugins.py::test_foo",
                "custom_preconds": "",
                "custom_steps": "NA",
                "custom_expected": "NA",
                "custom_steps_separated": "",
                "custom_mission": "",
                "custom_goals": ""
            },
            {
                "id": 1318026,
                "title": "test_other_func",
                "section_id": 90191,
                "template_id": 1,
                "type_id": 3,
                "priority_id": 3,
                "milestone_id": "",
                "refs": "",
                "created_by": 282,
                "created_on": 1632401933,
                "updated_by": 282,
                "updated_on": 1632401933,
                "estimate": "",
                "estimate_forecast": "",
                "suite_id": 266,
                "display_order": 2,
                "is_deleted": 0,
                "custom_automation_type": 2,
                "custom_automatable": 1,
                "custom_testlink_id": "",
                "custom_automated": 1,
                "custom_globalsedemocase": "",
                "custom_solutiontestcaseowner": "",
                "custom_solutiontestcategory": "",
                "custom_solutiontestcustomer": "",
                "custom_saas": "",
                "custom_pdvcase": 2,
                "custom_deprecatedtestcase": False,
                "custom_ui_case": "",
                "custom_activity": "",
                "custom_browser": "",
                "custom_os": "",
                "custom_summary": "sampletests/tests/supported_plugins_demo/test_plugins.py::test_bar",
                "custom_preconds": "",
                "custom_steps": "NA",
                "custom_expected": "NA",
                "custom_steps_separated": "",
                "custom_mission": "",
                "custom_goals": ""
            },
            {
                "id": 1318027,
                "title": "test_name_func",
                "section_id": 90110,
                "template_id": 1,
                "type_id": 3,
                "priority_id": 3,
                "milestone_id": "",
                "refs": "",
                "created_by": 282,
                "created_on": 1632401939,
                "updated_by": 282,
                "updated_on": 1632401939,
                "estimate": "",
                "estimate_forecast": "",
                "suite_id": 266,
                "display_order": 3,
                "is_deleted": 0,
                "custom_automation_type": 2,
                "custom_automatable": 1,
                "custom_testlink_id": "",
                "custom_automated": 1,
                "custom_globalsedemocase": "",
                "custom_solutiontestcaseowner": "",
                "custom_solutiontestcategory": "",
                "custom_solutiontestcustomer": "",
                "custom_saas": "",
                "custom_pdvcase": 2,
                "custom_deprecatedtestcase": False,
                "custom_ui_case": "",
                "custom_activity": "",
                "custom_browser": "",
                "custom_os": "",
                "custom_summary": "sampletests/tests/supported_plugins_demo/test_plugins.py::TestClass::test_buttons2",
                "custom_preconds": "",
                "custom_steps": "NA",
                "custom_expected": "NA",
                "custom_steps_separated": "",
                "custom_mission": "",
                "custom_goals": ""
            }]
    })
    post_var = json.dumps({
        "action": "update_testrail_case",
        "payload": {
            "project_id": 2,
            "suite_id": 266,
            "section_id": 89966,
            "case": {
                "id": 1318560,
                "title": "testcase 01",
                "custom_summary": "summary demo 424242",
                "custom_steps": "step1, step2 4324234",
                "custom_expected": "as expected"
            }
        },
        "sections": [
            {
                "id": 87472,
                "suite_id": 266,
                "name": "Test Cases",
                "description": "dmeo",
                "parent_id": 0,
                "display_order": 1,
                "depth": 0
            },
            {
                "id": 90191,
                "suite_id": 266,
                "name": "test_update_cases_03.py",
                "description": "",
                "parent_id": 0,
                "display_order": 3,
                "depth": 0
            }]
    })
    from requests.models import Response
    get_response = Response()
    get_response.status_code = 200
    get_response._content = str.encode(get_var)

    post_response = Response()
    post_response.status_code = 200
    post_response._content = str.encode(post_var)

    get.return_value = get_response
    post.return_value = post_response
    result = testdir.runpytest('--robin', "--tr-env=localtest", '--tr-user-email=pdunna@netskope.com',
                               '--tr-project-id=2', '--tr-suite-id=2', '--tr-update-testcases',
                               '--tr-read-format=json')
    assert result.ret == 0
