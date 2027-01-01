# Release policy

This repository is `qpg93/apple-music-root-patch` (`origin`, branch `main`).
Always pass `-R qpg93/apple-music-root-patch` to `gh` commands or set `GH_REPO`.
`upstream` is a different project. Never push all local tags.

## Publish automatically

When delivering a verified Apple Music version, a user-facing tool change or a
build/verification fix to `main`, **finish the task by publishing a GitHub
Release without waiting for a separate request**. Respect explicit local-only,
review-only, no-push or no-release instructions. Do not publish on store alerts,
failed checks, unmerged changes or documentation-only edits.

1. Inspect `origin` tags, existing Releases and changes since the last one.
   Version the **tooling** as `vMAJOR.MINOR.PATCH`, not the Android app. Bump
   minor for new capabilities, patch for maintenance, major for breaking changes.
2. For a new app version verify the source, digest, Apple signer, build and
   output before updating `tools/known_versions.json`. Update the READMEs and
   version notes. State ABI/SDK restrictions and what has not been device-tested.
3. Run the checks in `.github/workflows/ci.yml`. Review the staged files, push
   only the intended commits to `origin/main`, then wait for the **push CI run
   on that exact SHA** to succeed. On failure or a changed branch tip, stop.
4. Create an annotated tag on that SHA. The first line is `vX.Y.Z — summary`,
   followed by a blank line and English release notes. Include notable changes,
   limitations and a link to the relevant docs. Preserve Markdown headings with
   `git tag -a --cleanup=verbatim -F "$notes_file" "$tag" "$sha"`, then
   `git push origin "refs/tags/$tag"`. `.github/workflows/release.yml` publishes
   the notes automatically. If it fails, inspect the run and rerun it on the
   original tag when safe. Never move, delete or recreate a published tag.
5. Verify the public Release URL, tag target, Latest status and empty asset list.
   Only then close the corresponding version issue with a link to the Release
   and report the URL and any untested behavior to the user.

**Source and documentation only.** No Apple binaries, APK/APKM/XAPK files,
third-party JARs, signing keys or build outputs in Git, Release assets or CI
artifacts. GitHub's automatic source archives are sufficient.

For historical backfills, use the original tested commit for each missing
milestone and `gh release create --verify-tag --latest=false` if the commit
predates the workflow. Clearly label historical notes. Never overwrite existing
Releases or import upstream tags. Group minor housekeeping with its milestone.
