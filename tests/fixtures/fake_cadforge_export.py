#!/usr/bin/env python3
"""Stand-in for a venv interpreter in tests.

Prints its argv as one JSON line on stdout, then a fixed set of progress lines
on stdout and stderr, and exits with the code in the FAKE_EXIT_CODE environment
variable (default 0). It never imports cadforge.
"""

import json
import os
import sys

print(json.dumps({"argv": sys.argv}), flush=True)
print("progress 1", flush=True)
print("warning 1", file=sys.stderr, flush=True)
print("progress 2", flush=True)
sys.exit(int(os.environ.get("FAKE_EXIT_CODE", "0")))
