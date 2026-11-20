import os
import subprocess
from pathlib import Path

FIXTURE_DIR = Path("/Users/hemachandra/creator/storage/test_fixtures")
FIXTURE_DIR.mkdir(parents=True, exist_ok=True)

CHAPTERS = [
    {
        "title": "High Retention Hooks",
        "text": (
            "What is the single most important secret behind viral video retention? "
            "Most creators spend hours editing their videos, but they lose eighty percent of viewers in the first five seconds. "
            "The truth is simple: your opening hook must establish immediate curiosity or promise a tangible lesson. "
            "Never open your video with an introduction like hey guys welcome back to my channel. "
            "Instead, start right in the middle of the action or ask a compelling question. "
            "When you challenge a common misconception right away, the viewer's brain is wired to stay and hear the explanation. "
            "Remember rule number one: capture attention first, deliver immense value second, and end on a high energy takeaway."
        )
    },
    {
        "title": "Startup Retention Truths",
        "text": (
            "Why do ninety percent of early stage software startups fail within their first two years? "
            "The most common mistake founders make is obsessing over vanity metrics like website traffic instead of user retention. "
            "If your product has a leaky bucket, pouring more paid ads into the top will only accelerate your bankruptcy. "
            "The secret formula for sustainable growth is finding ten users who genuinely love your tool and use it every single day. "
            "Talk to your churned customers, ask uncomfortable questions, and iterate on your core onboarding flow. "
            "When your thirty day retention curve flattens out into a solid horizontal line, that is when you know you have true product market fit."
        )
    },
    {
        "title": "Local AI and Privacy",
        "text": (
            "Why are top engineers transitioning their workflows to local artificial intelligence in 2026? "
            "Cloud APIs are convenient, but they introduce subscription fees, network latency, and serious privacy risks for sensitive data. "
            "Modern Apple Silicon and neural accelerators allow us to run transcription models like Whisper entirely offline at lightning speeds. "
            "You do not need a multi thousand dollar server to analyze audio or extract video highlights. "
            "By keeping the entire processing pipeline local, creators gain complete ownership over their content and eliminate recurring monthly software costs."
        )
    },
    {
        "title": "Clean Code Architecture",
        "text": (
            "Here is why writing clean modular software is the best investment you will ever make in your engineering career. "
            "When you rush code out the door without separation of concerns, your technical debt compounds exponentially with every release. "
            "A clean architecture divides responsibilities: your user interface should not care about your database schema, and your video engine should run independently. "
            "Write comprehensive automated tests for every critical pipeline boundary. "
            "When your automated tests run in less than two seconds, you can refactor fearlessly and deploy reliable features with zero downtime."
        )
    },
    {
        "title": "Psychology of Storytelling",
        "text": (
            "The secret to building an unforgettable brand is mastering the art of emotional storytelling. "
            "People rarely remember raw statistics or bullet points, but they will never forget how a compelling story made them feel. "
            "Every great short-form story follows a classic three part rhythm: the relatable struggle, the turning point insight, and the victorious resolution. "
            "Share your genuine failures, your doubts, and the hard lessons you learned along the way. "
            "Vulnerability builds authentic trust, and trust is the ultimate currency of the modern creator economy."
        )
    },
    {
        "title": "Sustainable Creator Habits",
        "text": (
            "How do top content creators publish consistently for years without burning out? "
            "The key is separating your ideation phase from your production phase and batching your editing workflow. "
            "Do not wake up every morning wondering what video you should record today. "
            "Instead, dedicate one day to researching high quality topics, one day to recording long-form interviews, and let automated AI tools clip your vertical Shorts. "
            "When you build a dependable system, consistency becomes effortless, and creative discipline triumphs over fleeting motivation."
        )
    },
    {
        "title": "Modern Video Encoding",
        "text": (
            "Let us talk about the technical mechanics of Full HD video encoding for short-form mobile platforms. "
            "Exporting at ten eighty by nineteen twenty pixels with an exact thirty frames per second ensures smooth playback across every mobile device. "
            "Using the H point two six four video codec with YUV four twenty color format prevents common frame corruption and playback stutter. "
            "Always position your captions and watermarks inside mobile safe zones so they never collide with platform user interfaces or comments. "
            "High quality audio with AAC encoding at one ninety two kilobits per second delivers clear spoken speech that hooks the listener immediately."
        )
    },
    {
        "title": "The Future of Autonomous Agents",
        "text": (
            "What will software development look like over the next decade as autonomous engineering agents mature? "
            "We are moving from manual line by line coding to orchestrating intelligent agents that write, test, debug, and verify systems end to end. "
            "The role of the software engineer is evolving into that of a master architect, validating invariants and guiding autonomous workflows. "
            "Tools like Creator AI Studio demonstrate that complex video processing and machine learning can be packed into intuitive local tools. "
            "The creators and engineers who embrace autonomous tooling today will build the defining software platforms of tomorrow."
        )
    }
]

def build_long_video():
    print(f"Synthesizing {len(CHAPTERS)} chapters of real speech audio...")
    audio_segments = []

    for idx, chap in enumerate(CHAPTERS):
        aiff_path = FIXTURE_DIR / f"chap_{idx}.aiff"
        wav_path = FIXTURE_DIR / f"chap_{idx}.wav"
        
        # Use macOS 'say' with Samantha voice
        cmd_say = ["say", "-v", "Samantha", chap["text"], "-o", str(aiff_path)]
        subprocess.run(cmd_say, check=True)

        # Convert to 16kHz WAV with 1.5s silence padding between chapters
        cmd_pad = [
            "ffmpeg", "-y", "-i", str(aiff_path),
            "-af", "apad=pad_dur=2",
            "-ar", "16000", "-ac", "1",
            str(wav_path)
        ]
        subprocess.run(cmd_pad, check=True, capture_output=True)
        audio_segments.append(wav_path)
        aiff_path.unlink(missing_ok=True)

    # Concat all speech audio files
    concat_list = FIXTURE_DIR / "speech_concat.txt"
    with open(concat_list, "w") as f:
        for p in audio_segments:
            f.write(f"file '{p.name}'\n")

    master_audio = FIXTURE_DIR / "master_podcast_audio.wav"
    cmd_concat = [
        "ffmpeg", "-y", "-f", "concat", "-safe", "0",
        "-i", str(concat_list),
        "-c", "copy",
        str(master_audio)
    ]
    subprocess.run(cmd_concat, check=True, capture_output=True)

    # Get duration of master audio
    cmd_dur = ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(master_audio)]
    res = subprocess.run(cmd_dur, capture_output=True, text=True, check=True)
    total_duration = float(res.stdout.strip())
    print(f"Master speech audio generated! Total Duration: {total_duration:.1f}s ({total_duration/60:.1f} minutes)")

    # Generate 1920x1080 30fps MP4 with master audio
    final_video = FIXTURE_DIR / "authorized_long_podcast_master.mp4"
    print(f"Muxing Full HD video test stream with master speech audio...")

    cmd_video = [
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", f"testsrc=duration={total_duration:.1f}:size=1920x1080:rate=30",
        "-i", str(master_audio),
        "-c:v", "libx264", "-preset", "ultrafast",
        "-c:a", "aac", "-b:a", "192k",
        "-pix_fmt", "yuv420p",
        "-shortest",
        str(final_video)
    ]
    subprocess.run(cmd_video, check=True, capture_output=True)
    print(f"Success! Master long video created at: {final_video}")
    print(f"File size: {final_video.stat().st_size / (1024*1024):.2f} MB")

if __name__ == "__main__":
    build_long_video()
