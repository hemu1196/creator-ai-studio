from app.database import SessionLocal
from app.models import BrandKit

def seed_defaults():
    db = SessionLocal()
    try:
        count = db.query(BrandKit).count()
        if count == 0:
            default_kit = BrandKit(
                name="Creator Official",
                text_watermark="@CreatorStudio",
                watermark_type="text",
                position="top_right",
                pos_x=0.85,
                pos_y=0.05,
                scale=0.18,
                opacity=0.85,
                color="#FFFFFF",
                font="Arial-Bold",
                timing_mode="entire",
                timing_start=0.0,
                timing_end=0.0,
                caption_preset="Modern Pop",
                brand_primary_color="#6366F1",
                brand_secondary_color="#EC4899",
                is_default=True
            )
            db.add(default_kit)
            db.commit()
            print("Seeded default brand kit.")
    finally:
        db.close()

if __name__ == "__main__":
    seed_defaults()
