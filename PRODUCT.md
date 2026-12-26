# Who this helps
A student who has just generated a feature needs to know whether the saved data survives refresh. A small team needs a reproducible failure with the command, file, expected behaviour and a proposed correction.

## Current workflow
Register a directory, inspect setup and source markers, review evidence, then export or rescan. No scripts run. The sample intentionally lacks build and test scripts and a lockfile. Its first source line has an unfinished-work marker.

## Product goal
Turn a requirement into an independently verifiable test. The first target is a local app with document history. Create a test record, reload and check the same record. Capture failure evidence, test a proposed correction in isolation and rerun the original unchanged assertion before claiming a fix. Measure false alarms, missed failures, time and cost against a fixed set of examples.
