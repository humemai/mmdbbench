import jpype

jpype.startJVM()


class Number:
    def __index__(self):
        next(iter([]))


jpype.JInt(Number())
