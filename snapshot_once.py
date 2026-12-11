#!/usr/bin/env python3
"""Cron entry: snapshot the demo subnet set once. Stdlib only, no wallet, read-only."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from forensics.snapshot import take_all, DEFAULT_NETUIDS
from forensics.client import subtensor_block

if __name__ == "__main__":
    netuids = [int(x) for x in sys.argv[1:]] or DEFAULT_NETUIDS
    try: print("subtensor_block", subtensor_block())
    except Exception as e: print("subtensor_block ERR", e)
    for e in take_all(netuids):
        print(json.dumps(e))
