"""Offline SDK contract tests; live B2 acceptance uses scripts/check_b2_storage.py."""
from urllib.parse import urlsplit,parse_qs
import pytest
from botocore.stub import Stubber
from app.services import object_storage as storage

@pytest.fixture
def configured(monkeypatch):
    for name in list(__import__('os').environ):
        if name.startswith('S3_'):monkeypatch.delenv(name)
    for name,value in dict(ENDPOINT_URL='https://s3.us-west-004.backblazeb2.com',REGION='us-west-004',BUCKET='media-test',ACCESS_KEY_ID='media-key',SECRET_ACCESS_KEY='media-secret',VOICE_BUCKET='voice-test',VOICE_ENDPOINT_URL='https://s3.eu-central-003.backblazeb2.com',VOICE_REGION='eu-central-003',VOICE_ACCESS_KEY_ID='voice-key',VOICE_SECRET_ACCESS_KEY='voice-secret').items():monkeypatch.setenv('S3_'+name,value)
    storage.client.cache_clear();storage.voice_client.cache_clear()
    yield monkeypatch
    storage.client.cache_clear();storage.voice_client.cache_clear()

def test_separate_clients_and_signed_credentials(configured):
    media=storage.client();voice=storage.voice_client()
    assert media.meta.region_name=='us-west-004' and voice.meta.region_name=='eu-central-003'
    for client,key,bucket in [(media,'media-key','media-test'),(voice,'voice-key','voice-test')]:
        url=client.generate_presigned_url('get_object',Params={'Bucket':bucket,'Key':'private/file.mp4'},ExpiresIn=900)
        assert parse_qs(urlsplit(url).query)['X-Amz-Credential'][0].startswith(key+'/')
        assert urlsplit(url).path=='/'+bucket+'/private/file.mp4'
        assert client.meta.config.request_checksum_calculation=='when_required'

@pytest.mark.parametrize('setting,value',[('REGION','auto'),('REGION','us-east-005'),('ENDPOINT_URL','http://s3.us-west-004.backblazeb2.com'),('ENDPOINT_URL','https://s3.us-west-004.backblazeb2.com/bucket')])
def test_reject_bad_endpoint_region(configured,setting,value):
    configured.setenv('S3_'+setting,value)
    with pytest.raises(ValueError):storage.settings()

def test_partial_voice_key_fails_closed(configured):
    configured.delenv('S3_VOICE_SECRET_ACCESS_KEY')
    with pytest.raises(ValueError):storage.voice_client()

def test_legacy_r2_fallback(configured):
    for name in ('ENDPOINT_URL','REGION','ACCESS_KEY_ID','SECRET_ACCESS_KEY'):configured.delenv('S3_VOICE_'+name)
    configured.setenv('S3_ENDPOINT_URL','https://account.r2.cloudflarestorage.com');configured.setenv('S3_REGION','auto')
    assert storage.settings(True)['aws_access_key_id']=='media-key'
    assert storage.settings(True)['bucket']=='voice-test'
    assert storage.settings(True)['region_name']=='auto'
    assert not storage.settings(True)['b2']

def test_b2_counts_all_versions_and_deletes_exact_key(configured):
    c=storage.client()
    versions=[{'Key':'users/alice/file','VersionId':'one','Size':3},{'Key':'users/alice/file','VersionId':'two','Size':7}]
    with Stubber(c) as stub:
        stub.add_response('list_object_versions',{'Versions':versions},{'Bucket':'media-test','Prefix':'users/alice/'})
        assert storage.usage('alice')==10
        stub.add_response('list_object_versions',{'Versions':versions+[{'Key':'users/alice/file-other','VersionId':'leave','Size':2}],'DeleteMarkers':[{'Key':'users/alice/file','VersionId':'marker'}]}, {'Bucket':'media-test','Prefix':'users/alice/file'})
        for version in ('one','two','marker'):stub.add_response('delete_object',{}, {'Bucket':'media-test','Key':'users/alice/file','VersionId':version})
        storage.delete_key('users/alice/file');stub.assert_no_pending_responses()

def test_voice_usage_and_deletion_use_voice_bucket(configured):
    with Stubber(storage.voice_client()) as stub:
        stub.add_response('list_object_versions',{'Versions':[{'Key':'voices/alice/profile/ref','VersionId':'old','Size':17}]},{'Bucket':'voice-test','Prefix':'voices/alice/'})
        assert storage.usage('alice',voice=True)==17
        stub.add_response('list_object_versions',{'Versions':[{'Key':'voices/alice/profile/ref','VersionId':'old','Size':17}]},{'Bucket':'voice-test','Prefix':'voices/alice/'})
        stub.add_response('delete_object',{}, {'Bucket':'voice-test','Key':'voices/alice/profile/ref','VersionId':'old'})
        storage.delete_prefix('voices/alice/',voice=True);stub.assert_no_pending_responses()

def test_abort_idempotent_but_permission_failures_surface(configured):
    from types import SimpleNamespace
    from botocore.exceptions import ClientError
    record=SimpleNamespace(object_key='users/alice/upload',upload_id='upload-id')
    params={'Bucket':'media-test','Key':record.object_key,'UploadId':record.upload_id}
    with Stubber(storage.client()) as stub:
        stub.add_client_error('abort_multipart_upload',service_error_code='NoSuchUpload',http_status_code=404,expected_params=params)
        storage.abort_session(record)
        stub.add_client_error('abort_multipart_upload',service_error_code='AccessDenied',http_status_code=403,expected_params=params)
        with pytest.raises(ClientError):storage.abort_session(record)

def test_multipart_signature_binds_part_size_and_number(configured):
    params={'Bucket':'media-test','Key':'users/alice/upload','UploadId':'upload-id','PartNumber':2,'ContentLength':123}
    query=parse_qs(urlsplit(storage.client().generate_presigned_url('upload_part',Params=params,ExpiresIn=37)).query)
    assert 'content-length' in query['X-Amz-SignedHeaders'][0]
    assert query['partNumber']==['2'] and query['X-Amz-Expires']==['37']

def test_expired_cleanup_preserves_tenant_and_active_uploads(configured,tmp_path):
    from datetime import datetime,timedelta
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session
    from app.database import Base
    from app.models import UploadSession
    from app.security import configure_tenant_session
    from app import v6_models,voice_models  # Register tables referenced by tenant security.
    engine=create_engine('sqlite:///'+str(tmp_path/'uploads.db'));Base.metadata.create_all(engine)
    now=datetime.utcnow()
    configured.setattr(storage,'delete_key',lambda key:None)
    configured.setattr(storage,'STORAGE_DIR',tmp_path)
    with Session(engine) as db:
        for id,owner,expires in [('old','alice',now-timedelta(hours=1)),('active','alice',now+timedelta(hours=1)),('other','bob',now-timedelta(hours=1))]:
            db.add(UploadSession(id=id,owner_id=owner,project_id=id,filename='file.mp4',file_size=1,object_key=f'users/{owner}/{id}',upload_id=id,local_path=str(tmp_path/(id+'.mp4')),settings_json='{}',expires_at=expires))
        db.commit()
    with Session(engine) as db,Stubber(storage.client()) as stub:
        configure_tenant_session(db,'alice')
        stub.add_response('abort_multipart_upload',{}, {'Bucket':'media-test','Key':'users/alice/old','UploadId':'old'})
        storage.cleanup_expired_uploads(db);stub.assert_no_pending_responses()
    with Session(engine) as db:
        assert db.get(UploadSession,'old').status=='expired'
        assert db.get(UploadSession,'active').status=='uploading'
        assert db.get(UploadSession,'other').status=='uploading'
    engine.dispose()

def test_encrypted_voice_service_uses_separate_client(configured,tmp_path):
    from io import BytesIO
    from botocore.response import StreamingBody
    from botocore.stub import ANY
    from cryptography.fernet import Fernet
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from app import database
    from app.services import private_voice_storage as private
    engine=create_engine('sqlite://')
    configured.setattr(database,'SessionLocal',sessionmaker(bind=engine))
    configured.setattr(private,'PRIVATE_DIR',tmp_path)
    configured.setattr(private,'cloud_mode',lambda:True)
    configured.setenv('VOICE_ENCRYPTION_KEY',Fernet.generate_key().decode())
    private.cipher.cache_clear()
    try:
        with Stubber(storage.voice_client()) as stub:
            stub.add_response('list_object_versions',{}, {'Bucket':'voice-test','Prefix':'voices/alice/'})
            stub.add_response('put_object',{}, {'Bucket':'voice-test','Key':'voices/alice/profile/reference.enc','Body':ANY,'ContentType':'application/octet-stream'})
            path=private.store('profile','reference',b'private reference','alice')
            payload=__import__('pathlib').Path(path).read_bytes()
            assert b'private reference' not in payload
            __import__('pathlib').Path(path).unlink()
            stub.add_response('get_object',{'Body':StreamingBody(BytesIO(payload),len(payload))}, {'Bucket':'voice-test','Key':'voices/alice/profile/reference.enc'})
            assert private.read(path,'profile','reference','alice')==b'private reference'
            stub.assert_no_pending_responses()
    finally:private.cipher.cache_clear();engine.dispose()
