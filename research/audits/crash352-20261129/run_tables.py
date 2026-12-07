import sys, textwrap
here, jobs_tsv = sys.argv[1], sys.argv[2]
src = open(here + '/fill.py', encoding='utf-8').read().split("text = open(")[0]
exec(compile(src, 'fill_tables', 'exec'))
print('\n'.join(tab)); print(); print('\n'.join(rate[:12])); print()
print('known runs seen:', seen)
for j in jobs:
    if j[0] in known: print('  known', j[0], 'attempt', j[1], j[3], j[7])
for j in failed:
    if j[0] not in known: print('  other failure', j[0], 'attempt', j[1], j[4], j[8] if len(j) > 8 else '')
sketch = '''
def _needs_windows_avx_workaround() -> bool:
    """JDK-8365196: some Windows kernels lose AVX state when a thread resumes from an exception."""
    if sys.platform != "win32" or platform.machine().upper() != "AMD64":
        return False
    version = sys.getwindowsversion()
    if version.build not in (26100, 26200):
        return False
    if version.product_type != 1:  # Windows Server 2025: no fixed kernel known
        return True
    import winreg

    path = r"SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion"
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path) as key:
        ubr, _ = winreg.QueryValueEx(key, "UBR")
    return ubr < 7922


if _needs_windows_avx_workaround() and not any(
    arg.startswith(("-XX:UseAVX=", "-XX:MaxVectorSize=")) for arg in merged_args
):
    merged_args += ["-XX:UseAVX=2", "-XX:MaxVectorSize=16"]
'''
compile(sketch, 'sketch', 'exec'); print('sketch compiles')
