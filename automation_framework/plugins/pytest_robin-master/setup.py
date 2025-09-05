# -*- coding: utf-8 -*-
"""
.. :module:: setup.py
   :platform: Linux
   :synopsis: Setup for the pytest_robin package.

   :copyright: (c) 2019 Netskope, Inc. All rights reserved.
.. moduleauthor:: Pradeep Dunna <pdunna@netskope.com> (Aug 06, 2019)
"""
import os
import re
import zipfile

from setuptools import setup, find_packages
import urllib.request

del os.link  # don't use hard-links (hack for distutils + virtualbox filesystem)

# process the version file
VERSIONFILE = "src/pytest_robin/_version.py"
VERSION_STR = ''
with open(VERSIONFILE, 'rt') as fp:
    _VFILECONTENT = fp.read()
    _VERSION_REGEX = r"^__version__ = ['\"]([^\"]*)['\"]"
    _MATCH = re.search(_VERSION_REGEX, _VFILECONTENT, re.M)
    if _MATCH:
        VERSION_STR = _MATCH.group(1)
    else:
        raise RuntimeError("Unable to parse version file '%s'." % VERSIONFILE)

# Add your python scripts/services/apps here
PYSCRIPTS = [

]

# Add all non-python scripts here (e.g., bash, pyproject-wrap-app scripts, etc.)
NON_PYSCRIPTS = [

]

SCRIPTS = PYSCRIPTS + NON_PYSCRIPTS

setup(
    name='pytest_robin',
    version=VERSION_STR,
    author='''Pradeep Dunna''',
    author_email='pdunna@netskope.com',
    url='https://www.netskope.com',
    description='''sample pytest plugin created for testing.''',
    long_description=open('README.rst').read(),
    license='Proprietary',
    zip_safe=False,
    setup_requires=['setuptools'],
    include_package_data=True,
    install_requires=[
        "pytest~=7.4.4",
        "requests>=2.22.0",
        "google-api-core",
        'grpcio-tools',
        'pylcommon>=2.2.0',
        'pylclient>=2.2.0',
        'pytest-nsconfig',
        'importlib-metadata',
        "docstring-parser",
        "PyYAML"
    ],
    packages=find_packages('src'),
    package_dir={'': 'src'},
    scripts=SCRIPTS,
    # make sure we never accidently upload to PyPI
    classifiers=[
        'Private :: Do Not Upload'
    ],
    entry_points={
        'pytest11': [
            'pytest-robin = pytest_robin.conftest',
        ],
    },
    dependency_links=[
        # location to your egg file
        # "/home/nsadmin/.cache/netskope/build/python_packages"
        "https://artifactory-rd.netskope.io/artifactory/api/pypi/ns-pypi/simple"
    ],
)
