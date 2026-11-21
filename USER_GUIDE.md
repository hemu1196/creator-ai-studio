# HemLLM Creator Studio — user guide

**Create Your Story. Your Voice. Your Way.**

This describes the implemented V6 screens. Cloud accounts/processing depend on your operator's configured services. The existing public Vercel site is still Showcase Mode until the operator completes staging and deployment. A local working screen is not evidence of a live public backend.

## Register and return to your workspace

Open **Account**. When authentication is configured, enter your email/password and choose **Create account**. Follow the verification email, then sign in. **Recover password** sends a recovery link; complete it through the Account screen. **Sign out** ends your session. Local-only installations show an explanation instead of pretending to create cloud accounts.

**Projects** opens your private dashboard. Saved projects, captions, editing instructions, Brand Kits and voice profiles remain between sessions. Large media may expire separately. Account shows media usage, job history and cancellation controls. You can save a display name when cloud accounts are enabled.

## Start a project and confirm rights

Open **Studio** or choose a creation card on the home page. Select one of five modes. Choose your spoken language: Auto Detect for supplied recordings, English, Telugu or Hindi. Supply a descriptive project title.

Before processing, complete **Content rights**. Select original recording, licensed video/audio, public domain or documented permission/exception. Enter the holder and any source/license/attribution information, then confirm you have the permissions needed for the intended use. This declaration is not proof that every right has been cleared. Do not upload unauthorized third-party voices, music or footage, or remove protected attribution.

For large long-video uploads, configured cloud installations upload parts directly to private storage. Keep the file available to resume an interrupted upload. Retry/cancel when offered. File, duration and storage limits depend on the installation; no unlimited free processing is promised.

## A. Long video → Shorts

Upload an authorized long video. Choose a target count from1–7 and, in Advanced Mode, duration preferences. Defaults aim for75–90second highlights. Results depend on the source; the Studio does not pad the count with duplicate selections.

Wait for actual transcription/analysis. A prepared project means candidate clips are ready for editing; it does not mean all MP4s have been rendered. Open **Customize** for a clip, correct captions, trim, choose voice/branding and review copyright permissions. Render the chosen clips, inspect their saved players, then download MP4s or batch ZIP. Selection scores are heuristics, not measured social-platform retention guarantees.

## B. Short → Short

Choose **Short → Short** and upload a video up to180seconds. Original narration remains selected initially. Use the editor to trim, choose crop/blur/original aspect, captions, voice and branding. Scene editor adds ordered cuts, color controls and documented background audio.

To replace narration while preserving video frames, explicitly choose/upload narration and enable **Keep the existing visual stream exactly**. This requires the full H264/yuv420p source without trims. It skips new captions and branding; existing burned captions/attribution stay. Disable that option to apply edits that require video re-encoding. Original source files are not overwritten.

## C. Long video → Long video

Choose **Long Video → Long Video**. It prepares one editable full-length output rather than forcing Shorts. From results, open **Scene / long-form editor**.

Each scene has source, start/end and ordering controls. Select a scene, seek within it and choose **Split at playhead**. Move scenes up/down, remove unwanted sections, or add scenes from the source. Upload documented intro/outro video through Copyright Center to select it as another scene source. These are non-destructive instructions; the original video remains unchanged.

**Play edit plan** previews the ordered source cuts. Color preview is approximate. Final captions, music, branding and exported canvas are inspected in the rendered MP4. Save the plan before leaving.

Choose original,16:9 or9:16 canvas and supported resolution. Platform preset buttons set a starting canvas/resolution; they do not publish externally or guarantee platform acceptance. Set brightness/contrast/saturation and audio levels as needed.

**Analyze silence** returns suggested cuts. It does not change your source or export automatically. Review the proposal, explicitly apply it to the edit plan, listen using the preview, then save/export only if appropriate. Noise/music can affect silence detection.

Expand transcript-based scene selection to add actual timed sentences to the plan. Use **Chapters** to enter output-relative times/titles. Chapter times must fall inside the edited duration. Export runs in a background worker; you can return later. Configured hardware/duration/disk limits apply, without the Short75–90second limit.

## D. Script → Video

Open **Script → Video**. Choose Short or long-form format, enter the script and language, and supply authorized image/video visuals. Use a supplied matching narration recording or an enabled Studio/saved voice. The app does not invent footage that its models cannot generate.

With supplied audio, captions follow the actual recording. If the script differs substantially, correct it or provide matching narration; the app does not fabricate word timings. With synthetic audio, generate and listen to the actual preview before approving it. Review Copyright Center and confirm narration before the final render. Text input currently supports up to5000characters; longer synthetic narration requires operator model validation.

## E. Audio → Video

Open **Audio → Video**. Upload authorized narration and an authorized visual. Choose Short or long format and the spoken language. Still images remain for the narration duration. A supplied video must be long enough; it is not silently looped to disguise missing visuals.

Review actual narration, permissions and captions, then render. Short creations support up to180seconds; longer format uses configured server limits. Download and inspect the output like any other video.

## Choose audio deliberately

Voice choices are:

- **Keep Original Voice**: initial default for imported videos.
- **My Verified AI Voice**: your independently verified, consented saved profile.
- **Default Studio AI Voice**: a configured synthetic narrator, without personal enrollment.
- **Upload My Voiceover**: a real recording you are authorized to use.

The Studio never silently replaces source narration. Confirm replacement, preview it, save settings, then render. Use delay/volume controls as appropriate. Narration longer than the timeline is rejected rather than silently sped up or truncated. Replacement uses one narration track; it does not isolate music/stems or synchronize a visible speaker's lips.

Apply voice selection to all outputs as a project template, or override individual clips. Each clip needs its own reviewed narration; one clip's audio is not silently reused on another timeline. To target selected outputs, save their individual editor settings; the project API also supports an explicit selected clip list. No bulk automatic generation is claimed.

If a synthetic option is disabled, its private GPU worker/language checks are unavailable. You can still use original or supplied audio. Do not interpret a disabled option as a verified clone or working free TTS engine.

## Create and manage a saved voice

Open **My AI Voices**. Give the profile a name such as Hemachandra, My Podcast Voice or My Narrator Voice. Add it, record about3minutes of your own clean speech, then separately read the fresh challenge phrase. Minimum reference2minutes, maximum5; challenge4–30seconds. The challenge expires20minutes and is one-use.

Read and explicitly accept the voice consent statement before submitting. Quality/challenge checks are not identity proof. A different authorized operator must verify ownership through a real live call/in-person review. Self-approval is blocked. Pending/failed profiles cannot synthesize speech.

After the operator configures and benchmarks the real model, verified profiles can preview synthetic speech and be reused in videos. Multiple named profiles persist. Rename changes the label. **Revoke consent** blocks future use immediately. **Delete** removes encrypted recordings/model registration through retryable cleanup. Previous authorized exports or third-party downloads cannot be recalled. No third-party speaker is automatically enrolled from your video.

English/Telugu/Hindi are source-declared Maya capabilities, not local speaker-similarity certifications. Pronunciation, mixed speech and similarity require real listening tests. Exact similarity is not promised.

## Correct captions and style subtitles

Open a clip's editor. Review actual transcript text. Timing-safe corrections are supported; large insertions/deletions require properly retimed segments rather than guessed timestamps. Choose a subtitle theme, position, size and color. Save and render to inspect final subtitles. Safe-zone controls keep them away from top branding and bottom graphics.

Live branding preview does not reproduce final caption timing/framing. Check the rendered output, especially for mixed scripts, long words and footage with captions already burned in.

## Add your own watermark and engagement graphics

Custom Watermark Studio supports no watermark, text, logo or combined branding. Top-center is the default. Adjust size, width/height limits, position, opacity, color, font, border, background, shadow and margins. Logos keep their aspect ratio. Telugu/Hindi use the font required for shaping.

**Fit to Frame**, **Reset Size** and **Center Watermark** adjust the preview configuration. **Apply to This Video** saves editor settings. **Save as Default** creates a default Brand Kit; **Save as Brand Kit** stores a named preset. Apply branding across Shorts when desired.

Slider changes request shared-layout preview images without rendering a new full MP4; server latency still applies. Render before judging final appearance. HemLLM does not force its own watermark into your exported video.

Like/Subscribe are decorative graphics, not clickable social-platform actions. Shorts display both throughout by default. Customize visibility, text, color, scale, opacity and position. Long-form timeline offers output-relative start/end timing. Inspect actual downloaded frames for collisions and readability; the layout does not detect every face or existing burned caption in source footage.

## Music, intros and rights records

Open **Copyright Center**, choose the project and add a rights record for each relevant asset. Store holder, license reference/type, permission, required attribution, platforms, restrictions and expiry. Attach a private PDF/text document. For music or video records, attach the actual authorized audio/video. No popular songs or stock media are automatically downloaded.

Select documented music in scene editor and adjust music/original audio volume. Original audio may already include music; volume controls cannot separate it from speech. Add uploaded video records as intro/outro scenes. Do not confuse “royalty-free” with unrestricted use.

## Review before exporting

Copyright Center shows **Rights information provided**, **License needs review**, **Potential copyright risk** or **Review incomplete**. Edit records to correct missing information. Review attribution, expiry and publishing restrictions, then explicitly acknowledge the current summary. Changes require a fresh acknowledgement.

No recognition provider is configured by default. “No match” is never presented as copyright clearance, and the Studio does not claim YouTube Content ID access. Review remains your responsibility, with operator/legal help where needed.

Use **Reports & appeals** for concerns. Submit contact/reference/details for operator review and return to see case status/decision. This does not automatically remove content or constitute a complete statutory notice/counter-notice procedure. Read the configured public contact and service policies; those must be finalized before public launch.

## Render, preview and download

Save changes, review permissions and choose Render/Export. Watch actual queued/running/failed/completed states in job history. A cancelled task may wait for the current model stage; FFmpeg can stop cooperatively. Failed new renders preserve prior MP4s, which are labeled saved exports rather than new completed work.

Play, pause, replay, seek and adjust volume with the native player. Result/editor players attempt one refresh for an expired source; downloads obtain a fresh ticket at click time. If playback still fails, check the visible error and contact the operator with the project/job reference, not private keys.

Download one MP4 or batch ZIP. Inspect the actual local file before publishing elsewhere. HemLLM does not automatically post to YouTube/Instagram or guarantee that an edited video will avoid a copyright claim.

## Delete large files and retain settings

Project media controls offer Delete original, generated videos, ZIP or all project media, with confirmation. Deleting media can remove preview/re-download/re-render ability until you supply it again. Project history, caption/edit settings, rights documents, account preferences, Brand Kits and saved voices remain unless you delete the project/account itself.

On configured cloud installations, newly completed originals expire after24hours and outputs after72hours, unless retained within quota or required by active jobs. **Keep for3more days** extends retention within policy. Media Deleted/Expired status is shown honestly; deleted files are not magically recoverable from a retention extension.

Delete Project removes that project's records/media. Account deletion needs the explicit confirmation phrase, disables Studio access and queues data removal. Authentication identity removal can remain pending the operator's protected service configuration; backups/audits follow the finalized retention policy. Do not interpret a queued request as already completed erasure.

## If something is unavailable

The operator must configure cloud auth/storage/CPU workers and optional GPU services. The current public showcase is not a functioning hosted processing service. Use the manual launch guide for setup. Physical mobile, cloud privacy/large uploads/Mac-off operation and AI-voice similarity are separate acceptance checks; they are not proven by local screenshots.

Actual local acceptance screenshots are supplied alongside the delivered guide; they are not production-deployment evidence.
