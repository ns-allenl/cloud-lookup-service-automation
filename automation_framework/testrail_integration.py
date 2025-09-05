import pytest
import logging
import requests
import base64
import os
import configparser
from typing import Dict, List
from datetime import datetime
import json
import warnings

# Suppress SSL warnings globally for this module
try:
    import urllib3
    urllib3.disable_warnings()
    from urllib3.exceptions import InsecureRequestWarning
    warnings.filterwarnings('ignore', category=InsecureRequestWarning)
except ImportError:
    pass

logger = logging.getLogger(__name__)

# TestRail status mapping
# Based on actual TestRail API response:
# 1: Passed, 2: Blocked, 3: Untested, 4: Retest, 5: Failed, 6: Need Info, 7: Skipped
TESTRAIL_STATUS = {
    "passed": 1,
    "failed": 5,
    "skipped": 7,
    "error": 5,
}


class SlackNotifier:
# Keep it for the future
    def __init__(self, webhook_url: str = None, channel: str = None):
        self.webhook_url = webhook_url or os.getenv('SLACK_WEBHOOK_URL')
        self.channel = channel
        
    def send_notification(self, title: str, summary: Dict, details: str = ""):
        """Send test results to Slack"""
        if not self.webhook_url:
            logger.warning("Slack webhook URL not configured, skipping notification")
            return
            
        # Determine color based on results
        color = "good" if summary['failed'] == 0 else "danger"
        
        # Create message
        fields = [
            {
                "title": "Total Tests",
                "value": str(summary['total']),
                "short": True
            },
            {
                "title": "Passed",
                "value": str(summary['passed']),
                "short": True
            },
            {
                "title": "Failed", 
                "value": str(summary['failed']),
                "short": True
            },
            {
                "title": "Skipped",
                "value": str(summary['skipped']),
                "short": True
            }
        ]
        
        if summary.get('test_run_url'):
            fields.append({
                "title": "TestRail Run",
                "value": f"<{summary['test_run_url']}|View in TestRail>",
                "short": False
            })
        
        payload = {
            "channel": self.channel,
            "attachments": [
                {
                    "color": color,
                    "title": title,
                    "fields": fields,
                    "footer": "CloudLookup Automation",
                    "ts": int(datetime.now().timestamp())
                }
            ]
        }
        
        if details:
            payload["attachments"][0]["text"] = details
        
        try:
            response = requests.post(self.webhook_url, json=payload, timeout=10)
            response.raise_for_status()
            logger.info("Slack notification sent successfully")
        except Exception as e:
            logger.error(f"Failed to send Slack notification: {e}")


class pyrobin:
    """
    TestRail test case markers
    """
    
    @staticmethod
    def case(*ids, name=None):
        """
        Mark test case with TestRail IDs
        
        Usage:
        @pyrobin.case('C123', 'C12345')
        @pyrobin.case('C123', name="Test Name")
        
        :param ids: TestRail case IDs
        :param name: Custom test case name
        :return: pytest.mark
        """
        return pytest.mark.testrail(ids=ids, name=name)
    
    @staticmethod 
    def defect(*defect_ids):
        """
        Mark defect IDs
        
        Usage:
        @pyrobin.defect('PF-513', 'BR-3255')
        
        :param defect_ids: Defect IDs
        :return: pytest.mark
        """
        return pytest.mark.testrail_defects(defect_ids=defect_ids)


class ConfigManager(object):
    """
    Configuration manager for robin.cfg and command line arguments
    """
    def __init__(self, cfg_file_path, config):
        """
        Handle configuration value reading. Command line args override config file.

        :param cfg_file_path: Path to config file with TestRail server info
        :type cfg_file_path: str or None
        :param config: Config object with command line options
        :type config: _pytest.config.Config
        """
        logger.info("Creating ConfigManager instance")
        self.cfg_file = None
        if cfg_file_path and (os.path.isfile(cfg_file_path) or os.path.islink(cfg_file_path)):
            self.cfg_file = configparser.ConfigParser()
            self.cfg_file.read(cfg_file_path)
            logger.info(f"Loaded config file: {cfg_file_path}")
        else:
            logger.warning(f"Config file not found: {cfg_file_path}")

        self.config = config

    def getoption(self, flag, cfg_name, section=None, is_bool=False, default=None):
        """
        Get configuration option
        Priority: command line args > config file > default
        
        :param flag: Command line flag name
        :param cfg_name: Option name in config file
        :param section: Section name in config file
        :param is_bool: Whether is boolean value
        :param default: Default value
        :return: Configuration value
        """
        logger.debug(f"Get configuration option: flag={flag}, cfg_name={cfg_name}, section={section}")
        
        # 1. Return command line option if set
        try:
            value = self.config.getoption('--{}'.format(flag))
            if value is not None:
                logger.debug(f"From command line: {flag} = {value}")
                return value
        except (AttributeError, ValueError):
            pass

        # 2. Return default if no config file specified
        if section is None or self.cfg_file is None:
            logger.debug(f"Using default value: {flag} = {default}")
            return default

        if self.cfg_file.has_option(section, cfg_name):
            # 3. Return config file value
            if is_bool:
                value = self.cfg_file.getboolean(section, cfg_name)
            else:
                value = self.cfg_file.get(section, cfg_name)
            logger.debug(f"From config file: {cfg_name} = {value}")
            return value
        else:
            # 4. Option not found in config file
            logger.debug(f"Option not found in config file, using default: {cfg_name} = {default}")
            return default


class TestRailAPIClient:
    def __init__(self, base_url: str, username: str, password: str):
        """
        Initialize TestRail API Client
        
        :param base_url: TestRail base URL
        :param username: TestRail username
        :param password: TestRail password or API key
        """
        self.base_url = base_url.rstrip('/') + '/index.php?/api/v2/'
        self.username = username
        self.password = password
        self.session = requests.Session()
        
        # Set authentication
        auth_string = f"{username}:{password}"
        encoded_auth = base64.b64encode(auth_string.encode()).decode()
        self.session.headers.update({
            'Authorization': f'Basic {encoded_auth}',
            'Content-Type': 'application/json'
        })
        
        # Disable SSL verification for corporate environments
        # This is common in enterprise environments with self-signed certificates
        self.session.verify = False
        
        # Suppress SSL warnings more comprehensively
        try:
            import urllib3
            urllib3.disable_warnings()
            from urllib3.exceptions import InsecureRequestWarning
            import warnings
            warnings.filterwarnings('ignore', category=InsecureRequestWarning)
        except ImportError:
            pass
        
        # Test connection
        self._test_connection()
        
    def _test_connection(self):
        """Test TestRail connection"""
        try:
            response = self.session.get(f"{self.base_url}get_user_by_email&email={self.username}")
            if response.status_code == 200:
                logger.info("TestRail API connection successful")
            else:
                logger.error(f"TestRail API connection failed: {response.status_code}")
                raise Exception(f"TestRail API connection failed: {response.status_code} - {response.text}")
        except Exception as e:
            logger.error(f"TestRail connection test failed: {e}")
            raise
    
    def get_projects(self) -> List[Dict]:
        """Get all projects"""
        response = self.session.get(f"{self.base_url}get_projects")
        response.raise_for_status()
        return response.json()
    
    def get_suites(self, project_id: int) -> List[Dict]:
        """Get project test suites"""
        response = self.session.get(f"{self.base_url}get_suites/{project_id}")
        response.raise_for_status()
        return response.json()
    
    def create_test_run(self, project_id: int, suite_id: int, name: str, description: str = "", case_ids: List[int] = None) -> Dict:
        """
        Create test run here
        
        :param project_id: Project ID
        :param suite_id: Test suite ID
        :param name: Test run name
        :param description: Description
        :param case_ids: Test case ID list
        :return: Created test run info
        """
        data = {
            'suite_id': suite_id,
            'name': name,
            'description': description
        }
        
        if case_ids:
            data['case_ids'] = case_ids
            
        response = self.session.post(f"{self.base_url}add_run/{project_id}", json=data)
        response.raise_for_status()
        return response.json()
    
    def add_result(self, test_id: int, status_id: int, comment: str = "", elapsed: str = "", defects: str = "") -> Dict:
        """
        Add test result
        
        :param test_id: Test ID
        :param status_id: Status ID (1=passed, 5=failed, 7=skipped)
        :param comment: Comment
        :param elapsed: Execution time
        :param defects: Defects
        :return: Result info
        """
        data = {
            'status_id': status_id,
            'comment': comment
        }
        
        if elapsed:
            data['elapsed'] = elapsed
        if defects:
            data['defects'] = defects
            
        response = self.session.post(f"{self.base_url}add_result/{test_id}", json=data)
        response.raise_for_status()
        return response.json()
    
    def add_result_for_case(self, run_id: int, case_id: int, status_id: int, comment: str = "", elapsed: str = "", defects: str = "") -> Dict:
        """
        Add result for specific case
        
        :param run_id: Test run ID
        :param case_id: Test case ID (without C prefix)
        :param status_id: Status ID
        :param comment: Comment
        :param elapsed: Execution time
        :param defects: Defects
        :return: Result info
        """
        data = {
            'status_id': status_id,
            'comment': comment
        }
        
        if elapsed:
            data['elapsed'] = elapsed
        if defects:
            data['defects'] = defects
            
        response = self.session.post(f"{self.base_url}add_result_for_case/{run_id}/{case_id}", json=data)
        response.raise_for_status()
        return response.json()
    
    def close_run(self, run_id: int) -> Dict:
        """Close test run"""
        response = self.session.post(f"{self.base_url}close_run/{run_id}")
        response.raise_for_status()
        return response.json()
    
    def get_run(self, run_id: int) -> Dict:
        """Get test run info"""
        response = self.session.get(f"{self.base_url}get_run/{run_id}")
        response.raise_for_status()
        return response.json()
    
    def get_tests(self, run_id: int) -> List[Dict]:
        """Get all tests in test run"""
        response = self.session.get(f"{self.base_url}get_tests/{run_id}")
        response.raise_for_status()
        return response.json()


class RealTestRailClient:
    
    def __init__(self, config_manager):
        self.config_manager = config_manager
        self.api = None
        self.test_run = None
        self.test_results = []
        
        # Get TestRail connection info from config or env vars
        self._initialize_api()
        
    def _initialize_api(self):
        """Initialize TestRail API connection"""
        # Priority: env vars > command line  > config file
        base_url = (os.getenv('TESTRAIL_URL') or 
                   self.config_manager.getoption('tr-url', 'url', 'API'))
        username = (os.getenv('TESTRAIL_USERNAME') or 
                   self.config_manager.getoption('tr-username', 'username', 'API') or
                   self.config_manager.getoption('tr-user-email', 'user-email', 'API'))
        password = (os.getenv('TESTRAIL_PASSWORD') or 
                   self.config_manager.getoption('tr-password', 'password', 'API') or
                   os.getenv('TESTRAIL_API_KEY'))
        
        if not all([base_url, username, password]):
            logger.warning("TestRail connection info incomplete, continuing without TestRail integration")
            logger.info("To enable TestRail, configure one of the following:")
            logger.info("1. Environment variables: TESTRAIL_URL, TESTRAIL_USERNAME, TESTRAIL_PASSWORD")
            logger.info("2. Or set in robin.cfg [API] section: url, username, password")
            logger.info("3. Or use command line arguments: --tr-url, --tr-username, --tr-password")
            self.api = None
            return
            
        try:
            self.api = TestRailAPIClient(base_url, username, password)
            logger.info("TestRail API initialized successfully")
        except Exception as e:
            logger.warning(f"Failed to connect to TestRail: {e}")
            logger.info("Continuing without TestRail integration")
            self.api = None
    
    def create_test_run(self, project_id: int, suite_id: int, name: str, case_ids: List[int] = None) -> str:
        if not self.api:
            return None
            
        run_data = self.api.create_test_run(
            project_id=project_id,
            suite_id=suite_id,
            name=name,
            description=f"Automated test run - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            case_ids=case_ids
        )
        self.test_run = run_data
        logger.info(f"Created TestRail test run: {name} (ID: {run_data['id']})")
        if case_ids:
            logger.info(f"Test run includes specific cases: {case_ids}")
        else:
            logger.info("Test run includes all cases in the suite")
        return str(run_data['id'])
        
    def add_result(self, test_id: str, status_id: int, comment: str = "", defects: str = ""):
        # Add test result
        if not self.api:
            return
            
        result = {
            'test_id': test_id,
            'status_id': status_id,
            'comment': comment,
            'defects': defects,
            'timestamp': datetime.now().isoformat()
        }
        self.test_results.append(result)
        
        # Extract case ID numbers
        case_id = int(test_id.replace('C', '').replace('c', ''))
        
        self.api.add_result_for_case(
            run_id=self.test_run['id'],
            case_id=case_id,
            status_id=status_id,
            comment=comment,
            defects=defects
        )
        logger.info(f"Added TestRail result: {test_id} -> {status_id}")
        
    def close_test_run(self):
        # close test run(don't have permission now)
        if not self.api:
            return
            
        try:
            self.api.close_run(self.test_run['id'])
            logger.info(f"Closed TestRail test run: {self.test_run['id']}")
        except Exception as e:
            if "403" in str(e) or "Forbidden" in str(e):
                logger.warning(f"No permission to close test run {self.test_run['id']}, leaving it open")
            else:
                logger.error(f"Failed to close test run: {e}")
        
    def get_results_summary(self) -> Dict:
        """Get results summary"""
        if not self.api:
            return None
            
        total = len(self.test_results)
        passed = len([r for r in self.test_results if r['status_id'] == 1])
        failed = len([r for r in self.test_results if r['status_id'] == 5])
        skipped = len([r for r in self.test_results if r['status_id'] == 7])
        
        run_id = self.test_run['id']
        base_url = self.api.base_url.replace('/index.php?/api/v2/', '')
        run_url = f"{base_url}/index.php?/runs/view/{self.test_run['id']}"
        
        return {
            'test_run_id': run_id,
            'test_run_url': run_url,
            'total': total,
            'passed': passed,
            'failed': failed,
            'skipped': skipped,
            'results': self.test_results
        }


class TestRailPlugin:
    # TestRail Integration Plugin
    
    def __init__(self, config):
        self.config = config
        self.client = None
        self.marked_tests = {}
        self.slack_notifier = None
        
        # Create configuration manager
        cfg_file_path = config.getoption('--tr-config', default='robin.cfg')
        
        # If relative path, try to find config file in different locations
        if not os.path.isabs(cfg_file_path):
            possible_paths = [
                cfg_file_path,  # Current directory
                os.path.join('..', cfg_file_path),  # Parent directory
                os.path.join('..', '..', cfg_file_path),  # Two levels up
                os.path.join(os.path.dirname(__file__), '..', cfg_file_path),  # Parent directory relative to this file
            ]
            
            for path in possible_paths:
                if os.path.isfile(path):
                    cfg_file_path = path
                    logger.info(f"Found config file: {cfg_file_path}")
                    break
            else:
                logger.warning(f"Config file not found in any of these locations {cfg_file_path}: {possible_paths}")
        
        self.config_manager = ConfigManager(cfg_file_path, config)

        if self.config_manager.cfg_file:
            for section in self.config_manager.cfg_file.sections():
                print(f"  [{section}]")
                for key, value in self.config_manager.cfg_file.items(section):
                    if key in ['project_id', 'suite_id']:
                        print(f"    {key} = {value}")
        else:
            print("DEBUG: No config file loaded!")
        
        # Initialize TestRail client
        if self._should_enable_testrail():
            self.client = RealTestRailClient(self.config_manager)
            logger.info("TestRail integration enabled")
            
            # Initialize Slack notifier
            self._initialize_slack_notifier()
        else:
            logger.info("TestRail integration disabled")
    
    def _should_enable_testrail(self) -> bool:
        return self.config.getoption("--robin", default=False)
    
    def _initialize_slack_notifier(self):
        # Get Slack configuration
        webhook_url = (os.getenv('SLACK_WEBHOOK_URL') or 
                      self.config_manager.getoption('slack-webhook', 'slack_webhook', 'SLACK'))
        
        channel = (self.config_manager.getoption('slack-channel', 'slack_channel', 'TESTRUN') or 
                  self.config_manager.getoption('slack-channel', 'slack_channel', 'SLACK'))
        
        notify_level = (self.config_manager.getoption('slack-notify-level', 'slack_notify_level', 'TESTRUN') or 
                       self.config_manager.getoption('slack-notify-level', 'slack_notify_level', 'SLACK') or 
                       'failed')
        
        if webhook_url:
            # Add # prefix if channel doesn't have it
            if channel and not channel.startswith('#'):
                channel = f"#{channel}"
                
            self.slack_notifier = SlackNotifier(webhook_url, channel)
            self.slack_notify_level = notify_level.lower()
            logger.info(f"Slack notifications enabled for channel: {channel}, level: {notify_level}")
        else:
            logger.info("Slack webhook URL not configured, notifications disabled")
    
    def _get_testrail_ids(self, item) -> List[str]:
        # Extract TestRail IDs from test item
        ids = []
        marker = item.get_closest_marker("testrail")
        if marker:
            test_ids = marker.kwargs.get('ids', [])
            for test_id in test_ids:
                # Clean ID, ensure consistent format
                if isinstance(test_id, str):
                    if not test_id.upper().startswith('C'):
                        test_id = f"C{test_id}"
                    ids.append(test_id.upper())
                else:
                    ids.append(f"C{test_id}")
        return ids
    
    def _get_test_name(self, item) -> str:
        # Get test name
        marker = item.get_closest_marker("testrail")
        if marker and marker.kwargs.get('name'):
            return marker.kwargs['name']
        return item.name
    
    def _get_defects(self, item) -> List[str]:
        # Get associated defects
        defects = []
        marker = item.get_closest_marker("testrail_defects")
        if marker:
            defects = marker.kwargs.get('defect_ids', [])
        return defects
    
    @pytest.hookimpl(tryfirst=True)
    def pytest_collection_modifyitems(self, session, config, items):
        # Collect tests with TestRail markers
        if not self.client:
            return
            
        for item in items:
            testrail_ids = self._get_testrail_ids(item)
            if testrail_ids:
                self.marked_tests[item.nodeid] = {
                    'ids': testrail_ids,
                    'name': self._get_test_name(item),
                    'defects': self._get_defects(item)
                }
        
        if self.marked_tests:
            logger.info(f"Found {len(self.marked_tests)} marked test cases")
            # Create test run here, after collecting marked tests
            self._create_test_run()
    
    def _create_test_run(self):
        """Create TestRail test run with collected marked tests"""
        if not self.client:
            return
            
        # Get project info using config manager
        project_id_str = self.config_manager.getoption('tr-project-id', 'project_id', 'TESTRUN', default='18')
        suite_id_str = self.config_manager.getoption('tr-suite-id', 'suite_id', 'TESTRUN', default='3491')
        run_name = self.config_manager.getoption('tr-testrun-name', 'testrun_name', 'TESTRUN')
        
        project_id = int(project_id_str)
        suite_id = int(suite_id_str)
        
        if not run_name:
            run_name = f"Automated test run {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        
        # Collect all marked test case IDs
        case_ids = []
        for test_data in self.marked_tests.values():
            for test_id in test_data['ids']:
                # Extract case ID (remove C prefix)
                case_id = int(test_id.replace('C', '').replace('c', ''))
                if case_id not in case_ids:
                    case_ids.append(case_id)
        
        logger.info(f"Create test run: project_id={project_id}, suite_id={suite_id}, name={run_name}")
        if case_ids:
            logger.info(f"Including only marked test cases: {case_ids}")
            self.client.create_test_run(project_id, suite_id, run_name, case_ids)
        else:
            logger.warning("No marked test cases found, creating run with all cases in suite")
            self.client.create_test_run(project_id, suite_id, run_name)
    
    @pytest.hookimpl(tryfirst=True)
    def pytest_sessionstart(self, session):
        """Start test session"""
        # Session initialization if needed
        pass
    
    @pytest.hookimpl(tryfirst=True)
    def pytest_runtest_makereport(self, item, call):
        # Handle test results after completion
        if not self.client or call.when != 'call':
            return
            
        # Check if test is marked
        test_info = self.marked_tests.get(item.nodeid)
        if not test_info:
            return
            
        # Get test results
        outcome = call.excinfo is None
        if outcome:
            status_id = TESTRAIL_STATUS["passed"]
            comment = "Test passed"
        else:
            status_id = TESTRAIL_STATUS["failed"] 
            comment = f"Test failed: {str(call.excinfo.value) if call.excinfo else 'Unknown error'}"
        
        # Add defect info
        defects_str = ", ".join(test_info['defects']) if test_info['defects'] else ""
        
        # Add result for each TestRail ID
        for test_id in test_info['ids']:
            self.client.add_result(
                test_id=test_id,
                status_id=status_id,
                comment=comment,
                defects=defects_str
            )
    
    @pytest.hookimpl(tryfirst=True) 
    def pytest_sessionfinish(self, session, exitstatus):
        """Test session finished"""
        if not self.client:
            return
            
        # Close test run
        self.client.close_test_run()
        
        # Generate report
        summary = self.client.get_results_summary()
        
        if summary:
            print("\n" + "=" * 60)
            print("TestRail Integration Report")
            print("=" * 60)
            print(f"Test run ID: {summary['test_run_id']}")
            if summary['test_run_url']:
                print(f"TestRail URL: {summary['test_run_url']}")
            print(f"Total tests: {summary['total']}")
            print(f"Passed: {summary['passed']}")
            print(f"Failed: {summary['failed']}")
            print(f"Skipped: {summary['skipped']}")
            
            if summary['results']:
                print("\nDetailed results:")
                for result in summary['results']:
                    status_name = {1: "Passed", 5: "Failed", 7: "Skipped"}.get(result['status_id'], "Unknown")
                    print(f"  {result['test_id']}: {status_name}")
                    if result['comment']:
                        print(f"    Comment: {result['comment']}")
                    if result['defects']:
                        print(f"    Defects: {result['defects']}")
            
            print("=" * 60)
            
            # Send Slack notification if configured
            self._send_slack_notification(summary)
    
    def _send_slack_notification(self, summary: Dict):
        # Send Slack notification based on configuration
        if not self.slack_notifier or not hasattr(self, 'slack_notify_level'):
            return
        
        # Determine if we should send notification based on notify level
        should_notify = False
        if self.slack_notify_level == 'all':
            should_notify = True
        elif self.slack_notify_level == 'failed' and summary['failed'] > 0:
            should_notify = True
        elif self.slack_notify_level == 'errors' and (summary['failed'] > 0 or summary.get('error', 0) > 0):
            should_notify = True
        
        if not should_notify:
            logger.info(f"Slack notification skipped (level: {self.slack_notify_level}, failed: {summary['failed']})")
            return
        
        # Create notification title
        if summary['failed'] > 0:
            title = f"Test Run Failed - {summary['failed']} failures"
        else:
            title = f"Test Run Passed - All {summary['total']} tests passed"
        
        # Create details
        details = f"TestRun: {summary.get('testrun_name', 'Automation Test')}"
        if summary.get('test_run_id'):
            details += f"\nRun ID: {summary['test_run_id']}"
        
        # Send notification
        self.slack_notifier.send_notification(title, summary, details)


def pytest_addoption(parser):
    """Add pytest command line options"""
    group = parser.getgroup('testrail')
    group.addoption(
        '--robin',
        action='store_true',
        help='Enable TestRail integration'
    )
    group.addoption(
        '--tr-config',
        action='store',
        default='robin.cfg',
        help='TestRail config file path'
    )
    group.addoption(
        '--tr-testrun-name',
        action='store',
        help='TestRail test run name'
    )
    group.addoption(
        '--tr-project-id',
        action='store',
        type=int,
        help='TestRail project ID'
    )
    group.addoption(
        '--tr-suite-id', 
        action='store',
        type=int,
        help='TestRail test suite ID'
    )
    group.addoption(
        '--tr-url',
        action='store',
        help='TestRail base URL'
    )
    group.addoption(
        '--tr-username',
        action='store', 
        help='TestRail username'
    )
    group.addoption(
        '--tr-password',
        action='store',
        help='TestRail password or API key'
    )
    group.addoption(
        '--slack-webhook',
        action='store',
        help='Slack webhook URL for notifications'
    )
    group.addoption(
        '--slack-channel',
        action='store',
        help='Slack channel name (with or without #)'
    )
    group.addoption(
        '--slack-notify-level',
        action='store',
        choices=['all', 'failed', 'errors'],
        default='failed',
        help='When to send Slack notifications (all/failed/errors)'
    )


def pytest_configure(config):
    # Configure pytest plugin
    # Register markers
    config.addinivalue_line("markers", "testrail(ids, name): Mark TestRail test cases")
    config.addinivalue_line("markers", "testrail_defects(defect_ids): Mark related defects")
    
    # Register plugin if TestRail is enabled
    if config.getoption('--robin'):
        plugin = TestRailPlugin(config)
        config.pluginmanager.register(plugin, name="testrail-plugin")


# Export main classes and functions
__all__ = ['pyrobin', 'TestRailPlugin', 'RealTestRailClient', 'TestRailAPIClient']
