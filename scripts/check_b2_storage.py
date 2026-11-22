#!/usr/bin/env python3
"""Live staging-only B2 acceptance. Credentials come solely from the process environment.
Never prints credentials, exception URLs or signed URLs. Deletes only its random test prefixes.
"""
import argparse,hashlib,json,sys,uuid
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
import requests
from cryptography.fernet import Fernet
from botocore.exceptions import ClientError
from app.services import object_storage as storage

def run(args):
    assert all(storage.settings(v)['b2'] for v in (False,True)), 'Both stores must be configured for B2 staging.'
    assert storage.bucket()=='hemllm-creator-videos-1196' and storage.voice_bucket()=='hemllm-creator-voices-1196', 'Only the designated staging buckets are allowed.'
    assert Path(args.video).stat().st_size<=128*1024**2, 'Use a test MP4 no larger than 128 MiB.'
    data=Path(args.video).read_bytes()
    assert data[4:8]==b'ftyp' and len(data)>5*1024**2, 'Supply a real MP4 larger than 5 MiB.'
    owner='b2-acceptance-'+uuid.uuid4().hex
    media=storage.client();voice=storage.voice_client();b=storage.bucket();vb=storage.voice_bucket()
    key=f'users/{owner}/sample.mp4';vk=f'voices/{owner}/reference.enc';upload=None
    result={'test_namespace':owner,'checks':[],'failed_checks':[]}
    print(json.dumps({'test_namespace':owner,'status':'starting'}),flush=True)
    def check(condition,name,required=True):
        if not condition:
            result['failed_checks'].append(name)
            if required:raise RuntimeError(name)
        else:result['checks'].append(name)
    try:
        upload=media.create_multipart_upload(Bucket=b,Key=key,ContentType='video/mp4')['UploadId']
        parts=[];size=(16 if len(data)>32*1024**2 else 5)*1024**2
        for index,offset in enumerate(range(0,len(data),size),1):
            chunk=data[offset:offset+size]
            url=media.generate_presigned_url('upload_part',Params={'Bucket':b,'Key':key,'UploadId':upload,'PartNumber':index,'ContentLength':len(chunk)},ExpiresIn=300)
            pre=requests.options(url,headers={'Origin':args.origin,'Access-Control-Request-Method':'PUT'},timeout=30)
            check(pre.ok and pre.headers.get('Access-Control-Allow-Origin')==args.origin,'cors_part_'+str(index),required=False)
            response=requests.put(url,data=chunk,headers={'Origin':args.origin},timeout=120)
            check(response.ok and bool(response.headers.get('ETag')),'upload_part_'+str(index))
            check('etag' in response.headers.get('Access-Control-Expose-Headers','').lower(),'cors_expose_etag_'+str(index),required=False)
            parts.append({'ETag':response.headers['ETag'],'PartNumber':index})
        listed=media.list_parts(Bucket=b,Key=key,UploadId=upload)['Parts']
        check(sum(p['Size'] for p in listed)==len(data),'multipart_list_sizes')
        media.complete_multipart_upload(Bucket=b,Key=key,UploadId=upload,MultipartUpload={'Parts':parts});upload=None
        check(media.head_object(Bucket=b,Key=key)['ContentLength']==len(data),'head_size')
        head_url=media.generate_presigned_url('head_object',Params={'Bucket':b,'Key':key},ExpiresIn=300)
        head=requests.head(head_url,timeout=30)
        check(head.status_code==200 and int(head.headers.get('Content-Length',0))==len(data),'signed_head')
        check(storage.usage(owner)==len(data),'media_quota')
        url=media.generate_presigned_url('get_object',Params={'Bucket':b,'Key':key,'ResponseContentDisposition':'attachment; filename="sample.mp4"'},ExpiresIn=300)
        response=requests.get(url,headers={'Origin':args.origin},timeout=120)
        check(response.ok and hashlib.sha256(response.content).digest()==hashlib.sha256(data).digest(),'signed_download_sha256')
        check(response.headers.get('Content-Type','').split(';')[0]=='video/mp4','video_mime')
        check('attachment' in response.headers.get('Content-Disposition',''),'download_filename')
        check(response.headers.get('Access-Control-Allow-Origin')==args.origin,'cors_download',required=False)
        for byte_range,expected in [('bytes=0-31',data[:32]),('bytes=-32',data[-32:])]:
            response=requests.get(url,headers={'Range':byte_range},timeout=30)
            check(response.status_code==206 and response.content==expected,'range_'+byte_range)
        response=requests.get(url,headers={'Range':f'bytes={len(data)}-'},timeout=30)
        check(response.status_code==416,'range_unsatisfiable')
        bare=url.split('?',1)[0]
        check(requests.get(bare,headers={'Range':'bytes=0-31'},timeout=30).status_code in (401,403),'private_unsigned_denied')
        aborted=media.create_multipart_upload(Bucket=b,Key=key+'.aborted')['UploadId']
        media.abort_multipart_upload(Bucket=b,Key=key+'.aborted',UploadId=aborted)
        try:media.list_parts(Bucket=b,Key=key+'.aborted',UploadId=aborted)
        except ClientError as exc:check(exc.response['Error']['Code']=='NoSuchUpload','multipart_abort')
        else:raise RuntimeError('Multipart abort did not remove upload')
        fernet=Fernet(Fernet.generate_key());encrypted=fernet.encrypt(b'B2 staging encrypted reference verification')
        for _ in range(2):voice.put_object(Bucket=vb,Key=vk,Body=encrypted,ContentType='application/octet-stream')
        body=voice.get_object(Bucket=vb,Key=vk)['Body']
        try:check(fernet.decrypt(body.read()).startswith(b'B2 staging'),'encrypted_voice_roundtrip')
        finally:body.close()
        check(storage.usage(owner,voice=True)==len(encrypted)*2,'voice_version_quota')
        for c,bucket,key in [(media,vb,vk),(voice,b,key)]:
            try:c.head_object(Bucket=bucket,Key=key)
            except ClientError as exc:check(exc.response['ResponseMetadata']['HTTPStatusCode']==403,'cross_bucket_key_denied')
            else:raise RuntimeError('Keys are not restricted to separate buckets')
    finally:
        if upload:media.abort_multipart_upload(Bucket=b,Key=key,UploadId=upload)
        storage.delete_prefix(f'users/{owner}/');storage.delete_prefix(f'voices/{owner}/',voice=True)
        check(storage.usage(owner)==0 and storage.usage(owner,voice=True)==0,'test_versions_deleted')
    return result

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--video',required=True);parser.add_argument('--origin',required=True)
    args=parser.parse_args()
    try:
        result=run(args);print(json.dumps(result,indent=2))
        if result['failed_checks']:sys.exit(1)
    except Exception as exc:
        # SDK and HTTP exception messages may contain signed URLs or credentials.
        print(json.dumps({'status':'failed','error_type':type(exc).__name__,'detail':'Check local configuration, bucket restrictions and CORS; no secret details logged.'}));sys.exit(1)
