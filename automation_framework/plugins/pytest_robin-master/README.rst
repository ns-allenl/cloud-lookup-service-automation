pytest-robin
===============

This is a pytest plugin for reporting test results to a centrailzed dashboard and also update testrail like; creating/editing testplans or testruns based
on pytest markers. The results of the collected tests will be updated against Robin dashboard and testplan/testrun in TestRail.

Installation
------------

::

   pip install pytest-robin

Configuration
-------------

Config for Pytest tests
~~~~~~~~~~~~~~~~~~~~~~~

Add a marker to the tests that will be picked up to be added to the run.

.. code:: python

   from pytest_robin.plugin import pyrobin

   @pyrobin.case('C1234', 'C5678')
   def test_bar():
       # test code goes here

   # OR

   # name attribute in the maker points to the test name in testrail.

   from pytest_robin.plugin import pyrobin

   @pyrobin.case(name="Pyest functional testrail 001")
   def test_bar():
       # test code goes here

See a `more detailed example here <tests/livetest/livetest.py>`__.

Config for Robin
~~~~~~~~~~~~~~~~~~~

-  Settings file template config:

.. code:: ini

   [API]
   env = localtest
   user-email = user@email.com

   [TESTRUN]
   project_id = 2
   suite_id = 3
   dc=qa.local
   test_type=integration
   testrun_name=test_run_dummy_robin
   slack_channel=nsflight-robin-nsproxy
   service_version=1.develop.90.1211

Or

-  Set command line options (see below)

Usage
-----

Basically, the following command will create a testrun in TestRail, add
all marked tests to run. Once the all tests are finished they will be
updated in Robin dashboard and in Robin:

.. code:: bash

   py.test --robin --tr-config=<settings file>.cfg

All available options
~~~~~~~~~~~~~~~~~~~~~

::

  --robin               Create and update testruns with Robin
  --tr-config=TR_CONFIG
                        Path to the config file containing information about the Robin server (defaults to robin.cfg)
  --tr-env=TR_ENV       Robin environment to which data need to be sent, "localtest" - Used for testing/evaluating features implemented on robin,"nonprod" - Send test results ran on local/custom stacks,"prod" - Send test results ran on
                        production stacks
  --tr-user-email=USER-EMAIL
                        User email to communicate with robin.
  --tr-timeout=TR_TIMEOUT
                        Set timeout for connecting to Robin server
  --tr-testsuite=TESTSUITE
                        TestSuite name
  --tr-project-id=TR_PROJECT_ID
                        ID of the testrail project(config file: project_id in TESTRUN section)
  --tr-suite-id=TR_SUITE_ID
                        ID of the testrail testsuite(config file: suite_id in TESTRUN section)
  --tr-testrun-name=TR_TESTRUN_NAME
                        Name given to testrun, that appears in TestRail and Robin (config file: testrun_name in TESTRUN section)
  --tr-testrun-id=TR_TESTRUN_ID
                        id given to testrun, that appears in TestRail and Robin (config file: testrun_id in TESTRUN section)
  --tr-milestone-name=TR_MILESTONE_NAME
                        Name given to milestone, that appears in TestRail and Robin (config file: milestone_name in TESTRUN section)
  --tr-milestone-id=TR_MILESTONE_ID
                        id given to milestone, that appears in TestRail and Robin (config file: milestone_id in TESTRUN section)
  --tr-joburl=JOBURL    Jenkins job url that is used to trigger the run.
  --tr-dc=DC            Details of datacenter on which tests are getting triggered.If commandline argument "--stack" is passed, it takes precedence over this.
  --tr-component=COMPONENT
                        Component under test. example -(dlpsvc)
  --tr-kind=KIND        kind of tests that are being executed. Enter from this list - [functional, performance]
  --tr-test-type=TEST_TYPE
                        Type of tests that are being executed. Enter from this list - [unittest, component, integration, end-to-end]
  --tr-slack-channel=SLACK_CHANNEL
                        Slack channel name to where robin notification are redirected.Can provide one or more of channels, separated by comma.
  --tr-service-version=SERVICE_VERSION
                        Service/Component under test build and version number (example: 1.develop-79.0.0.567)
  --tr-release-version=RELEASE_VERSION
                        Product release version(example: 79.0.0)
  --tr-service-tag={release,change_management}
                        Service tag for PDVs, accepts either "release" or "change management"
  --tr-custom-tag={mpas,dpas,mp,dp}
                        Custom tag for PDVs, accepts either "mpas" or "dpas"
  --tr-test-categories=[{pdv,regression,feature,solution,smoke,bat,sanity,tss,forensic,orig_file} [{pdv,regression,feature,solution,smoke,bat,sanity,tss,forensic,orig_file} ...]]
                        Category the tests fall under. One or more of [pdv, regression, feature, solution, smoke, bat, sanity, tss, forensic, orig_file] or with td_, forensic_, orig_file_ prefixed list, separated by space.
  --tr-script-version=SCRIPT_VERSION
                        Provide which version of the test script your running.
  --tr-create-metadata  Create testcases meta data using test function definitions
  --tr-collect-format=COLLECT_FORMAT
                        Saves collected test items in the specified format [yaml, json, csv], default csv
  --tr-create-testcases
                        Create test cases in Testrail
  --tr-update-testcases
                        Update test cases in Testrail
  --tr-read-format=READ_FORMAT
                        Saves collected test items in the specified format [yaml, json, csv, docstrings], default docstrings

