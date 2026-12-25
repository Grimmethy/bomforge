#!/usr/bin/env python3
"""Test stub: writes one stderr line, then stays alive. Ignores all arguments."""

import sys
import time

sys.stderr.write("stall 1\n")
sys.stderr.flush()
time.sleep(30)
