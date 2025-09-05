"""
.. :module:: pytest_robin.conftest.py
   :platform: Linux
   :synopsis: conftest

   :copyright: (c) 2021 Netskope, Inc. All rights reserved.
"""
import logging
import os
import sys

from pylclient.restapi.client import RestClient as APIClient

from .auth import get_token
from .classifiers import Env
from .plugin import PyRobinCreatePlugin, PyRobinReportPlugin

logger = logging.getLogger(__name__)


if sys.version_info.major == 2:
    # python2
    import ConfigParser as configparser
else:
    # python3
    import configparser

def get_test_category_choices():
    output_list = []
    test_category_choices = ['pdv', 'regression', 'feature', 'solution', 'smoke', 'bat', 'sanity', 'tss']
    introspection_choices = ['forensic', 'orig_file']
    output_list.extend([*test_category_choices, *introspection_choices])
    for category in test_category_choices:
        td_prefix = 'td_' + category
        forensic_prefix = introspection_choices[0] + '_' + category
        orig_file_prefix = introspection_choices[1] + '_' + category
        output_list.extend([td_prefix, forensic_prefix, orig_file_prefix])
    return output_list

def pytest_addoption(parser):
    """
    pytest options
    :param parser:
    :return:
    """
    group = parser.getgroup('robin')
    group.addoption(
        '--robin',
        action='store_true',
        help='Create and update testruns with Robin'
    )
    group.addoption(
        '--tr-config',
        action='store',
        default='robin.cfg',
        help='Path to the config file containing information about the Robin server (defaults to robin.cfg)'
    )
    group.addoption(
        '--tr-env',
        action='store',
        type=str,
        help='Robin environment to which data need to be sent, '
             '"localtest" - Used for testing/evaluating features implemented on robin,'
             '"nonprod" - Send test results ran on local/custom stacks,'
             '"prod" - Send test results ran on production stacks'
    )
    group.addoption(
        '--tr-user-email',
        action='store',
        dest='user-email',
        type=str,
        help='User email to communicate with robin.'
    )
    group.addoption(
        '--tr-timeout',
        action='store',
        help='Set timeout for connecting to Robin server'
    )
    group.addoption(
        '--tr-testsuite',
        action='store',
        dest='testsuite',
        type=str,
        help='TestSuite name'
    )
    group.addoption(
        '--tr-project-id',
        action='store',
        help='ID of the testrail project(config file: project_id in TESTRUN section)'
    )
    group.addoption(
        '--tr-suite-id',
        action='store',
        help='ID of the testrail testsuite(config file: suite_id in TESTRUN section)'
    )
    group.addoption(
        '--tr-testrun-name',
        action='store',
        default=None,
        help='Name given to testrun, that appears in TestRail and Robin '
             '(config file: testrun_name in TESTRUN section)'
    )
    group.addoption(
        '--tr-testrun-id',
        action='store',
        default=None,
        help='id given to testrun, that appears in TestRail and Robin '
             '(config file: testrun_id in TESTRUN section)'
    )
    group.addoption(
        '--tr-milestone-name',
        action='store',
        default=None,
        help='Name given to milestone, that appears in TestRail and Robin '
             '(config file: milestone_name in TESTRUN section)'
    )
    group.addoption(
        '--tr-milestone-id',
        action='store',
        default=None,
        help='id given to milestone, that appears in TestRail and Robin '
             '(config file: milestone_id in TESTRUN section)'
    )
    group.addoption(
        '--tr-testplan-id',
        action='store',
        default=None,
        help='id given to testplan, that appears in TestRail and Robin '
             '(config file: testplan_id in TESTRUN section)'
    )
    group.addoption(
        '--tr-joburl',
        action='store',
        dest='joburl',
        type=str,
        help='Jenkins job url that is used to trigger the run.'
    )
    group.addoption(
        '--tr-dc',
        action='store',
        dest='dc',
        type=str,
        default=None,
        help='Details of datacenter on which tests are getting triggered.'
             'If commandline argument "--stack" is passed, it takes precedence over this.'
    )
    group.addoption(
        '--tr-component',
        action='store',
        dest='component',
        type=str,
        default=None,
        help='Component under test. example -(dlpsvc)'
    )
    group.addoption(
        '--tr-kind',
        action='store',
        dest='kind',
        type=str,
        help='kind of tests that are being executed. '
             'Enter from this list - [functional, performance]'
    )
    group.addoption(
        '--tr-test-type',
        action='store',
        dest='test_type',
        type=str,
        help='Type of tests that are being executed. '
             'Enter from this list - [unittest, component, integration, end-to-end]'
    )
    group.addoption(
        '--tr-slack-channel',
        action='store',
        dest='slack_channel',
        type=str,
        help='Slack channel name to where robin notification are redirected.'
             'Can provide one or more of channels, separated by comma.'
    )
    group.addoption(
        '--tr-service-version',
        action='store',
        dest='service_version',
        type=str,
        default=None,
        help='Service/Component under test build and version number (example: 1.develop-79.0.0.567)'
    )
    group.addoption(
        '--tr-release-version',
        action='store',
        dest='release_version',
        type=str,
        default=None,
        help='Product release version(example: 79.0.0)'
    )
    group.addoption(
        '--tr-service-tag',
        action='store',
        dest='service_tag',
        choices=["release", "change_management", "pre_check", "post_check", "ccm_testing"],
        default=None,
        help='Service tag for PDVs, accepts either "release", "change_management", '
             '"ccm_testing", "pre_check" or "post_check"'
    )
    group.addoption(
        '--tr-custom-tag',
        action='store',
        dest='custom_tag',
        choices=['mpas', 'dpas', 'mp', 'dp'],
        default=None,
        help='Custom tag for PDVs, accepts "mpas","dpas", "mp" or "dp"'
    )
    group.addoption(
        '--tr-test-categories',
        action='store',
        dest='test_categories',
        nargs='*',
        choices=get_test_category_choices(),
        help='Category the tests fall under. One or more of [pdv, regression, feature, '
             'solution, smoke, bat, sanity, tss, forensic, orig_file] or with td_, forensic_, '
             'orig_file_ prefixed list, separated by space.'
    )
    group.addoption(
        '--tr-script-version',
        action='store',
        dest='script_version',
        type=str,
        default="1.0.0",
        help='Provide which version of the test script your running.'
    )
    group.addoption(
        '--tr-create-metadata',
        action='store_true',
        dest='create_metadata',
        help='Create testcases meta data using test function definitions'
    )
    group.addoption(
        "--tr-collect-format",
        action="store",
        default='csv',
        dest='collect_format',
        help="Saves collected test items in the specified format [yaml, json, csv], default csv",
    )
    group.addoption(
        '--tr-create-testcases',
        action='store_true',
        dest='create_testcases',
        help='Create test cases in Testrail'
    )
    group.addoption(
        '--tr-update-testcases',
        action='store_true',
        dest='update_testcases',
        help='Update test cases in Testrail'
    )
    group.addoption(
        "--tr-read-format",
        action="store",
        default='docstrings',
        dest='read_format',
        help="Saves collected test items in the specified format [yaml, json, csv, docstrings], default docstrings",
    )

    group.addoption(
        "--tr-slack-notify-level",
        action="store",
        choices=['error', 'warn', 'all'],
        dest='slack_notify_level',
        help="Robin and testrail statuses to opt in for slack notification ['error', 'warn', 'all']",
    )

    group.addoption(
        "--tr-disable-testrail-notifications",
        action="store",
        dest='disable_testrail',
        type=str_to_bool,
        help="Opts out of testrail slack notifications when set to true",
    )
    
    group.addoption(
        "--tr-slack-notes",
        action="store",
        dest='notes',
        help="Add notes in slack notification",
    )

def str_to_bool(value):
    """Convert a string to bool"""
    if isinstance(value, bool):
        return value
    if value.lower() in {'false', '0', 'no', 'n', 'f'}:
        return False
    elif value.lower() in {'true', '1', 'yes', 'y', 't'}:
        return True
    else:
        raise ValueError(f'Invalid boolean value: {value}')

def pytest_configure(config):
    """
    Plugin config initialization
    :param config:
    :return:
    """
    logger.info("Entered robin pytest_configure method.")
    config.addinivalue_line("markers", "pyrobin(ids=ids, name=name): mark testcase for robin reporting")

    if config.getoption('--robin'):
        if config.getoption('--tr-create-testcases') or config.getoption('--tr-update-testcases') \
                or config.getoption('--tr-create-metadata'):
            config.option.collectonly = True
        collect_format = config.getoption('--tr-collect-format') if config.option.create_metadata else None
        cfg_file_path = config.getoption('--tr-config')
        config_manager = ConfigManager(cfg_file_path, config)
        robin_env = config_manager.getoption('tr-env', 'env', 'API')
        if not Env.has_name(robin_env.upper()):
            logger.warning(f"Provided robin env '{robin_env}' did not match classifier list '{Env.list()}'")
            raise Exception("Provided robin env '{}' did not match classifier list {}.".format(robin_env, Env.list()))
        else:
            robin_url = Env.get_vlaue(robin_env.upper())
        client = APIClient(robin_url,
                           port=443,
                           headers={
                               "content-type": "application/json",
                               "Authorization": get_token(),
                               "x-client-version": "5.0.0"},
                           timeout=config_manager.getoption('tr-timeout', 'timeout', 'API'),
                           verify=True)
        if config.option.create_testcases or config.option.create_metadata or config.option.update_testcases:
            config.pluginmanager.register(
                PyRobinCreatePlugin(client, config_manager, collect_format=collect_format),
                # Name of plugin instance (allow to be used by other plugins)
                name="pytest-robin-create-instance"
            )
        else:
            config.pluginmanager.register(
                PyRobinReportPlugin(client, config_manager),
                # Name of plugin instance (allow to be used by other plugins)
                name="pytest-robin-instance"
            )


class ConfigManager(object):
    """
    Configuration manager
    """
    def __init__(self, cfg_file_path, config):
        """
        Handles retrieving configuration values. Config options set in
        flags are given preference over options set in the config file.

        :param cfg_file_path: Path to the config file containing information about the Robin server.
        :type cfg_file_path: str or None
        :param config: Config object containing commandline flag options.
        :type config: _pytest.config.Config
        """
        logger.info("Creating ConfigManger instance.")
        self.cfg_file = None
        if os.path.isfile(cfg_file_path) or os.path.islink(cfg_file_path):
            self.cfg_file = configparser.ConfigParser()
            self.cfg_file.read(cfg_file_path)

        self.config = config

    def getoption(self, flag, cfg_name, section=None, is_bool=False, default=None):
        """
        Get config options
        :param flag:
        :param cfg_name:
        :param section:
        :param is_bool:
        :param default:
        :return:
        """
        logger.info("Entered getoption method.")
        # priority: cli > config file > default

        # 1. return cli option (if set)
        value = self.config.getoption('--{}'.format(flag))
        if value is not None:
            return value

        # 2. return default if not config file path is specified
        if section is None or self.cfg_file is None:
            return default

        if self.cfg_file.has_option(section, cfg_name):
            # 3. return config file value
            return self.cfg_file.getboolean(section, cfg_name) if is_bool else self.cfg_file.get(section, cfg_name)
        else:
            # 4. if entry not found in config file
            return default
