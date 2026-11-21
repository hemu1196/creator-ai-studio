#!/usr/bin/env python3
"""Read-only PostgreSQL schema audit. Reads DATABASE_URL from environment, never logs it.
Does not import app.main, create tables, run migrations or read application row contents.
"""
import json,os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))

def audit():
    from sqlalchemy import create_engine,text,inspect
    from app.database import Base
    from app import models,voice_models,v6_models
    url=os.environ.get('DATABASE_URL','')
    if not url.startswith('postgresql'):raise ValueError('PostgreSQL configuration required')
    engine=create_engine(url,hide_parameters=True,connect_args={'options':'-c default_transaction_read_only=on','connect_timeout':10})
    result={'read_only':True,'missing_tables':[],'missing_columns':{},'rls_disabled':[],'browser_roles_with_table_access':[]}
    try:
        with engine.connect() as c:
            assert c.execute(text('SHOW transaction_read_only')).scalar()=='on'
            inspector=inspect(c);existing=set(inspector.get_table_names(schema='public'))
            roles=c.execute(text("SELECT rolname FROM pg_roles WHERE rolname IN ('anon','authenticated')")).scalars().all()
            for name,table in Base.metadata.tables.items():
                if name not in existing:result['missing_tables'].append(name);continue
                missing=sorted(set(table.columns.keys())-{x['name'] for x in inspector.get_columns(name,schema='public')})
                if missing:result['missing_columns'][name]=missing
                if not c.execute(text("SELECT relrowsecurity FROM pg_class WHERE oid=to_regclass(:name)"),{'name':'public.'+name}).scalar():result['rls_disabled'].append(name)
                for role in roles:
                    if c.execute(text("SELECT has_table_privilege(:role,:name,'SELECT,INSERT,UPDATE,DELETE')"),{'role':role,'name':'public.'+name}).scalar():result['browser_roles_with_table_access'].append({'role':role,'table':name})
            result['expected_table_count']=len(Base.metadata.tables)
            result['browser_roles_present']=roles
            result['database_table_owner_or_bypass']=c.execute(text("SELECT rolsuper OR rolbypassrls FROM pg_roles WHERE rolname=current_user")).scalar() or all(c.execute(text("SELECT tableowner=current_user FROM pg_tables WHERE schemaname='public' AND tablename=:name"),{'name':n}).scalar() for n in Base.metadata.tables if n in existing)
            result['status']='PASS' if not any(result[k] for k in ('missing_tables','missing_columns','rls_disabled','browser_roles_with_table_access')) else 'FAIL'
            result['scope']='Schema presence, column presence and RLS/role grants only; not a full Auth or application acceptance test.'
            return result
    finally:engine.dispose()

if __name__=='__main__':
    try:
        result=audit();print(json.dumps(result,indent=2));sys.exit(0 if result['status']=='PASS' else 1)
    except Exception as exc:
        # SQLAlchemy/driver exception messages can contain passwords or connection URLs.
        print(json.dumps({'status':'FAIL','error_type':type(exc).__name__,'detail':'Read-only database inspection failed. Check the local connection settings and permissions; no credential details logged.'}));sys.exit(1)
