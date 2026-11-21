# Third-party notices and optional voice engine

This notice does not replace the licenses of installed dependencies or grant rights to user-provided content.

Bundled caption/watermark fonts: Noto Sans Telugu and Noto Sans Devanagari, with SIL Open Font License notices in `backend/app/assets/fonts/`. Existing Whisper/FFmpeg/HarfBuzz/FreeType/Pillow and frontend/backend dependencies retain their respective licenses; deployment/distribution must preserve applicable notices and build/license obligations.

Optional Maya2 Native engine: https://github.com/MayaResearch/maya2-native (Apache-2.0), code revision `c6b376868e268551d065c4206193e96257bef4a1` in the GPU Docker template. Model card/weights: https://huggingface.co/maya-research/maya2-native (Apache-2.0 as reviewed). Upstream component notices include Qwen and SpeechBrain ECAPA Apache-2.0 and Mimi CC-BY-4.0. Preserve upstream copyright/license/attribution material when distributing engine/model components. No model weights or reference recordings are committed here. Pin/review the actual deployed weight revision and notices before enabling synthesis.

Built-in narrator names are upstream selections; model licensing is not a guarantee about every identity/publicity/contractual use. Supplied or cloned personal voices require meaningful ownership verification and explicit consent. Commercial brand clearance and public policies require operator/legal review. The application does not label media copyright-safe or claim Content ID eligibility.
