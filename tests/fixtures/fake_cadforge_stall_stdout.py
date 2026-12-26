#!/usr/bin/env python3
"""Test stub: writes one stdout line, then stays alive. Ignores all arguments."""

import sys
import time

sys.stdout.write("stall stdout 1\n")
sys.stdout.flush()
time.sleep(30)
