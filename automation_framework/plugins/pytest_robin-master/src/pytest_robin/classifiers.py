"""
.. :module:: pytest_robin.classifiers.py
   :platform: Linux
   :synopsis: robin classifiers

   :copyright: (c) 2021 Netskope, Inc. All rights reserved.
"""
from enum import Enum, EnumMeta


class RobinEnumMeta(EnumMeta):
    """
    Enum meta class
    """
    def __contains__(cls, item):
        try:
            cls(item)
        except ValueError:
            return False
        else:
            return True


class TestType(Enum, metaclass=RobinEnumMeta):
    """
    test type - unittest, component, integration, end-to-end
    """
    UNITTEST = 'unittest'
    COMPONENT = 'component'
    INTEGRATION = 'integration'
    END2END = 'end-to-end'

    @classmethod
    def list(cls):
        """
        list enums
        :return: list
        """
        return list(map(lambda test_type: test_type.value, cls))


class Kind(Enum, metaclass=RobinEnumMeta):
    """
    kind - functional, performance
    """
    FUNCTIONAL = 'functional'
    PERFORMANCE = 'performance'

    @classmethod
    def list(cls):
        """
        list enums
        :return: list
        """
        return list(map(lambda kind: kind.value, cls))


class Env(Enum, metaclass=RobinEnumMeta):
    """
    Robin Env - localtest, prod, nonprod
    """
    LOCALTEST = 'insights-ingestion-staging.netskope.io'
    NONPROD = 'insights-ingestion.netskope.io'
    PROD = 'insights-ingestion.netskope.io'
    COMMERCIAL  = 'insights-ingestion-prod.netskope.io'

    @classmethod
    def has_name(cls, name):
        """
        check enum name
        :param name:
        :return: str
        """
        return name in cls.__members__  # pylint: disable=E1101 #3941

    @classmethod
    def list(cls):
        """
        list enum
        :return: list
        """
        return list(map(lambda env: env.name, cls))

    @classmethod
    def get_vlaue(cls, name):
        """
        get enum value
        :param name:
        :return: str
        """
        return str(getattr(cls, name))

    def __str__(self):
        return str(self.value)
