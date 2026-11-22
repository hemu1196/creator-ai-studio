#!/usr/bin/env python3
"""Advanced single-service entry; use start.sh for managed startup/shutdown."""
import os,sys
from local_runtime import ROOT,environment
env,backend,frontend=environment()
if sys.argv[1]=='backend':
    python=str(ROOT/'backend/venv/bin/python');os.chdir(ROOT)
    os.execve(python,[python,'-m','uvicorn','app.main:app','--no-access-log','--host','127.0.0.1','--port',str(backend)],env)
else:
    os.chdir(ROOT/'frontend')
    os.execvpe('npm',['npm','run','dev','--','--hostname','127.0.0.1','--port',str(frontend)],env)
