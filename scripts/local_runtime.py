#!/usr/bin/env python3
"""Loopback-only launcher. Never stops processes it did not start."""
import argparse, json, os, signal, socket, subprocess, sys, time, urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
STATE=ROOT/'.local-run'

def environment():
    env=dict(os.environ)
    # Cloud credentials are never needed by the local app or inherited by it.
    for key in list(env):
        if key.startswith(('S3_', 'SUPABASE_', 'NEXT_PUBLIC_SUPABASE_', 'CREATOR_ADMIN_')) or key=='DATABASE_URL':env.pop(key,None)
    config=ROOT/'.env.local'
    if config.exists():
        allowed={'MAX_UPLOAD_SIZE_BYTES','LOCAL_MIN_FREE_BYTES','LOCAL_TEMP_CLEANUP','LOCAL_TEMP_RETENTION_HOURS','LOCAL_EXPORT_RETENTION_DAYS','CREATOR_STUDIO_STORAGE_DIR','FFMPEG_PATH','FFPROBE_PATH','VOICE_SERVICE_URL','VOICE_SERVICE_TOKEN','CREATOR_BACKEND_PORT','CREATOR_FRONTEND_PORT','CREATOR_PRIVATE_DIR'}
        for line in config.read_text().splitlines():
            key,sep,value=line.partition('=')
            if sep and key.strip() in allowed:env[key.strip()]=value.strip().strip('"').strip("'")
    env.update(CREATOR_MODE='local',PYTHONPATH=str(ROOT/'backend'),CREATOR_ALLOW_MODEL_DOWNLOAD='false',NEXT_PUBLIC_SUPABASE_URL='',NEXT_PUBLIC_SUPABASE_ANON_KEY='',NEXT_PUBLIC_API_URL='')
    backend=int(env.get('CREATOR_BACKEND_PORT','8000'));frontend=int(env.get('CREATOR_FRONTEND_PORT','3000'))
    env['BACKEND_URL']=f'http://127.0.0.1:{backend}'
    env['CREATOR_ALLOWED_ORIGINS']=f'http://localhost:{frontend},http://127.0.0.1:{frontend}'
    return env,backend,frontend

def identity(pid):
    result=subprocess.run(['ps','-p',str(pid),'-o','lstart='],capture_output=True,text=True)
    return result.stdout.strip() if result.returncode==0 else ''

def stop():
    path=STATE/'processes.json'
    if not path.exists():print('No app processes recorded.');return
    state=json.loads(path.read_text())
    for proc in state['processes']:
        current=identity(proc['pid'])
        if not current or current[:24]!=proc['identity'][:24]:continue
        try:os.killpg(proc['pid'],signal.SIGTERM)
        except ProcessLookupError:pass
    print('Stop requested for this launcher’s processes only.')

def health():
    _,backend,frontend=environment();ok=True
    for label,url in [('Backend',f'http://127.0.0.1:{backend}/api/ready'),('Editor',f'http://127.0.0.1:{frontend}/')]:
        try:
            with urllib.request.urlopen(url,timeout=5) as response:print(f'{label}: PASS ({response.status})')
        except Exception:print(f'{label}: FAIL — not ready');ok=False
    return 0 if ok else 1

def start():
    env,backend,frontend=environment()
    python=ROOT/'backend/venv/bin/python'
    if not python.exists():sys.exit('Run ./setup.sh first.')
    for port in (backend,frontend):
        with socket.socket() as sock:
            sock.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
            try:sock.bind(('127.0.0.1',port))
            except OSError:sys.exit(f'Port {port} is already occupied. Stop its owner or choose another port in .env.local. No process was stopped.')
    STATE.mkdir(exist_ok=True);os.chmod(STATE,0o700)
    processes=[];handles=[]
    def shutdown(*_):
        for proc in processes:
            if proc.poll() is None:
                try:os.killpg(proc.pid,signal.SIGTERM)
                except ProcessLookupError:pass
    signal.signal(signal.SIGTERM,shutdown);signal.signal(signal.SIGINT,shutdown)
    try:
        commands=[([str(python),'-m','uvicorn','app.main:app','--no-access-log','--host','127.0.0.1','--port',str(backend)],ROOT,'backend'),(['npm','run','dev','--','--hostname','127.0.0.1','--port',str(frontend)],ROOT/'frontend','frontend')]
        state=[]
        for command,cwd,name in commands:
            handle=open(STATE/(name+'.log'),'a');handles.append(handle);os.chmod(handle.name,0o600)
            proc=subprocess.Popen(command,cwd=cwd,env=env,stdout=handle,stderr=subprocess.STDOUT,start_new_session=True);processes.append(proc)
            state.append({'pid':proc.pid,'identity':identity(proc.pid)})
        (STATE/'processes.json').write_text(json.dumps({'processes':state}));os.chmod(STATE/'processes.json',0o600)
        print(f'Local Mode: http://localhost:{frontend} — no cloud login required. Logs: .local-run/; stop with Ctrl+C or ./stop.sh',flush=True)
        while all(proc.poll() is None for proc in processes):time.sleep(1)
        if any(proc.returncode not in (None,0,-signal.SIGTERM) for proc in processes):print('A service stopped. Check .local-run logs and TROUBLESHOOTING.md.',flush=True)
    finally:
        shutdown()
        for proc in processes:
            try:proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                try:os.killpg(proc.pid,signal.SIGKILL)
                except ProcessLookupError:pass
                proc.wait()
        for handle in handles:handle.close()
        # State may only be removed by its owning launcher.
        path=STATE/'processes.json'
        if path.exists() and json.loads(path.read_text()).get('processes')==state:path.unlink()

if __name__=='__main__':
    action=argparse.ArgumentParser();action.add_argument('action',choices=['start','stop','health']);args=action.parse_args()
    if args.action=='start':start()
    elif args.action=='stop':stop()
    else:sys.exit(health())
