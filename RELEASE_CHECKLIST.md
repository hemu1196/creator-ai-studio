# Public-release checklist

## Verified locally

- [x] Existing V6 code and optional cloud storage fixes retained in the main checkout.
- [x] Local SQLite/files/Whisper/FFmpeg operation without cloud credentials.
- [x] Loopback launcher, health and owned-process shutdown controls; no unrelated port killing.
- [x] Minimum-free-space checks, explicit cleanup preview/confirmation and protected data exclusions.
- [x] Real small-media generation in all five modes; H.264/AAC/yuv420p/faststart, MP4 and ZIP/range checks.
- [x] Backend suite and frontend transport tests; production build via Webpack.
- [x] Actual local UI screenshots using synthetic projects.
- [x] No deployment workflow; Vercel branch auto-deployment disabled in both possible config roots.

## Owner actions before publication

1. Review LOCAL_RELEASE_REPORT.md, the PR and all historical privacy/license limitations.
2. Approve an application license. No license was selected automatically; do not label this open source until it is approved and added.
3. Decide whether to retain historical synthetic fixture/screenshot blobs and historical machine paths. Do not rewrite history without separate approval. Secret scan passing is not a guarantee of complete privacy.
4. Test a fresh clone/install on a second Apple Silicon Mac; Ubuntu/Windows/ARM64 certification remains pending.
5. If any credential is discovered later, stop publication, rotate it and approve history remediation first.
6. Review and merge the development PR manually when ready. Merging a Vercel-linked main branch can trigger deployment: disconnect/disable that integration deliberately before merging if the no-deployment policy remains in force. Branch-specific suppression does not disable main.
7. Only after that review, manually change GitHub repository visibility to Public. Review collaborator access, GitHub warnings, Actions settings and remaining archived cloud notes. Do not publish a release containing models, private data or built dependency directories.
8. Create a tagged public release only with separate approval and verified installation instructions.

## Deliberately unverified / unavailable

- Clean install on a second machine; native Ubuntu/Windows/Linux ARM64 execution; Docker builds.
- Default Turbopack compiler in the restricted agent environment (Webpack production build passed).
- Private GPU AI synthesis/cloning without a configured validated service; no CPU cloning claim.
- Large real-world projects under simultaneous external disk pressure. Storage estimates are not hard filesystem quotas.

No originals, existing renders, saved projects, databases, credentials, encryption keys or Whisper models were deleted to reclaim space. Cleanup approval is separate from code-publication approval.
