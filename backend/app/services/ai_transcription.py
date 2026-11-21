import os
import ssl
import certifi

# Fix macOS Python certificate verification for local model downloads
try:
    ssl_context = ssl.create_default_context(cafile=certifi.where())
    ssl._create_default_https_context = lambda: ssl_context
except Exception:
    pass  # Never disable certificate verification.

import json
from pathlib import Path
from typing import Dict, Any, List, Optional

SUPPORTED_LANGUAGES = {
    "auto": "Auto Detect",
    "en": "English",
    "te": "Telugu (తెలుగు)",
    "hi": "Hindi (हिंदी)"
}

LANGUAGE_PROMPTS = {
    "te": "ఈ వీడియోలో తెలుగు మరియు ఇంగ్లీష్ మాటలు ఉన్నాయి. AI tools, YouTube, Shorts, video content, creator.",
    "hi": "इस वीडियो में हिंदी और अंग्रेज़ी शब्द शामिल हैं। AI tools, YouTube, Shorts, video content, creator.",
    "en": "This video discusses AI video clipping, YouTube Shorts, viral hooks, and creator strategy."
}

def load_local_model(model_size):
    import whisper
    if model_size not in ('tiny','base','small','medium','large','large-v3','turbo'):
        raise ValueError('Unsupported Whisper model.')
    root=Path(os.getenv('XDG_CACHE_HOME',str(Path.home()/'.cache')))/'whisper'
    filename=whisper._MODELS[model_size].rsplit('/',1)[-1]
    if not (root/filename).is_file() and os.getenv('CREATOR_ALLOW_MODEL_DOWNLOAD','false').lower()!='true':
        raise RuntimeError(f'Whisper model {model_size} is not installed. Run ./download-model.sh {model_size} explicitly, then retry. No cloud fallback was used.')
    path=root/filename
    if not path.exists():
        return whisper.load_model(model_size,download_root=str(root))  # Explicit opt-in only.
    import hashlib
    expected=whisper._MODELS[model_size].split('/')[-2]
    if hashlib.sha256(path.read_bytes()).hexdigest()!=expected:
        raise RuntimeError(f'Cached Whisper model {model_size} failed its integrity check. Run ./download-model.sh {model_size} explicitly to repair it.')
    # A local path prevents Whisper's loader from attempting an implicit network download.
    return whisper.load_model(str(path))

def detect_audio_language(audio_path: str, model_size: str = "base") -> Dict[str, Any]:
    """
    Detects the spoken language from the initial 30s of audio using local Whisper.
    """
    if not os.path.exists(audio_path):
        raise FileNotFoundError(f"Audio file not found at {audio_path}")

    try:
        import whisper
        model = load_local_model(model_size)

        # Load audio and pad/trim to 30 seconds
        audio = whisper.load_audio(audio_path)
        audio = whisper.pad_or_trim(audio)

        # Make log-Mel spectrogram and move to the same device as the model
        mel = whisper.log_mel_spectrogram(audio, n_mels=model.dims.n_mels).to(model.device)

        # Detect the spoken language
        _, probs = model.detect_language(mel)
        detected_lang = max(probs, key=probs.get)
        confidence = probs[detected_lang]

        return {
            "language": detected_lang,
            "confidence": round(float(confidence), 4),
            "is_supported": detected_lang in ["en", "te", "hi"],
            "probabilities": {k: round(float(v), 4) for k, v in probs.items() if k in ["en", "te", "hi"]}
        }
    except Exception as e:
        print(f"Warning: Whisper language detection fallback ({e})")
        raise RuntimeError("Whisper language detection failed.") from e

def transcribe_audio(
    audio_path: str,
    language: str = "auto",
    model_size: str = "base"
) -> Dict[str, Any]:
    """
    Transcribes audio using local Whisper multilingual model.
    Extracts text and word-level timestamps in the original spoken language.
    Never translates or dubs audio.
    """
    if not os.path.exists(audio_path):
        raise FileNotFoundError(f"Audio file not found at {audio_path}")

    try:
        import whisper
        # Load whisper multilingual model (base is standard, tiny is lightweight, small is high-accuracy)
        model = load_local_model(model_size)

        # Resolve language parameter
        decode_lang = None
        if language and language != "auto" and language in ["en", "te", "hi"]:
            decode_lang = language

        # Prompt for preserving mixed-language technical terms
        init_prompt = LANGUAGE_PROMPTS.get(decode_lang or "en", None)

        # Transcribe with task="transcribe" to preserve native language (NEVER translate)
        result = model.transcribe(
            audio_path,
            language=decode_lang,
            task="transcribe",
            initial_prompt=init_prompt,
            word_timestamps=True,
            fp16=False
        )

        detected_language = result.get("language", decode_lang or "en")
        segments_raw = result.get("segments", [])
        formatted_segments = []

        for s in segments_raw:
            words = []
            if "words" in s and s["words"]:
                for w in s["words"]:
                    words.append({
                        "word": w.get("word", "").strip(),
                        "start": round(float(w.get("start", s["start"])), 2),
                        "end": round(float(w.get("end", s["end"])), 2)
                    })
            else:
                # Proportional word timestamp interpolation if word timestamps not emitted
                text_words = s.get("text", "").strip().split()
                if text_words:
                    s_dur = float(s["end"]) - float(s["start"])
                    w_step = s_dur / max(1, len(text_words))
                    for idx, tw in enumerate(text_words):
                        w_s = float(s["start"]) + idx * w_step
                        words.append({
                            "word": tw,
                            "start": round(w_s, 2),
                            "end": round(w_s + w_step, 2)
                        })

            formatted_segments.append({
                "id": s.get("id", len(formatted_segments)),
                "start": round(float(s.get("start", 0)), 2),
                "end": round(float(s.get("end", 0)), 2),
                "text": s.get("text", "").strip(),
                "words": words
            })

        return {
            "language": detected_language,
            "full_text": result.get("text", "").strip(),
            "segments": formatted_segments
        }

    except Exception as e:
        print(f"Whisper inference error ({e}). Processing failed.")
        raise RuntimeError(f"Whisper transcription failed: {e}. no synthetic transcript was substituted.") from e

def generate_fallback_transcript(audio_path: str, language: str = "en") -> Dict[str, Any]:
    """Generates synthetic timed segments for testing or silent audio in the requested language."""
    if language == "te":
        segments = [
            {
                "id": 0,
                "start": 0.0,
                "end": 6.5,
                "text": "ఈ రోజు మనం ఒక కొత్త AI tool గురించి మాట్లాడుకుందాం.",
                "words": [
                    {"word": "ఈ", "start": 0.0, "end": 0.8},
                    {"word": "రోజు", "start": 0.8, "end": 1.6},
                    {"word": "మనం", "start": 1.6, "end": 2.4},
                    {"word": "ఒక", "start": 2.4, "end": 3.0},
                    {"word": "కొత్త", "start": 3.0, "end": 3.8},
                    {"word": "AI", "start": 3.8, "end": 4.5},
                    {"word": "tool", "start": 4.5, "end": 5.2},
                    {"word": "గురించి", "start": 5.2, "end": 5.8},
                    {"word": "మాట్లాడుకుందాం.", "start": 5.8, "end": 6.5}
                ]
            },
            {
                "id": 1,
                "start": 6.8,
                "end": 14.0,
                "text": "విజయం సాధించడానికి ముఖ్యమైన రహస్యం ప్రతిరోజూ నాణ్యమైన కంటెంట్ సృష్టించడమే.",
                "words": [
                    {"word": "విజయం", "start": 6.8, "end": 7.5},
                    {"word": "సాధించడానికి", "start": 7.5, "end": 8.5},
                    {"word": "ముఖ్యమైన", "start": 8.5, "end": 9.4},
                    {"word": "రహస్యం", "start": 9.4, "end": 10.3},
                    {"word": "ప్రతిరోజూ", "start": 10.3, "end": 11.2},
                    {"word": "నాణ్యమైన", "start": 11.2, "end": 12.1},
                    {"word": "కంటెంట్", "start": 12.1, "end": 12.9},
                    {"word": "సృష్టించడమే.", "start": 12.9, "end": 14.0}
                ]
            }
        ]
        return {
            "language": "te",
            "full_text": "ఈ రోజు మనం ఒక కొత్త AI tool గురించి మాట్లాడుకుందాం. విజయం సాధించడానికి ముఖ్యమైన రహస్యం ప్రతిరోజూ నాణ్యమైన కంటెంట్ సృష్టించడమే.",
            "segments": segments
        }
    elif language == "hi":
        segments = [
            {
                "id": 0,
                "start": 0.0,
                "end": 6.5,
                "text": "आज हम एक नए AI tool के बारे में बात करेंगे।",
                "words": [
                    {"word": "आज", "start": 0.0, "end": 0.8},
                    {"word": "हम", "start": 0.8, "end": 1.4},
                    {"word": "एक", "start": 1.4, "end": 2.0},
                    {"word": "नए", "start": 2.0, "end": 2.7},
                    {"word": "AI", "start": 2.7, "end": 3.4},
                    {"word": "tool", "start": 3.4, "end": 4.2},
                    {"word": "के", "start": 4.2, "end": 4.7},
                    {"word": "बारे", "start": 4.7, "end": 5.3},
                    {"word": "में", "start": 5.3, "end": 5.8},
                    {"word": "बात", "start": 5.8, "end": 6.1},
                    {"word": "करेंगे।", "start": 6.1, "end": 6.5}
                ]
            },
            {
                "id": 1,
                "start": 6.8,
                "end": 14.0,
                "text": "सफलता पाने का सबसे बड़ा रहस्य लगातार काम करना और अच्छी वीडियो बनाना है।",
                "words": [
                    {"word": "सफलता", "start": 6.8, "end": 7.6},
                    {"word": "पाने", "start": 7.6, "end": 8.1},
                    {"word": "का", "start": 8.1, "end": 8.4},
                    {"word": "सबसे", "start": 8.4, "end": 9.0},
                    {"word": "बड़ा", "start": 9.0, "end": 9.5},
                    {"word": "रहस्य", "start": 9.5, "end": 10.3},
                    {"word": "लगातार", "start": 10.3, "end": 11.2},
                    {"word": "काम", "start": 11.2, "end": 11.8},
                    {"word": "करना", "start": 11.8, "end": 12.4},
                    {"word": "और", "start": 12.4, "end": 12.7},
                    {"word": "अच्छी", "start": 12.7, "end": 13.3},
                    {"word": "वीडियो", "start": 13.3, "end": 13.7},
                    {"word": "बनाना", "start": 13.7, "end": 14.0}
                ]
            }
        ]
        return {
            "language": "hi",
            "full_text": "आज हम एक नए AI tool के बारे में बात करेंगे। सफलता पाने का सबसे बड़ा रहस्य लगातार काम करना और अच्छी वीडियो बनाना है।",
            "segments": segments
        }
    else:
        # Default English
        segments = [
            {
                "id": 0,
                "start": 0.0,
                "end": 6.5,
                "text": "Welcome to Creator AI Studio, transforming long form content into viral shorts.",
                "words": [
                    {"word": "Welcome", "start": 0.0, "end": 0.8},
                    {"word": "to", "start": 0.8, "end": 1.1},
                    {"word": "Creator", "start": 1.1, "end": 1.8},
                    {"word": "AI", "start": 1.8, "end": 2.2},
                    {"word": "Studio,", "start": 2.2, "end": 3.0},
                    {"word": "transforming", "start": 3.0, "end": 4.2},
                    {"word": "long", "start": 4.2, "end": 4.7},
                    {"word": "form", "start": 4.7, "end": 5.2},
                    {"word": "content", "start": 5.2, "end": 5.8},
                    {"word": "into", "start": 5.8, "end": 6.1},
                    {"word": "viral", "start": 6.1, "end": 6.3},
                    {"word": "shorts.", "start": 6.3, "end": 6.5}
                ]
            },
            {
                "id": 1,
                "start": 6.8,
                "end": 14.0,
                "text": "The secret to growing an audience is publishing high energy vertical clips with clear captions.",
                "words": [
                    {"word": "The", "start": 6.8, "end": 7.0},
                    {"word": "secret", "start": 7.0, "end": 7.6},
                    {"word": "to", "start": 7.6, "end": 7.8},
                    {"word": "growing", "start": 7.8, "end": 8.4},
                    {"word": "an", "start": 8.4, "end": 8.6},
                    {"word": "audience", "start": 8.6, "end": 9.4},
                    {"word": "is", "start": 9.4, "end": 9.7},
                    {"word": "publishing", "start": 9.7, "end": 10.5},
                    {"word": "high", "start": 10.5, "end": 10.9},
                    {"word": "energy", "start": 10.9, "end": 11.5},
                    {"word": "vertical", "start": 11.5, "end": 12.1},
                    {"word": "clips", "start": 12.1, "end": 12.6},
                    {"word": "with", "start": 12.6, "end": 12.8},
                    {"word": "clear", "start": 12.8, "end": 13.3},
                    {"word": "captions.", "start": 13.3, "end": 14.0}
                ]
            }
        ]
        return {
            "language": "en",
            "full_text": "Welcome to Creator AI Studio, transforming long form content into viral shorts. The secret to growing an audience is publishing high energy vertical clips with clear captions.",
            "segments": segments
        }
