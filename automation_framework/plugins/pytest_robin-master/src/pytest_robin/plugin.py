"""
.. :module:: pytest_robin.plugin.py
   :platform: Linux
   :synopsis: plugin

   :copyright: (c) 2021 Netskope, Inc. All rights reserved.
"""
import base64
import copy
import csv
import gzip
import hashlib
import json
import logging
import os
import platform
import re
import traceback
import uuid
import warnings
from importlib.metadata import version

import pytest
import yaml
from docstring_parser import parse

from .classifiers import Kind, TestType

logger = logging.getLogger(__name__)

ROBIN_TEST_STATUS = {
    "inprogress": 1,
    "completed": 2,
    "success": 3,
    "error": 4,
    "failed": 5,
    "skipped": 7,
}
PYTEST_TO_ROBIN_STATUS = {
    "passed": ROBIN_TEST_STATUS["success"],
    "failed": ROBIN_TEST_STATUS["failed"],
    "skipped": ROBIN_TEST_STATUS["skipped"],
    "error": ROBIN_TEST_STATUS["error"],
    "inprogress": ROBIN_TEST_STATUS["inprogress"],
    "completed": ROBIN_TEST_STATUS["completed"]
}
ROBIN_PREFIX = 'pyrobin'
ROBIN_DEFECTS_PREFIX = 'pyrobin_defects'
COMMENT_SIZE_LIMIT = 4000


class DeprecatedTestDecorator(DeprecationWarning):
    """
    Deprecated TestDecorator
    """


warnings.simplefilter(action='once', category=DeprecatedTestDecorator, lineno=0)


class pyrobin(object):
    """
    Using the robin function as a decorator for test cases, since py.test may confuse it as a test
    function since it has the 'test' prefix
    """

    @staticmethod
    def case(*ids, name=None):
        """
        Decorator to mark tests with testcase ids.

        ie. @pyrobin.case('C123', 'C12345')

        :return pytest.mark:
        """
        return pytest.mark.pyrobin(ids=ids, name=name)

    @staticmethod
    def defect(*defect_ids):
        """
                Decorator to mark defects with defect ids.

                ie. @pyrobin.defect('PF-513', 'BR-3255')

                :return pytest.mark:
                """
        return pytest.mark.pyrobin_defects(defect_ids=defect_ids)


def get_test_outcome(outcome):
    """
    Return numerical value of test outcome.

    :param str outcome: pytest reported test outcome value.
    :returns: int relating to test outcome.
    """
    return PYTEST_TO_ROBIN_STATUS[outcome]


def get_classname(nodeid):
    """
    Return absolute path of a test

    :param nodeid:
    :return:
    """
    nodeid = nodeid.split("::")
    node_len = len(nodeid)
    class_path = nodeid[0].replace(".py", "").replace("/", ".").replace("\\", ".")
    if node_len >= 3:
        for node in nodeid[1:node_len - 1]:
            class_path += "." + node
    return class_path


def clean_test_ids(test_ids):
    """
    Clean pytest marker containing testrail testcase ids.

    :param list test_ids: list of test_ids.
    :return list ints: contains list of test_ids as ints.
    """
    clean_ids = []
    for test_id in test_ids:
        test_reg = re.search('(?P<test_id>[0-9]+$)', test_id)
        if test_reg:
            clean_ids.append(int(test_reg.groupdict().get('test_id')))
    return clean_ids


def clean_test_defects(defect_ids):
    """
        Clean pytest marker containing testrail defects ids.

        :param list defect_ids: list of defect_ids.
        :return list ints: contains list of defect_ids as ints.
    """
    return [(re.search('(?P<defect_id>.*)', defect_id).groupdict().get('defect_id')) for defect_id in defect_ids]


def get_testrail_caseids(item):
    """
    Return Tuple of Pytest nodes and TestRail ids from pytests markers

    :param item: pytest test item
    :return:
    """
    if item.get_closest_marker(ROBIN_PREFIX):
        testcase_ids = item.get_closest_marker(ROBIN_PREFIX).kwargs.get('ids', [])
    else:
        testcase_ids = (marker.name for marker in item.iter_markers() if marker.name.startswith(ROBIN_PREFIX))
        logger.debug(f'pytest-dbb get_testrail_caseids:: {testcase_ids}')
    clean_ids = clean_test_ids(testcase_ids)
    return clean_ids


def robin_marker_set(item):
    """
    Checks if robin marker is set.

    :param item: pytest test item
    :return: bool
    """
    marker_flag = False
    if item.get_closest_marker(ROBIN_PREFIX):
        marker_flag = True
    else:
        bdd_marker = list(marker.name for marker in item.iter_markers() if marker.name.startswith(ROBIN_PREFIX))
        logger.debug(f'pytest-dbb robin_marker_set:: {bdd_marker}')
        if bdd_marker:
            marker_flag = True
    return marker_flag


def get_testrail_keys(items):
    """
    Process entire testsuite items and return Tuple of Pytest nodes and
    TestRail ids from pytests markers

    :param items: testsuite nodes
    :return: tuple
    """
    testcaseids = []
    for item in items:
        logger.debug(list(item.iter_markers_with_node()))
        if robin_marker_set(item):
            testcaseids.append(
                (
                    item,
                    get_testrail_caseids(item)
                )
            )
    return testcaseids


def get_build_details(joburl):
    """
    Parse joburl and generate job id and job name

    :param joburl: jenkin or drone job url
    :return: dict
    """
    build_details = {
        "joburl": "N/A",
        "jobid": "N/A",
        "jobname": "N/A",
    }
    if joburl and not joburl == 'N/A':
        job_split = joburl.split("/")
        if len(job_split) >= 6:
            if job_split[-1]:
                build_details = {
                    "joburl": joburl,
                    "jobid": str(job_split[-1]),
                    "jobname": job_split[-2],
                }
            else:
                build_details = {
                    "joburl": joburl,
                    "jobid": str(job_split[-2]),
                    "jobname": job_split[-3],
                }
        logger.warning("Job URL provided did not went through the parsing logic, example formats "
                       "\n https://qa.jenkins.com/<job name>/<job id>/ "
                       "\n https://ci-drone.netskope.io/netSkope/<job name>/<job id>")
    return build_details


# collect-only
def check_parent(item, item_data):
    """
    recursive call that checks parent
    :param item:
    :param item_data:
    :return: dict
    """
    if type(item).__name__ not in ["Session", "Instance"]:
        item_data = {hash(type(item).__name__ + item.name):
                         {"type": type(item).__name__, "title": item.name,
                          "path": item._nodeid, "summary": "", "steps": "", "expected": "", "children": item_data}}
    if item.parent is not None:
        item_data = check_parent(item.parent, item_data)
    return item_data


def check_children(hierarchy, l):
    """
    recursive call to check child
    :param hierarchy:
    :param l:
    :return: list
    """
    for data in l:
        if data in hierarchy:
            hierarchy[data]['children'] = check_children(hierarchy[data].
                                                         get('children', {}), l[data].get('children', {}))
        else:
            return {**hierarchy, **l}
    return hierarchy


def remove_keys_and_make_lists(hierarchy):
    """
    cleanup the test data object
    :param hierarchy:
    :return: list
    """
    testdata_array = []
    for _, value in hierarchy.items():
        value['children'] = remove_keys_and_make_lists(value['children'])
        if value['type'] == "Function":  # since Function is the minimal unit in pytest
            testdata_array.append({'title': value['title'], "path": value['path'],
                                   "summary": value['summary'], "steps": value['steps'], "expected": value['expected']})
        elif value['type'] == "Class":
            class_array = []
            for i in value['children']:
                i['title'] = value['title'] + "::" + i['title']
                class_array.append(i)
            testdata_array = testdata_array + class_array
        else:
            testdata_array.append({'type': value['type'], 'title': value['title'], "path": value['path'],
                                   "summary": value['summary'], "steps": value['steps'], "expected": value['expected'],
                                   'children': value['children']})
    return testdata_array


def classic_collection(session):
    """
    classic model of testdata collection
    :param session:
    :return: list
    """
    hierarchy = {}
    for item in session.items:
        if not item.get_closest_marker(ROBIN_PREFIX):
            l = check_parent(item, {})
            if hierarchy:
                hierarchy = check_children(hierarchy, l)
            else:
                hierarchy = l
    return hierarchy


def write_to_meta_files(hierarchy, file_format):
    """
    write data selected collect format file.
    :param hierarchy:
    :param file_format:
    :return:
    """
    for item in hierarchy:
        if item['type'] == "Module":
            print(item['title'])
            filename = item['title'].replace('.py', "." + file_format)
            filename = os.path.join(os.getcwd(), "metadata", filename)
            os.makedirs(os.path.join(os.getcwd(), "metadata", os.path.dirname(filename)), exist_ok=True)
            with open(filename, "w+") as f:
                if file_format == 'json':
                    f.write(json.dumps(item['children'], indent=4))
                elif file_format == 'yaml':
                    f.write(yaml.dump(item['children']))
                elif file_format == 'csv':
                    csv_writer = csv.writer(f)
                    count = 0
                    for data in item['children']:
                        if count == 0:
                            header = data.keys()
                            csv_writer.writerow(header)
                            count += 1
                        csv_writer.writerow(data.values())


# create cases using docstrings
def parse_docstrings(session):
    """
    read and process docstrings
    :param session:
    :return: list
    """
    testcases = []
    for item in session.items:
        if type(item).__name__ not in ["Session", "Instance"] and \
                not item.get_closest_marker(ROBIN_PREFIX):
            steps_match = expected_match = None
            docstring = parse(item._obj.__doc__)
            if docstring.long_description:
                steps_match = re.search(r'steps:(.*?)expected:', docstring.long_description, re.DOTALL)
                expected_match = re.search(r'(?<=expected:)(.*)', docstring.long_description, re.DOTALL)
            case_dict = {
                "title": item._nodeid.split(".py::")[-1],
                "path": item._nodeid,
                "summary": docstring.short_description if docstring.short_description else None,
                "steps": steps_match.group(1) if steps_match else None,
                "expected": expected_match.group(1) if expected_match else None,
            }
            testcases.append(case_dict)
    return testcases


def parse_metafiles(files, file_format):
    """
    read meta data files based on read-format option
    :param files:
    :param file_format:
    :return: list
    """
    dict_list = []
    for filename in files:
        with open(filename, mode='r') as file:
            if file_format == 'csv':
                dict_reader = csv.DictReader(file)
                for line in dict_reader:
                    dict_list.append(line)
            elif file_format == 'json':
                dict_list = dict_list + json.load(file)
            elif file_format == 'yaml':
                dict_list = dict_list + yaml.load(file)
    return dict_list


def set_dict_to_envs(data: dict, prefix="NSFLIGHT"):
    """
    Recursively set dictionary to environment variables, with keys as name prefixes.
    :param data: dictionary to set as environment variables
    :param prefix: prefix to prepend for all env names
    :return:
    """
    for key, value in data.items():
        if isinstance(value, dict):
            new_prefix = f"{prefix}_{key}".upper() if prefix else key
            set_dict_to_envs(value, new_prefix)
        else:
            env_var_name = f"{prefix}_{key}".upper() if prefix else key
            os.environ[env_var_name] = str(value)
            logger.debug(f"Set environment variable {env_var_name}={value}")


class PyRobinCreatePlugin:
    """
    This class handles cases creation and update in testrail via robin
    """

    def __init__(self, client, config_options, **kwargs):
        """
        PyRobinCreatePlugin initialize..
        :param client:
        :param project_id:
        :param kwargs:
        """
        try:
            self.sections_api = "testrail/api/v5.0/sections"
            self.case_api = "testrail/api/v5.0/case"
            self.get_cases_api = "testrail/api/v5.0/get_testcases"
            self.client = client
            _project_id = config_options.getoption('tr-project-id', 'project_id', 'TESTRUN')
            if _project_id:
                self.project_id = int(_project_id)
            else:
                logger.error("Missing tr-project-id/project_id!")
                raise Exception("Missing tr-project-id/project_id!")
            _suite_id = config_options.getoption('tr-suite-id', 'suite_id', 'TESTRUN')
            if _suite_id:
                self.suite_id = int(_suite_id)
            else:
                logger.error("Missing tr-suite-id/suite_id!")
                raise Exception("Missing tr-suite-id/suite_id!")
            self.collect_format = kwargs.get("collect_format", None)
        except Exception as e:
            logger.error(f"Initializing exception {e.args}")
            traceback.print_exc()

    def _create_sections(self, files):
        """
        create testrail sections tree replicating test project
        :param files:
        :return:
        """
        payload = {
            "action": "create_testrail_sections",
            "payload": {
                "project_id": self.project_id,
                "suite_id": self.suite_id,
                "section_paths": files
            }

        }
        response = self.client.post(self.sections_api, data=json.dumps(payload))
        logger.debug(response)
        logger.debug("Create sections API response: %s", response.json())
        if not response.ok:
            raise Exception(f'[{ROBIN_PREFIX}] Create sections tree in testrail '
                            f'failed with status code"{response.status_code}"')
        error = self.client.get_error(response)
        if error:
            raise Exception(f'[{ROBIN_PREFIX}] Section not created for following reason: "{error}"')
        return response.json()['sections']

    def _create_cases(self, sections, testcases):
        """
        Create test cases in testrail
        :param sections:
        :param testcases:
        :return:
        """
        for testcase in testcases:
            section_id = next(section['id'] for section in sections
                              if section['name'] == testcase['path'].split("::")[0].split('/')[-1])
            payload = {
                "action": "create_testrail_case",
                "payload": {
                    "project_id": self.project_id,
                    "suite_id": self.suite_id,
                    "section_id": section_id,
                    "case": {
                        "title": testcase["title"],
                        "custom_summary": testcase["summary"] + "\n" +
                                          testcase["path"] if testcase.get("summary") else testcase["path"],
                        "custom_steps": "NA" if testcase.get("steps") in [None, ""] else testcase.get("steps"),
                        "custom_expected": "NA" if testcase.get("expected") in [None, ""] else testcase.get("expected")
                    }
                }
            }
            print(payload)
            response = self.client.post(self.case_api, data=json.dumps(payload))
            logger.debug(response)
            logger.debug("Create case API response: %s", response.json())
            if not response.ok:
                logger.warning(f'[{ROBIN_PREFIX}] Create case in testrail '
                               f'failed with status code"{response.status_code}"')
            error = self.client.get_error(response)
            if error:
                logger.warning(f'[{ROBIN_PREFIX}] Case not created for following reason: "{error}"')

    def _get_cases(self, section_id=None):
        """
        get all the test cases in testrail under suit
        :param section_id:
        :return:
        """
        payload = {"project_id": self.project_id,
                   "suite_id": self.suite_id
                   }
        if section_id:
            payload['section_id'] = section_id
        response = self.client.get(self.get_cases_api, params=payload)
        cases = response.json()
        logger.debug(response)
        # logger.debug("Get cases API response: %s", cases)
        if not response.ok:
            logger.warning(f'[{ROBIN_PREFIX}] Create case in testrail '
                           f'failed with status code"{response.status_code}"')
        error = self.client.get_error(response)
        if error:
            logger.warning(f'[{ROBIN_PREFIX}] Case not created for following reason: "{error}"')

        return cases.get('cases')

    def _update_cases(self, sections, testcases):
        """
        update existing testsuite cases in testrail
        :param sections:
        :param testcases:
        :return:
        """
        current_cases = self._get_cases()
        for testcase in testcases:
            update_flag = False
            section_id = next(section['id'] for section in sections
                              if section['name'] == testcase['path'].split("::")[0].split('/')[-1])
            for current_case in current_cases:
                if (current_case['section_id'] == section_id and
                        current_case['title'] == testcase['title']):
                    if testcase.get("steps") in [None, ""]:
                        testcase["steps"] = "NA"
                    if testcase.get("expected") in [None, ""]:
                        testcase["expected"] = "NA"
                    if testcase.get("summary"):
                        testcase["summary"] = testcase["summary"] + "\n" + testcase["path"]
                    else:
                        testcase["summary"] = testcase["path"]
                    update_flag = True
                    if (current_case["custom_steps"] != testcase["steps"] or
                            current_case["custom_expected"] != testcase["expected"] or
                            current_case["custom_summary"] != testcase["summary"]):
                        payload = {
                            "action": "update_testrail_case",
                            "payload": {
                                "project_id": self.project_id,
                                "suite_id": self.suite_id,
                                "section_id": section_id,
                                "case": {
                                    "id": current_case["id"],
                                    "title": testcase["title"],
                                    "custom_summary": testcase["summary"],
                                    "custom_steps": testcase.get("steps"),
                                    "custom_expected": testcase.get("expected")
                                }
                            }
                        }
                        response = self.client.post(self.case_api, data=json.dumps(payload))
                        logger.debug(response)
                        logger.debug("Create case API response: %s", response.json())
                        if not response.ok:
                            logger.warning(f'[{ROBIN_PREFIX}] Create case in testrail '
                                           f'failed with status code"{response.status_code}"')
                        error = self.client.get_error(response)
                        if error:
                            logger.warning(f'[{ROBIN_PREFIX}] Case not created for following reason: "{error}"')
            if not update_flag:
                self._create_cases(sections, [testcase])

    def pytest_collection_finish(self, session):
        """
        pytest hook to handle create metadata,
        create and update testcases in testrail
        :param session:
        :return:
        """
        if session.config.option.create_metadata:
            hierarchy = classic_collection(session)
            hierarchy = remove_keys_and_make_lists(hierarchy)
            write_to_meta_files(hierarchy, self.collect_format)
        if session.config.option.create_testcases \
                or session.config.option.update_testcases:
            files = []
            metadata_files = []
            for item in session.items:
                files.append(item._nodeid.split("::")[0])
                metadata_files.append(os.path.join(os.getcwd(), "metadata", item._nodeid.split("::")[0].
                                                   replace('.py', "." + session.config.option.read_format)))
            files = list(set(files))
            metadata_files = list(set(metadata_files))
            sections = self._create_sections(files)
            if session.config.option.read_format == 'docstrings':
                testcases = parse_docstrings(session)
            else:
                testcases = parse_metafiles(metadata_files, session.config.option.read_format)
            if session.config.option.create_testcases:
                self._create_cases(sections, testcases)
            elif session.config.option.update_testcases:
                self._update_cases(sections, testcases)


class PyRobinReportPlugin:
    """
    This class is used to handle test execution status report handler
    """

    def __init__(self, client, config_options):
        """
        PyRobinReportPlugin initialize..
        :param client:
        :param config_options:
        """
        try:
            self.testsuite_api = "event/api/v5.0/testsuite"
            self.testcase_api = "event/api/v5.0/testcase"
            self.testresults_api = "testrail/api/v5.0/test_results"
            self.client = client
            _project_id = config_options.getoption('tr-project-id', 'project_id', 'TESTRUN')
            if _project_id:
                self.project_id = int(_project_id)
            else:
                logger.error("Missing tr-project-id/project_id!")
                raise Exception("Missing tr-project-id/project_id!")
            _suite_id = config_options.getoption('tr-suite-id', 'suite_id', 'TESTRUN')
            _tr_name = config_options.getoption('tr-testrun-name', 'testrun_name', 'TESTRUN')
            _tr_id = config_options.getoption('tr-testrun-id', 'testrun_id', 'TESTRUN')
            _milestone_name = config_options.getoption('tr-milestone-name', 'milestone_name', 'TESTRUN')
            _milestone_id = config_options.getoption('tr-milestone-id', 'milestone_id', 'TESTRUN')
            _testplan_id = config_options.getoption('tr-testplan-id', 'testplan_id', 'TESTRUN')
            _joburl = "N/A" if config_options.getoption('tr-env', 'env', 'API').upper() == 'LOCALTEST' \
                else config_options.getoption('tr-joburl', 'joburl', 'TESTRUN')
            _slack_channel = config_options.getoption('tr-slack-channel', 'slack_channel', 'TESTRUN',
                                                      default=["nsflight-robin-platform"])
            _slack_notify_level = config_options.getoption('tr-slack-notify-level', 'slack_notify_level', 'TESTRUN', default='all')
            _disable_testrail = config_options.getoption('tr-disable-testrail-notifications', 'disable_testrail', 'TESTRUN',is_bool=True, default=False)
            _slack_notes =  config_options.getoption('tr-slack-notes', 'slack_notes', 'TESTRUN')
            _test_categories = config_options.getoption('tr-test-categories', 'test_categories', 'TESTRUN', default=[])
            _custom_tag = config_options.getoption('tr-custom-tag', 'custom_tag', 'TESTRUN', default=None)
            _service_tag = config_options.getoption('tr-service-tag', 'service_tag', 'TESTRUN', default=None)
            _release_version = config_options.getoption('tr-release-version', 'release_version', 'TESTRUN',
                                                        default=None)
            _framework_version=version('pylcommon')
            self.payload = {"robin_run_id": str(uuid.uuid1()),
                            "testsuite": config_options.getoption('tr-testsuite', 'testsuite', 'TESTRUN'),
                            "user_email": config_options.getoption('tr-user-email', 'user-email', 'API',
                                                                   default="qa@netskope.com"),
                            "dcname": config_options.getoption('tr-dc', 'dc', 'TESTRUN').lower(),
                            "framework": "pylark",
                            "version": {
                                "component_version": config_options.getoption('tr-service-version', 'service_version',
                                                                              'TESTRUN'),
                                "framework_version": _framework_version,
                                "script_version": config_options.getoption('tr-script-version', 'script_version',
                                                                           'TESTRUN', default='1.0.0')
                            },
                            "test_type": config_options.getoption('tr-test-type', 'test_type', 'TESTRUN'),
                            "kind": config_options.getoption('tr-kind', 'kind', 'TESTRUN', default='functional'),
                            "slack_channel": _slack_channel if isinstance(_slack_channel, list)
                            else _slack_channel.split(','),
                            "component": config_options.getoption('tr-component', 'component', 'TESTRUN',
                                                                  default='N/A'),
                            'build_details': get_build_details(_joburl),
                            "slack_conf": {
                                "slack_notify_level": _slack_notify_level,
                                "disable_testrail": _disable_testrail,
                                "notes": _slack_notes 
                            }
                        }
            set_dict_to_envs(self.payload)
            if not TestType.__contains__(self.payload.get("test_type").lower()):
                logger.warning(f"Provided test_type '{self.payload.get('test_type')}' "
                               f"did not match classifier list {TestType.list()}.")
            if not Kind.__contains__(self.payload["kind"].lower()):
                logger.warning(f"Provided kind '{self.payload['kind']}' did not match classifier list {Kind.list()}.")
            if _test_categories and isinstance(_test_categories, list):
                self.payload['test_categories'] = _test_categories
            elif isinstance(_test_categories, str):
                self.payload['test_categories'] = _test_categories.split(',')
            else:
                logger.warning(f"test_categories field is {_test_categories}")
            self.test_rail = {
                "project_id": self.project_id
            }
            if _suite_id:
                self.suite_id = int(_suite_id)
            else:
                self.suite_id = 0
                logger.warning(f"Missing tr-suite-id/suite_id!")
            self.bulk_test_results = {"robin_run_id": self.payload.get("robin_run_id"),
                                      "project_id": self.project_id,
                                      "suite_id": self.suite_id,
                                      "component": self.payload.get('component'),
                                      "component_version": self.payload.get('version').get('component_version'),
                                      "test_type": self.payload.get('test_type'),
                                      "test_categories": self.payload.get('test_categories'),
                                      "testsuite": self.payload.get('testsuite'),
                                      "user_email": self.payload.get('user_email'),
                                      "slack_channel": self.payload.get('slack_channel'),
                                      "build_details": self.payload.get('build_details'),
                                      "test_results": [],
                                      "slack_conf": {
                                            "slack_notify_level":config_options.getoption('tr-slack-notify-level', 'slack_notify_level', 'TESTRUN', default='all'),
                                            "disable_testrail":  config_options.getoption('tr-disable-testrail-notifications', 'disable_testrail', 'TESTRUN', is_bool=True,default=False),
                                            "notes": config_options.getoption('tr-slack-notes', 'slack_notes', 'TESTRUN')
                                      }
                                      }
            if _tr_name and not _tr_id:
                self.test_rail["testrun_name"] = _tr_name
                self.bulk_test_results["testrun_name"] = _tr_name
            if _tr_id:
                self.test_rail["testrun_id"] = _tr_id
                self.bulk_test_results['testrun_id'] = _tr_id
            if _milestone_name and not _milestone_id:
                self.test_rail["milestone_name"] = _milestone_name
                self.bulk_test_results['milestone_name'] = _milestone_name
            if _milestone_id:
                self.test_rail["milestone_id"] = _milestone_id
                self.bulk_test_results['milestone_id'] = _milestone_id
            if _testplan_id:
                self.test_rail["testplan_id"] = _testplan_id
                self.bulk_test_results['testplan_id'] = _testplan_id
            self.tr_keys = None
            if _custom_tag:
                if _service_tag and _release_version:
                    self.payload['custom_tag'] = _custom_tag
                    self.payload['service_tag'] = _service_tag
                    self.payload['version']['release_version'] = _release_version
                else:
                    logger.error("Missing service_tag and release_version options!")
                    raise Exception("Missing service_tag and release_version options!")
        except Exception as e:
            logger.error("Initializing exception %s", e.args)
            traceback.print_exc()

    # pytest hooks

    @pytest.hookimpl(tryfirst=True)
    def pytest_collection_modifyitems(self, session, config, items):
        """
        This method will get all mapped testcases and check few conditional check regarding test plan, test run,
        test plan/run name and in future if test run exists it will create new test run and adds all test cases
        to the test run.
        :param session:
        :param config:
        :param items:
        :return:
        """
        items_with_tr_keys = get_testrail_keys(items)
        self.tr_keys = [case_id for item in items_with_tr_keys for case_id in item[1]]

    def _update_testrail_payload(self, item):
        """
        update testrail payload based on id/name provided in marker.
        :param item: test node object
        :return:
        """
        testcase_ids = get_testrail_caseids(item)
        if testcase_ids:
            self.test_rail["testcase_ids"] = testcase_ids
        else:
            test_name = item.get_closest_marker(ROBIN_PREFIX).kwargs.get('name', '')
            self.test_rail['testcase_names'] = \
                [{'title': item._nodeid.split(".py::")[-1] if not test_name else test_name}]

    def _append_to_bulk_test_results(self, status):
        """
        Append test result to bulk update payload.
        :param status:
        :return:
        """
        if "testcase_ids" in self.test_rail:
            for case_id in self.test_rail.get('testcase_ids', []):
                self.bulk_test_results['test_results'].append({"status_id": status, "case_id": case_id})
        if "testcase_names" in self.test_rail:
            for case_name in self.test_rail.get('testcase_names', []):
                self.bulk_test_results['test_results'].append({"status_id": status, "case_name": case_name})

    @pytest.hookimpl(tryfirst=True, hookwrapper=True)
    def pytest_runtest_call(self, item):
        """
        Publish test case started.
        :param item:
        :return:
        """
        logger.debug(f'[{ROBIN_PREFIX}] start publishing test case')
        outcome = yield
        robin_marker = robin_marker_set(item)
        if robin_marker:
            self._update_testrail_payload(item)
        logger.debug(f'test name:: {item.name.__str__()}')
        payload = {
            "action": "test_execution_status",
            "payload": copy.deepcopy(self.payload)
        }
        payload["payload"]["classname"] = get_classname(item._nodeid)
        payload["payload"]["status"] = PYTEST_TO_ROBIN_STATUS['inprogress']
        payload["payload"]["tc_name"] = item.name.__str__()
        payload['payload'].pop("slack_conf")
        if robin_marker:
            payload['payload']['test_rail'] = self.test_rail
        logger.debug(f"Test Start: {payload}")
        try:
            response = self.client.post(self.testcase_api, data=json.dumps(payload))
            logger.debug(response)
            logger.debug("Test Start Response: %s", response.json())
            if not response.ok:
                logger.warning(f'[{ROBIN_PREFIX}] Publish test case '
                               'failed with status code"{response.status_code}"')
            error = self.client.get_error(response)
            if error:
                logger.warning(f'[{ROBIN_PREFIX}] TestCase not published '
                               'for following reason: "{error}"')
        except Exception as e:
            logger.warning(e.args)
        finally:
            self.test_rail.pop('testcase_ids', None)
            self.test_rail.pop('testcase_names', None)

    @pytest.hookimpl(tryfirst=True, hookwrapper=True)
    def pytest_runtest_makereport(self, item, call):
        """
        Publish result and associated testcases (TestRail) of an execution
        :param item:
        :param call:
        :return:
        """
        # unicode converter for compatibility of python 2 and 3
        try:
            converter = unicode
        except NameError:
            converter = lambda s, c: str(bytes(s, "utf-8"), c)
        outcome = yield
        rep = outcome.get_result()
        robin_marker = robin_marker_set(item)
        defectids = None
        if item.get_closest_marker(ROBIN_DEFECTS_PREFIX):
            defectids = item.get_closest_marker(ROBIN_DEFECTS_PREFIX).kwargs.get('defect_ids')
        if robin_marker:
            self._update_testrail_payload(item)
        if rep.when == 'call':
            logger.debug(f'[{ROBIN_PREFIX}] End publishing test case')
            try:
                logger.info(f'completed testcase :: {item.name.__str__()}')
                logcapture = outcome.get_result().sections
                if outcome.get_result().longrepr:
                    logcapture.append(tuple(['Captured log stacktrace', str(outcome.get_result().longrepr)]))
                logcapture = str(logcapture).encode()
                logcapture_hash = hashlib.sha256(logcapture).hexdigest()
                logcapture_out = base64.b64encode(gzip.compress(logcapture)).decode("utf-8")
                self.client.headers['X-LOG-SHA256'] = logcapture_hash
                payload = {
                    "action": "test_execution_status",
                    "payload": copy.deepcopy(self.payload)
                }
                payload["payload"]["classname"] = get_classname(item._nodeid)
                payload["payload"]["status"] = get_test_outcome(outcome.get_result().outcome)
                payload["payload"]["tc_name"] = item.name.__str__()
                payload["payload"]["test_log"] = logcapture_out
                payload['payload'].pop("slack_conf")
                if robin_marker:
                    payload['payload']['test_rail'] = self.test_rail
                    self._append_to_bulk_test_results(payload["payload"]["status"])
                # Indent text to avoid string formatting by TestRail. Limit size of comment.
                if defectids is not None:
                    payload["defects"] = str(clean_test_defects(defectids)).replace('[', '').replace(']', '') \
                        .replace("'", '')
                logger.debug(f"Test End: {payload}")
                logger.debug(f"Payload: {self.client.headers}")
                response = self.client.post(self.testcase_api, data=json.dumps(payload))
                logger.debug(response)
                logger.debug("Test End Response: %s", response.json())
                if not response.ok:
                    logger.warning(f'[{ROBIN_PREFIX}] Publish test case '
                                   f'failed with status code"{response.status_code}"')
                error = self.client.get_error(response)
                del self.client.headers['X-LOG-SHA256']
                if error:
                    logger.warning(f'[{ROBIN_PREFIX}] TestCase not published for following reason: "{error}"')
            except Exception as e:
                logger.warning(e.args)
            finally:
                self.test_rail.pop('testcase_ids', None)
                self.test_rail.pop('testcase_names', None)

    def pytest_sessionstart(self, session):
        """
        Publish test suite start in Robin
        :param session:
        :return:
        """
        logger.debug(f'[{ROBIN_PREFIX}] Start publishing')
        logger.debug("Service version: %s", self.payload.get("version").get("component_version"))
        if not self.payload.get("version").get("component_version"):
            self.payload["version"]["component_version"] = SerivceVersion.get_sversion(self.payload.get("component"))
            self.bulk_test_results['component_version'] = self.payload["version"]["component_version"]
        try:
            if not self.payload["testsuite"]:
                file_or_dir = session.config.option.file_or_dir
                if file_or_dir:
                    file_or_dir = file_or_dir[0]
                    if platform.system() == "Windows":
                        testsuite = file_or_dir.split('\\')[0]
                        self.bulk_test_results["testsuite"] = testsuite
                        self.payload["testsuite"] = testsuite
                    else:
                        testsuite = file_or_dir.split('/')[0]
                        self.bulk_test_results["testsuite"] = testsuite
                        self.payload["testsuite"] = testsuite
            payload = {"action": "testsuite_status",
                       "payload": copy.deepcopy(self.payload)
                       }
            payload["payload"]["classname"] = "." + session.name
            payload["payload"]["status"] = PYTEST_TO_ROBIN_STATUS['inprogress']
            logger.debug(f"Suite Begin: {payload}")
            response = self.client.post(self.testsuite_api, data=json.dumps(payload))
            logger.debug(response)
            logger.debug("Suite Begin Response: %s", response.json())
            if not response.ok:
                logger.warning(f'[{ROBIN_PREFIX}] Publish test suite failed with status code"{response.status_code}"')
            error = self.client.get_error(response)
            if error:
                logger.warning(f'[{ROBIN_PREFIX}] TestSuite not published for following reason: "{error}"')
        except Exception as e:
            logger.warning(e.args)

    def pytest_sessionfinish(self, session, exitstatus):
        """
        Publish results in TestRail
        :param session:
        :param exitstatus:
        :return:
        """
        logger.debug(f'[{ROBIN_PREFIX}] End publishing')
        try:
            payload = {"action": "testsuite_status",
                       "payload": copy.deepcopy(self.payload)
                       }
            payload["payload"]["classname"] = "." + session.name
            payload["payload"]["status"] = PYTEST_TO_ROBIN_STATUS['completed']
            logger.debug(f"Suite End: {payload}")
            response = self.client.post(self.testsuite_api, data=json.dumps(payload))
            logger.debug(response)
            logger.debug("Suite End Response: %s", response.json())
            if not response.ok:
                logger.warning(f'[{ROBIN_PREFIX}] Publish test suite failed with status code"{response.status_code}"')
            error = self.client.get_error(response)
            if error:
                logger.warning(f'[{ROBIN_PREFIX}] TestSuite not published for following reason: "{error}"')

            # Bulk update test results to Testrail.
            payload = {"action": "add_testrail_test_results",
                       "payload": copy.deepcopy(self.bulk_test_results)
                       }
            logger.debug(f"Testrail Test Results: {payload}")
            response = self.client.post(self.testresults_api, data=json.dumps(payload))
            logger.debug(response)
            logger.debug("Testrail Bulk Update Response: %s", response.json())
            if not response.ok:
                logger.warning(f'[{ROBIN_PREFIX}] Publish results to testrail failed with status code"{response.status_code}"')
            error = self.client.get_error(response)
            if error:
                logger.warning(f'[{ROBIN_PREFIX}] Results not published to Testrail for following reason: "{error}"')
        except Exception as e:
            logger.warning(e.args)


class SerivceVersion:
    """
    Service version capture
    """

    def __init__(self):
        pass

    @staticmethod
    def get_sversion(component):
        """
        Get service version of component under test
        :param component:
        :return: str
        """
        logger.info("Entered get_version method.")
        from pylclient.servicediscovery.servicediscovery_rpc import Discovery
        from pytest_nsconfig.nsconfig import stack, stack_name
        dummy_sversion = '0.0.0'
        logger.debug(f"Stack or env name: {stack_name}")
        logger.debug(f"Component under test : {component}")
        from pylclient.remoteexecute.remoteexecute_rpc import \
            RemoteExecutionClient
        if not stack:
            logger.warning(f"Invalid stack name '{stack_name}'")
            return dummy_sversion
        try:
            service_discover = Discovery()
            if component != 'NA':
                hostlist = service_discover.get_service_hosts(stack_name, component)
            else:
                hostlist = service_discover.get_hosts(stack_name)
        except Exception as e:
            logger.warning(f"Error looking up {component}: {e} - Falling back to version {dummy_sversion}")
            return dummy_sversion
        command = f"dpkg -l|grep '{component}.ns'"+" | awk '{print $3}'"  # pylint disable=W1401
        if hostlist.hosts:
            for host in hostlist.hosts:
                logger.debug("host details :: {host.hostname}.{host.environment}")
                remote_execute = RemoteExecutionClient()
                response = remote_execute.execute(command, host.hostname + "." + host.environment)
                if response.result is not None:
                    lines = response.result.split("\n")
                    logger.debug(f"lines that are found :: {lines}")
                    for line in lines:
                        if not line == "":
                            return line
                    logger.warning(f"No version info on {host.hostname + '.' + host.environment} to parse")
                    return dummy_sversion
                else:
                    logger.warning("Remote-execute 'dpkg' command returned no result for host "
                                   f"{host.hostname + '.' + host.environment}")
                    return dummy_sversion
        else:
            logger.warning(f"Entered invalid component name '{component}' did not find match in service discovery")
            return dummy_sversion
