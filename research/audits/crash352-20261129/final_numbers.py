import math, sys
j = [l.rstrip('\n').split('\t') for l in open(sys.argv[1]) if l.strip()]
u = list({(x[0], x[7], x[4]): x for x in j}.values())
n = len(u); fails = sorted([x for x in u if x[3] == 'failure'], key=lambda x: x[4])
k = len(fails)
for x in fails: print(x[4][:10], x[0], 'attempt', x[1], x[7].split('(')[1].rstrip(')'))
p = k / n; z = 1.96
c = (p + z*z/(2*n)) / (1 + z*z/n); h = z * math.sqrt(p*(1-p)/n + z*z/(4*n*n)) / (1 + z*z/n)
print(f'executions {n}, crash failures {k}, per job {100*p:.1f}%, Wilson {100*(c-h):.1f}% to {100*(c+h):.1f}%')
for lab, q in (('per job', p), ('third', p/3), ('tenth', p/10)):
    print(f'{lab}: q={100*q:.2f}% n95={math.ceil(math.log(0.05)/math.log(1-q))} n_for_8={math.ceil(8/q)}')
sketch = '''
def _needs_windows_avx_workaround() -> bool:
    """JDK-8365196: some Windows kernels lose AVX state when a thread resumes from an exception."""
    return (
        sys.platform == "win32"
        and platform.machine().upper() == "AMD64"
        and 26100 <= sys.getwindowsversion().build < 28000
    )

if _needs_windows_avx_workaround() and not any(
    arg.startswith(("-XX:UseAVX=", "-XX:MaxVectorSize=")) for arg in merged_args
):
    merged_args += ["-XX:UseAVX=2", "-XX:MaxVectorSize=16"]
'''
compile(sketch, 'sketch', 'exec'); print('sketch compiles')
