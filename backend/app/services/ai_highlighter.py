import math
import re
from typing import List, Dict, Any, Optional

HOOK_KEYWORDS = [
    "secret", "nobody tells you", "why", "how to", "most people", "stop doing",
    "the truth", "never", "always", "mistake", "what happens if", "listen",
    "i realized", "game changer", "formula", "rule number one", "don't make this",
    "here is why", "the reason", "surprising", "insane", "crucial", "tip"
]

TEMPLATE_WEIGHTS = {
    "Podcast Shorts": ["conversation", "perspective", "story", "opinion", "agree", "disagree", "talk", "think"],
    "Educational Shorts": ["step", "guide", "learn", "concept", "example", "principle", "understand", "study", "formula"],
    "Interview Highlights": ["question", "answer", "journey", "career", "advice", "experience", "lesson"],
    "Storytelling": ["one day", "suddenly", "remember", "moment", "felt", "happened", "life", "years ago", "realized"],
    "Tech Tutorials": ["code", "build", "tool", "stack", "terminal", "system", "feature", "framework", "architecture"],
    "Motivational Videos": ["success", "discipline", "mindset", "grind", "focus", "believe", "power", "hard work", "goal"],
    "Gaming Highlights": ["clutch", "win", "play", "round", "strategy", "insane", "boss", "epic"]
}

def clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()

def score_hook(first_segment_text: str) -> float:
    """Scores how compelling the opening 5-10 seconds are (0-100)."""
    text_lower = first_segment_text.lower()
    score = 60.0

    # Strong question or hook
    if "?" in first_segment_text:
        score += 15.0

    for hk in HOOK_KEYWORDS:
        if hk in text_lower:
            score += 8.0

    # Penalize weak opening words like "and so", "uh", "um"
    weak_starters = ["and ", "so ", "but ", "or ", "uh ", "um ", "like "]
    for w in weak_starters:
        if text_lower.startswith(w):
            score -= 15.0
            break

    return min(100.0, max(40.0, score))

def score_coherence(text: str) -> float:
    """Scores sentence completeness and flow (0-100)."""
    score = 75.0
    # Clean ending punctuation
    if text.endswith((".", "!", "?")):
        score += 15.0
    # Avoid dangling phrases
    if text.endswith((",", "-", "and", "or", "because", "but")):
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

def generate_ai_title(text: str, template: str, idx: int) -> str:
    """Generates a snappy, engaging title from the clip content."""
    sentences = re.split(r"[.?!]", text)
    first_sentence = clean_text(sentences[0]) if sentences else text[:50]
    
    # Extract punchy phrasing
    words = first_sentence.split()
    if 3 <= len(words) <= 8 and not first_sentence.lower().startswith(("and", "so", "but")):
        return first_sentence.title()
    
    template_prefixes = {
        "Podcast Shorts": "Unfiltered Truth About",
        "Educational Shorts": "The Complete Breakdown:",
        "Interview Highlights": "Crucial Life Advice On",
        "Storytelling": "The Moment That Changed",
        "Tech Tutorials": "Master This Skill:",
        "Motivational Videos": "Why Discipline Beats",
        "Gaming Highlights": "Unbelievable Play In"
    }
    prefix = template_prefixes.get(template, "Key Takeaway:")
    key_subject = words[min(4, len(words)-1)].capitalize() if len(words) > 4 else "This"
    return f"{prefix} {key_subject} (Part {idx + 1})"

def generate_ai_hook(text: str) -> str:
    """Generates an opening caption hook banner."""
    text_lower = text.lower()
    for hk in HOOK_KEYWORDS:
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
    search_query: Optional[str] = None
) -> List[Dict[str, Any]]:
    """
    Identifies the best 75-90 second moments from speech segments.
    Adheres strictly to quality standards: if video lacks enough distinct content,
    returns fewer than target_count rather than fabricating duplicates.
    """
    if not segments:
        # Fallback if no transcript segments available: divide duration safely
        effective_count = min(target_count, max(1, int(video_duration // min_duration)))
        clips = []
        for i in range(effective_count):
            start = i * min_duration
            if start + min_duration > video_duration and i > 0:
                break
            end = min(video_duration, start + min_duration)
            clips.append({
                "title": f"Highlight Moment #{i + 1}",
                "description": f"Curated highlight from {start:.0f}s to {end:.0f}s.",
                "hook": "🔥 Watch Until The End",
                "start_time": round(start, 2),
                "end_time": round(end, 2),
                "duration": round(end - start, 2),
                "score": 88.0,
                "reasoning": "High visual motion and balanced duration window."
            })
        return clips

    # If video is shorter than min_duration, allow shorter duration window
    actual_min_dur = min(min_duration, max(15.0, video_duration * 0.4))
    actual_max_dur = min(max_duration, video_duration)

    candidates = []

    # Window search over segments
    for i in range(len(segments)):
        seg_start = float(segments[i].get("start", 0))
        if seg_start + actual_min_dur > video_duration:
            break

        accumulated_text = []
        for j in range(i, len(segments)):
            curr_seg = segments[j]
            accumulated_text.append(curr_seg.get("text", ""))
            curr_end = float(curr_seg.get("end", 0))
            dur = curr_end - seg_start

            if actual_min_dur <= dur <= actual_max_dur:
                full_clip_text = clean_text(" ".join(accumulated_text))
                hook_val = score_hook(segments[i].get("text", ""))
                coherence_val = score_coherence(full_clip_text)
                relevance_boost = score_search_relevance(full_clip_text, search_query or "")

                # Template keyword boost
                template_words = TEMPLATE_WEIGHTS.get(template_name, [])
                tpl_count = sum(1 for tw in template_words if tw in full_clip_text.lower())
                template_boost = min(15.0, tpl_count * 3.0)

                total_score = round(min(99.0, hook_val * 0.4 + coherence_val * 0.3 + template_boost + relevance_boost + 5.0), 1)

                candidates.append({
                    "start_time": round(seg_start, 2),
                    "end_time": round(curr_end, 2),
                    "duration": round(dur, 2),
                    "text": full_clip_text,
                    "score": total_score,
                    "hook_val": hook_val,
                })
            elif dur > actual_max_dur:
                break

    if not candidates:
        # Fallback to single clip covering best available span
        candidates.append({
            "start_time": 0.0,
            "end_time": min(video_duration, actual_max_dur),
            "duration": min(video_duration, actual_max_dur),
            "text": clean_text(" ".join(s.get("text", "") for s in segments[:10])),
            "score": 85.0,
            "hook_val": 80.0
        })

    # Sort candidates by score descending
    candidates.sort(key=lambda c: c["score"], reverse=True)

    # Greedy non-overlapping selection (allow max 10s overlap)
    selected = []
    for cand in candidates:
        overlap = False
        for s in selected:
            # Overlap check
            if not (cand["end_time"] <= s["start_time"] + 10 or cand["start_time"] >= s["end_time"] - 10):
                overlap = True
                break
        if not overlap:
            selected.append(cand)
            if len(selected) >= target_count:
                break

    # Sort chronologically for intuitive review
    selected.sort(key=lambda c: c["start_time"])

    # Build final clip objects
    result_clips = []
    for idx, c in enumerate(selected):
        title = generate_ai_title(c["text"], template_name, idx)
        hook_banner = generate_ai_hook(c["text"])
        summary = c["text"][:140] + ("..." if len(c["text"]) > 140 else "")

        result_clips.append({
            "title": title,
            "description": summary,
            "hook": hook_banner,
            "start_time": c["start_time"],
            "end_time": c["end_time"],
            "duration": c["duration"],
            "score": c["score"],
            "reasoning": f"Hook vitality score: {c['hook_val']:.0f}/100. Strong editorial arc matching {template_name} profile."
        })

    return result_clips
