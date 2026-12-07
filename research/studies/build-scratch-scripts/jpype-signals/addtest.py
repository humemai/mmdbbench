import sys
tree = sys.argv[1]
p = tree + '/test/jpypetest/test_signals.py'
s = open(p).read()
s += '''
    def testSigTermStopsProcess(self):
        # Without a Python handler SIGTERM stops the process the way it stops
        # a JVM that handles it itself: the shutdown hooks run and the exit
        # status is 128 + SIGTERM.
        ready, stopped, returncode, reports, stderr = _sigterm_child(wait=20)
        self.assertEqual(ready, "READY", stderr)
        self.assertEqual(reports, [], "the JVM wrote a crash report\\n" + stderr)
        self.assertTrue(stopped, "still running 20 s after SIGTERM\\n" + stderr)
        self.assertEqual(returncode, 128 + signal.SIGTERM, stderr)
'''
open(p, 'w').write(s)
