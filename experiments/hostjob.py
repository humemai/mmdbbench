"""What a host job's containers carry (humem-ops#971). Standard library only, no other import, so every harness can use it.

Under a host job the Worker sets HUMEMOPS_JOB to the name of the job's unit. A container runs under the Docker daemon, outside
the job's unit, and the Worker counts its load as the job's own only when its label `humemops.job` names that unit; any
other container on the host reads as foreign load and voids a timed run. So every `docker run` of this harness adds
JOB_LABEL. Empty when HUMEMOPS_JOB is not set (a run by hand, a test), so nothing changes there."""

import os

JOB_LABEL = ("--label", f"humemops.job={os.environ['HUMEMOPS_JOB']}") if os.environ.get("HUMEMOPS_JOB") else ()
