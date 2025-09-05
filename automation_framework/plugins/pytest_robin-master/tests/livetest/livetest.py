# -*- coding: UTF-8 -*-
import pytest
import time

from pytest_robin.plugin import pyrobin


@pyrobin.case('C344', 'C366')
def test_func1():
    time.sleep(0.5)


@pyrobin.case('C345')
def test_func2():
    time.sleep(1.6)
    pytest.fail()


@pyrobin.case('C99999')
def test_func3():
    time.sleep(0.5)


@pyrobin.case('C1788')
def test_func4():
    pytest.skip()


@pyrobin.case('C1789')
def test_func5():
    time.sleep(0.5)
