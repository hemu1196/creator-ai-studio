"""Separate immutable-until-regeneration automatic captions from the creator's saved edits."""
import json, math
from fastapi import HTTPException

def ensure_versions(t):
    if t.automatic_segments_json is None:
        if not t.is_edited or t.original_text == t.full_text:
            t.original_text = t.original_text if t.original_text is not None else t.full_text
            t.automatic_segments_json = t.segments_json
        else:
            # Older edits destroyed their original word timings. Never relabel edited timings as Whisper output.
            t.automatic_segments_json = '[]'
    if t.is_edited and t.edited_segments_json is None:
        t.edited_text=t.full_text;t.edited_segments_json=t.segments_json;t.active_version='edited'
    if not t.active_version:t.active_version='automatic'

def materialize(t):
    if t.active_version=='edited':
        t.full_text=t.edited_text or '';t.segments_json=t.edited_segments_json or '[]';t.is_edited=True
    else:
        t.full_text=t.original_text or '';t.segments_json=t.automatic_segments_json or '[]';t.is_edited=False

def store_automatic(db,t,result,regenerate=False):
    ensure_versions(t)
    if not json.loads(t.automatic_segments_json or '[]') or regenerate:
        t.original_text=result.get('full_text','');t.automatic_segments_json=json.dumps(result.get('segments',[]),ensure_ascii=False)
        t.language=result.get('language','en')
    # Flush only automatic columns, then refresh selection to preserve a concurrent manual save.
    db.flush();db.refresh(t);materialize(t)

def view(t):
    ensure_versions(t)
    return dict(id=t.id,project_id=t.project_id,language=t.language,full_text=t.full_text,
        transcription_model=t.project.transcription_model or 'base',is_edited=t.is_edited,segments=json.loads(t.segments_json or '[]'),active_version=t.active_version,
        automatic={'full_text':t.original_text or '', 'segments':json.loads(t.automatic_segments_json or '[]')},
        edited={'full_text':t.edited_text or '', 'segments':json.loads(t.edited_segments_json or '[]')},
        has_edited=t.edited_segments_json is not None)

def normalize_segments(segments,duration):
    result=[];previous=0
    for index,s in enumerate(segments):
        try:start=float(s['start']);end=float(s['end']);text=str(s['text'])
        except (KeyError,TypeError,ValueError):raise HTTPException(422,'Each segment needs text and numeric start/end seconds.')
        if not all(math.isfinite(v) for v in (start,end)) or start<previous-0.001 or end<=start or start<0 or (duration and end>duration+0.05):
            raise HTTPException(422,'Timestamps must be ordered, non-overlapping and within the source duration.')
        words=text.split();old=s.get('words') or []
        valid_old=bool(old) and ' '.join(str(w.get('word','')).strip() for w in old)==text.strip()
        if valid_old:
            try:valid_old=all(math.isfinite(float(w['start'])) and math.isfinite(float(w['end'])) and start<=float(w['start'])<=float(w['end'])<=end+0.001 for w in old)
            except (KeyError,ValueError,TypeError):valid_old=False
        timed=old if valid_old else [{'word':word,'start':start+(end-start)*i/len(words),'end':start+(end-start)*(i+1)/len(words)} for i,word in enumerate(words)]
        result.append({'id':s.get('id',index),'start':start,'end':end,'text':text.strip(),'words':timed});previous=end
    return result

def text_segments(text,template,duration):
    words=text.split()
    if not template:template=[{'start':0,'end':duration or 1,'text':''}]
    weights=[max(1,len(s.get('text','').split())) for s in template];total=sum(weights);used=0;weight=0;result=[]
    for s,n in zip(template,weights):
        weight+=n;stop=round(len(words)*weight/total)
        row={**s,'text':' '.join(words[used:stop])};used=stop
        if row['text']!=s.get('text',''):row['words']=[]
        result.append(row)
    return normalize_segments(result,duration)
