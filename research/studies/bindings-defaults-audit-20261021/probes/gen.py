import sys, tomllib
v = sys.argv[1]
p = tomllib.load(open("pyproject.toml", "rb"))["project"]
deps = list(p["dependencies"])
for extra in ("test", "vector", "examples", "arrow", "pandas"):
    deps += p["optional-dependencies"][extra]
print("# /// script")
print(f'# requires-python = "=={v}.*"')
print("# dependencies = [")
for d in deps:
    print('#   "' + d + '",')
print("# ]")
print("# [tool.uv]")
print('# resolution = "lowest-direct"')
print("# ///")
