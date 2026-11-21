"""Server-operator review command. Never auto-approves enrollment from a challenge alone."""
import argparse
from datetime import datetime
from app.database import SessionLocal
from app.voice_models import VoiceProfile,VoiceAudit

def main():
    parser=argparse.ArgumentParser(description='Record an independently completed voice ownership review.')
    parser.add_argument('profile_id');parser.add_argument('--reviewer-id',required=True);parser.add_argument('--method',choices=['live_call','in_person'],required=True)
    parser.add_argument('--notes',required=True);parser.add_argument('--confirm-independent-ownership',action='store_true')
    args=parser.parse_args()
    if not args.confirm_independent_ownership or len(args.notes.strip())<25:parser.error('Explicit ownership confirmation and meaningful review notes are required.')
    with SessionLocal() as db:
        p=db.get(VoiceProfile,args.profile_id)
        if not p or p.status!='pending_review' or not p.consent_at or p.revoked_at or p.deleted_at:parser.error('Voice has not passed recording/challenge/consent checks.')
        if p.owner_id==args.reviewer_id:parser.error('Self-approval is not permitted. Use an independent reviewer.')
        from app.security import cloud_mode
        import os
        if cloud_mode() and args.reviewer_id not in os.getenv('CREATOR_ADMIN_IDS','').split(','):parser.error('Reviewer must be a configured administrator.')
        p.status='verified';p.review_method=args.method;p.reviewed_by=args.reviewer_id;p.review_notes=args.notes;p.reviewed_at=datetime.utcnow()
        db.add(VoiceAudit(owner_id=p.owner_id,actor_id=args.reviewer_id,profile_id=p.id,action='ownership_verified',detail=args.method));db.commit()
        print('Recorded independent ownership review. Synthesis still requires a configured, validated private model worker.')
if __name__=='__main__':main()
