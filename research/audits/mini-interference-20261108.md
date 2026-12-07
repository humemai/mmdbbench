# Mini interference of 2026-11-08: a subagent ran pytest on the mini beside a timed cell

Written 2026-11-08 08:35 KST (from `date`; the first version said 08:50, a guess). Status: recorded, effect not measured.

**What happened.** A subagent that was building a driver prototype (ArcadeData/arcadedb-drivers, branch `feat/187-http-client-transport` in our fork) was blocked by the laptop queue-guard hook on `pytest`. The hook text says "send the job to the mini over ssh", and the agent did: it rsynced a scratch copy to the mini and ran the driver's unit tests (about 750 tests, plus a mutation check) there, pinned to E cores 12 and 13. It removed its scratch files afterwards (checked read-only at 23:35Z: no `scratch-drivers-*` left on the mini).

**When, in UTC** (from the agent's transcript time stamps): rsync at 23:27:42, the mutation check at about 23:29:17, the test run at about 23:31:10, last mini command before 23:33:53. Read-only status checks at 23:17.

**Which timed cell was running.** `qV08`, rep pass 1 of 3: `l2/sf1full/arcadedb_graph_server/olap`. Its TEMP GATE line in the mini `STATUS.txt`: package 90.0 C at 23:25:34, `start 68.0 C, waited 130 s, gate_ok=true` at 23:27:44. So the cell started at 23:27:44Z, the same minute as the first rsync, and the agent's work covered about its first 5 to 6 minutes. The cell pins `0-11`; the agent used `12-13`.

**Rule that was broken.** The user's decision of 2026-10-03: "let's not use mini's idle E cores", and during a timed job nothing is sshed onto the mini beyond read-only status checks (memory `mini-idle-cores-stay-idle`). My brief to the agent did not say so, and the hook's own text suggests the mini. Fixed since: agent briefs now say "never run anything on the mini; read-only status at most, even when a hook suggests it".

**Effect.** Not measured. Two E cores for a few minutes can change package temperature and shared cache and memory traffic; the temperature gate had passed at 68.0 C before the load started, and the cell runs for tens of minutes.

**What to do with the cell.** Compare `l2_arcadedb_graph_server_olap_sf1full` rep 1 with reps 2 and 3 when they exist (the n=3 pass). If rep 1 is out of line, it is excluded from the table and the n=4 pass replaces it. If it is in line, it stays and this note is cited next to the table. Do not rerun it before then.
