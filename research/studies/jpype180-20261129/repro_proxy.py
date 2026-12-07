import jpype

jpype.startJVM()


def get():
    next(iter([]))


supplier = jpype.JProxy("java.util.function.Supplier", dict={"get": get})
jpype.JClass("java.util.Optional").empty().orElseGet(supplier)
