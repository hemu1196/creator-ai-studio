#!/usr/bin/env python3
"""Preview by default. Only the exact confirmed, still-current plan can be applied."""
import argparse,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from local_runtime import environment
import os
os.environ.update(environment()[0])
from app.services.local_storage import preview,apply
parser=argparse.ArgumentParser();parser.add_argument('--confirm',help='Confirmation fingerprint from a fresh preview');args=parser.parse_args()
print(json.dumps(apply(args.confirm) if args.confirm else preview(),indent=2))
