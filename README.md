# REVSHIFT — Official releases

Download the latest published Windows or Android build from [Releases](https://github.com/visualxgame-cmyk/revshift-releases/releases).

This repository distributes game builds and update metadata only. The Unity project source is not published here.

## Publishing (maintainer)

1. Build the game with the new numeric version, keeping the Android package ID and signing identity.
2. Create a GitHub Release with a tag such as `v1.4.0`. Upload `REVSHIFT.zip` (complete Windows build) and/or `REVSHIFT.apk` (signed Android package).
3. Publish a stable release. The GitHub Actions workflow derives `manifest.json` from the newest released package for each platform and includes the asset size and SHA-256 digest. Drafts and pre-releases are ignored.
4. Check the [workflow result](https://github.com/visualxgame-cmyk/revshift-releases/actions) and [update manifest](https://raw.githubusercontent.com/visualxgame-cmyk/revshift-releases/main/manifest.json). If needed, use **Run workflow** to regenerate it after editing assets.

Do not replace an already published package in place: publish a new version instead. Do not upload unpublished source files, signing keys or private data.
