# Third-party notices and optional voice engine

This notice does not replace the licenses of installed dependencies or grant rights to user-provided content.

Bundled caption/watermark fonts: Noto Sans Telugu and Noto Sans Devanagari, with SIL Open Font License notices in `backend/app/assets/fonts/`. Existing Whisper/FFmpeg/HarfBuzz/FreeType/Pillow and frontend/backend dependencies retain their respective licenses; deployment/distribution must preserve applicable notices and build/license obligations.

Optional Maya2 Native engine: https://github.com/MayaResearch/maya2-native (Apache-2.0), code revision `c6b376868e268551d065c4206193e96257bef4a1` in the GPU Docker template. Model card/weights: https://huggingface.co/maya-research/maya2-native (Apache-2.0 as reviewed). Upstream component notices include Qwen and SpeechBrain ECAPA Apache-2.0 and Mimi CC-BY-4.0. Preserve upstream copyright/license/attribution material when distributing engine/model components. No model weights or reference recordings are committed here. Pin/review the actual deployed weight revision and notices before enabling synthesis.

Built-in narrator names are upstream selections; model licensing is not a guarantee about every identity/publicity/contractual use. Supplied or cloned personal voices require meaningful ownership verification and explicit consent. Commercial brand clearance and public policies require operator/legal review. The application does not label media copyright-safe or claim Content ID eligibility.

## Local-first distribution audit (22 November 2026)

The repository distributes source and the two Noto font files with their OFL notices; it does **not** distribute installed Python/npm packages, Whisper checkpoints, FFmpeg executables, GPU checkpoints or voice samples. Install-time dependencies retain their own licenses. The application itself has no approved OSS license yet.

| Component | License / distribution consideration |
| --- | --- |
| OpenAI Whisper | MIT; upstream [license](https://github.com/openai/whisper/blob/main/LICENSE). Explicitly downloaded checkpoints stay outside Git. |
| FFmpeg / libx264 | FFmpeg license depends on build configuration. The local Homebrew build enables GPL components. Do not bundle its executable as if it were universally LGPL; consult [FFmpeg licensing](https://www.ffmpeg.org/legal.html) before any binary distribution. |
| Google Noto Telugu/Devanagari | SIL OFL 1.1; retain bundled copyright/license files and review reserved names before font modification. [OFL](https://openfontlicense.org/). |
| PyTorch, FastAPI, SQLAlchemy, Pillow, HarfBuzz, FreeType, Next.js/React and transitive packages | Separate upstream licenses; dependency manifest audit is a release review aid, not permission to redistribute an assembled binary package. |
| Historical sample_podcast.mp4 | Historical 10,047,161-byte FFmpeg test-pattern video with a 440 Hz tone; visual frame and audio spectra inspected. It is no longer tracked in the current tree. It is not a user recording. No history rewrite was performed. |
| Screenshots | Inspected old UI screenshots show an empty upload form and synthetic API-test project. New V6 screenshots use only locally generated test media. No private recordings or user project data were added. |
| Developer macOS speech fixture | Created locally for acceptance checks, ignored by Git and not redistributed. It is not a bundled Studio AI voice or a licensing claim about redistribution of macOS voice output. |

Optional Maya licensing notes above are reference only. No private GPU service was configured or certified in this local release. Review exact revisions, model/component licenses, identity rights and consent requirements before separately enabling that service. An upstream license does not authorize cloning a person's voice.
