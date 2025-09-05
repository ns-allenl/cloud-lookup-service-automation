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
   url = https://yoururl.robin.net/
   email = user@email.com
   access_token = <api_key>

   [TESTRUN]
   assignedto_id = 1
   project_id = 2
   suite_id = 3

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

     --robin            Update dashboard and creates and updates testruns with TestRail
     --tr-config=TR_CONFIG
                           Path to the config file containing information about
                           the Robin server (defaults to robin.cfg)
     --tr-url=TR_URL       Robin address you use to access Robin with your
                           web browser (config file: url in API section)
     --tr-access-token=TR_ACCESS_TOKEN
                           Password for the account on the Robin server
                           (config file: password in API section)
     --tr-testrun-project-id=TR_TESTRUN_PROJECT_ID
                           ID of the project the test run is in (config file:
                           project_id in TESTRUN section)
     --tr-testrun-suite-include-all
                           Include all test cases in specified test suite when
                           creating test run (config file: include_all in TESTRUN
                           section)
     --tr-testrun-name=TR_TESTRUN_NAME
                           Name given to testrun, that appears in TestRail
                           (config file: name in TESTRUN section)
     --tr-run-id=TR_RUN_ID
                           Identifier of testrun, that appears in TestRail. If
                           provided, option "--tr-testrun-name" will be ignored
     --tr-no-ssl-cert-check
                           Do not check for valid SSL certificate on TestRail
                           host
     --tr-close-on-complete
                           Close a test plan or test run on completion.
     --tr-dont-publish-blocked
                           Do not publish results of "blocked" testcases in
                           TestRail
     --tr-skip-missing
                           Skip test cases that are not present in testrun
     --tr-joburl
                           Jenkins job url that is used to trigger the run
     --tr-dc
                           Details of datacenter on which tests are getting triggered.
     --tr-sversion
                           Release/Sprint version of a services under tests.
     --tr-test-type
                           Type of tests that are being executed.

You can also use the `View page source <_sources/index.rst.txt>`_ link at the
top-right of the page to see the rst source for this page.

If you have other (simple) questions about how to use Sphinx, feel free to hit
me up on slack (@pdunna) or send me an `email <mailto:pdunna@netskope.com>`_.

.. autosummary::
   :toctree: _autosummary
   :caption: pytest_robin
   :template: custom-module-template.rst
   :recursive:

   pytest_robin
