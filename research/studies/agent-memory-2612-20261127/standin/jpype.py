"""STAND-IN for jpype in a dry run: answers the one runtime query of am.py; nothing starts."""


class _Runtime:
    def getRuntime(self):
        return self

    def maxMemory(self):
        return 4 << 30

    def availableProcessors(self):
        return 12


def JClass(_name):
    return _Runtime()
