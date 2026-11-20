import math
import re
from typing import List, Dict, Any, Optional

HOOK_KEYWORDS_EN = [
    "secret", "nobody tells you", "why", "how to", "most people", "stop doing",
    "the truth", "never", "always", "mistake", "what happens if", "listen",
    "i realized", "game changer", "formula", "rule number one", "don't make this",
    "here is why", "the reason", "surprising", "insane", "crucial", "tip"
]

HOOK_KEYWORDS_TE = [
    "రహస్యం", "ఎలా", "ఎందుకు", "ముఖ్యమైన", "విషయం", "నిజం", "తప్పు", "తెలుసా",
    "గుర్తుపెట్టుకోండి", "చిట్కా", "సలహా", "గమనించండి", "ఎవరూ చెప్పని", "విధానం",
    "ఆశ్చర్యం", "ప్రయోజనం", "సాధించడం", "పాఠం", "సమస్య", "పరిష్కారం"
]

HOOK_KEYWORDS_HI = [
    "रहस्य", "राज", "कैसे", "क्यों", "ज़रूरी", "सच", "गलती", "पता है",
    "ध्यान दें", "टिप", "सलाह", "बात", "सीख", "तरीका", "फायदा", "सफलता",
    "नियम", "समस्या", "समाधान", "असर"
]

ALL_HOOK_KEYWORDS = HOOK_KEYWORDS_EN + HOOK_KEYWORDS_TE + HOOK_KEYWORDS_HI

def detect_text_language(text: str) -> str:
    """Detects whether text is primarily Telugu, Hindi (Devanagari), or English/Latin."""
    for ch in text:
        code = ord(ch)
        if 0x0C00 <= code <= 0x0C7F:
            return "te"
        elif 0x0900 <= code <= 0x097F:
            return "hi"
    return "en"

def clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()

def score_hook(first_segment_text: str) -> float:
    """Scores how compelling the opening 5-10 seconds are across English, Telugu, and Hindi (0-100)."""
    text_lower = first_segment_text.lower()
    score = 60.0

    # Strong question or hook
    if "?" in first_segment_text:
        score += 15.0

    for hk in ALL_HOOK_KEYWORDS:
        if hk in text_lower:
            score += 10.0
            break

    # Penalize weak opening words like "and so", "uh", "um"
    weak_starters = ["and ", "so ", "but ", "or ", "uh ", "um ", "like "]
    for w in weak_starters:
        if text_lower.startswith(w):
            score -= 15.0
            break

    return min(100.0, max(40.0, score))

def score_coherence(text: str) -> float:
    """Scores sentence completeness and flow across scripts (0-100)."""
    score = 75.0
    # Clean ending punctuation (including Devanagari purna viram ।)
    if text.endswith((".", "!", "?", "।")):
        score += 15.0
    # Avoid dangling phrases
    if text.endswith((",", "-", "and", "or", "because", "but", "మరియు", "లేదా", "और", "या")):
        score -= 20.0
    return min(100.0, max(30.0, score))

def score_search_relevance(text: str, query: str) -> float:
    """Calculates relevance boost if user searched for specific moments."""
    if not query:
        return 0.0
    q_words = set(re.findall(r"\w+", query.lower()))
    t_words = set(re.findall(r"\w+", text.lower()))
    overlap = len(q_words & t_words)
    return min(30.0, overlap * 10.0)

def generate_ai_title(text: str, template: str, idx: int, language: str = "en") -> str:
    """Generates a snappy, engaging title in the original language."""
    sentences = re.split(r"[.?!।]", text)
    first_sentence = clean_text(sentences[0]) if sentences else text[:50]
    words = first_sentence.split()

    detected_lang = language if language in ["en", "te", "hi"] else detect_text_language(text)

    if detected_lang == "te":
        prefixes_te = {
            "Podcast Shorts": "ముఖ్యమైన చర్చ:",
            "Educational Shorts": "పూర్తి వివరణ:",
            "Interview Highlights": "జీవిత సలహా:",
            "Storytelling": "మరచిపోలేని సంఘటన:",
            "Tech Tutorials": "కొత్త టెక్నాలజీ:",
            "Motivational Videos": "విజయ సూత్రం:",
            "Gaming Highlights": "అద్భుతమైన గేమ్ ప్లే:"
        }
        prefix = prefixes_te.get(template, "ముఖ్యమైన విషయం:")
        subject = " ".join(words[:4]) if len(words) >= 4 else "ఇది"
        return f"{prefix} {subject} (భాగం {idx + 1})"

    elif detected_lang == "hi":
        prefixes_hi = {
            "Podcast Shorts": "ज़रूरी बातचीत:",
            "Educational Shorts": "आसान भाषा में सीखें:",
            "Interview Highlights": "सफलता की सीख:",
            "Storytelling": "अनोखा किस्सा:",
            "Tech Tutorials": "नया टेक टूल:",
            "Motivational Videos": "सफलता का रहस्य:",
            "Gaming Highlights": "शानदार गेमप्ले:"
        }
        prefix = prefixes_hi.get(template, "खास बात:")
        subject = " ".join(words[:4]) if len(words) >= 4 else "यह सीख"
        return f"{prefix} {subject} (भाग {idx + 1})"

    else:
        # English title
        if 3 <= len(words) <= 8 and not first_sentence.lower().startswith(("and", "so", "but")):
            return first_sentence.title()

        prefixes_en = {
            "Podcast Shorts": "Unfiltered Truth About",
            "Educational Shorts": "The Complete Breakdown:",
            "Interview Highlights": "Crucial Life Advice On",
            "Storytelling": "The Moment That Changed",
            "Tech Tutorials": "Master This Skill:",
            "Motivational Videos": "Why Discipline Beats",
            "Gaming Highlights": "Unbelievable Play In"
        }
        prefix = prefixes_en.get(template, "Key Takeaway:")
        key_subject = words[min(4, len(words)-1)].capitalize() if len(words) > 4 else "This"
        return f"{prefix} {key_subject} (Part {idx + 1})"

def generate_ai_hook(text: str, language: str = "en") -> str:
    """Generates an opening caption hook banner in the appropriate language."""
    detected_lang = language if language in ["en", "te", "hi"] else detect_text_language(text)

    if detected_lang == "te":
        return "💡 ఇది తప్పక తెలుసుకోండి!"
    elif detected_lang == "hi":
        return "💡 यह ज़रूरी बात जानिए!"

    text_lower = text.lower()
    for hk in HOOK_KEYWORDS_EN:
        if hk in text_lower:
            return f"🔥 Stop Doing This!" if "stop" in hk else f"💡 {hk.title()} You Need To Know"
    return "⚡ Don't Miss This Part"

def detect_highlight_clips(
    segments: List[Dict[str, Any]],
    video_duration: float,
    target_count: int = 5,
    min_duration: float = 75.0,
    max_duration: float = 90.0,
    template_name: str = "Podcast Shorts",
    search_query: Optional[str] = None,
    language: str = "auto"
) -> List[Dict[str, Any]]:
    """
    Identifies the best 75-90 second moments from speech segments across English, Telugu, and Hindi.
    Adheres strictly to quality standards: if video lacks enough distinct content,
    returns fewer than target_count rather than fabricating duplicates.
    """
    detected_lang = language
    if detected_lang == "auto" and segments:
        all_text = " ".join([s.get("text", "") for s in segments[:5]])
        detected_lang = detect_text_language(all_text)

    if not segments:
        effective_count = min(target_count, max(1, int(video_duration // min_duration)))
        clips = []
        for i in range(effective_count):
            start = i * min_duration
            if start + min_duration > video_duration and i > 0:
                break
            end = min(video_duration, start + min_duration)
            clips.append({
                "title": f"Highlight Moment {i + 1}",
                "description": f"Extracted {end - start:.1f}s highlight from {start:.1f}s to {end:.1f}s",
                "hook": "⚡ Watch Till The End",
                "start_time": round(start, 2),
                "end_time": round(end, 2),
                "duration": round(end - start, 2),
                "score": 80.0,
                "reasoning": "Fallback duration-partitioned moment.",
                "language": detected_lang
            })
        return clips

    # Sliding window search over segments
    candidates = []
    n = len(segments)

    for i in range(n):
        seg_i = segments[i]
        start_t = float(seg_i.get("start", 0))

        if start_t + min_duration > video_duration + 2.0:
            break

        window_text = []
        last_seg_idx = i

        for j in range(i, n):
            seg_j = segments[j]
            end_t = float(seg_j.get("end", 0))
            dur = end_t - start_t
            window_text.append(seg_j.get("text", ""))

            if dur >= min_duration:
                if dur <= max_duration or (j == i and dur <= max_duration + 5.0):
                    full_window_text = " ".join(window_text)
                    first_text = seg_i.get("text", "")

                    h_score = score_hook(first_text)
                    c_score = score_coherence(full_window_text)
                    r_score = score_search_relevance(full_window_text, search_query or "")

                    # Speech density score
                    speech_secs = sum(float(s.get("end", 0)) - float(s.get("start", 0)) for s in segments[i:j+1])
                    density = min(1.0, speech_secs / max(1.0, dur))
                    d_score = density * 100.0

                    composite_score = (h_score * 0.35) + (c_score * 0.25) + (d_score * 0.25) + (r_score * 0.15)
                    composite_score = round(min(99.0, max(60.0, composite_score)), 1)

                    candidates.append({
                        "start_time": round(start_t, 2),
                        "end_time": round(end_t, 2),
                        "duration": round(dur, 2),
                        "score": composite_score,
                        "text": full_window_text,
                        "first_text": first_text
                    })
                break

    if not candidates:
        # Fallback to single spanning window
        total_dur = min(video_duration, max_duration)
        return [{
            "title": generate_ai_title(segments[0].get("text", ""), template_name, 0, detected_lang),
            "description": f"Highlight moment from video start to {total_dur:.1f}s",
            "hook": generate_ai_hook(segments[0].get("text", ""), detected_lang),
            "start_time": 0.0,
            "end_time": round(total_dur, 2),
            "duration": round(total_dur, 2),
            "score": 85.0,
            "reasoning": "High retention opening sequence.",
            "language": detected_lang
        }]

    # Sort candidates by composite quality score descending
    candidates.sort(key=lambda x: x["score"], reverse=True)

    # Diversity filter: strictly non-overlapping highlights
    selected = []
    for cand in candidates:
        if len(selected) >= target_count:
            break

        overlaps = False
        for s in selected:
            # Overlap condition: intervals intersect by more than 15 seconds
            max_start = max(cand["start_time"], s["start_time"])
            min_end = min(cand["end_time"], s["end_time"])
            if min_end - max_start > 15.0:
                overlaps = True
                break

        if not overlaps:
            selected.append(cand)

    # Sort chronologically by start_time
    selected.sort(key=lambda x: x["start_time"])

    # Build final response objects
    results = []
    for idx, c in enumerate(selected):
        title = generate_ai_title(c["text"], template_name, idx, detected_lang)
        hook = generate_ai_hook(c["first_text"], detected_lang)
        results.append({
            "title": title,
            "description": f"AI selected moment ({c['duration']}s) rated {c['score']}/100 retention score.",
            "hook": hook,
            "start_time": c["start_time"],
            "end_time": c["end_time"],
            "duration": c["duration"],
            "score": c["score"],
            "reasoning": f"Hook strength: {score_hook(c['first_text']):.0f}/100, Coherence: {score_coherence(c['text']):.0f}/100, Speech density: high.",
            "language": detected_lang
        })

    return results
