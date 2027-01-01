"""Publish the REVSHIFT feed from stable, uploaded GitHub Release assets only.

This script belongs in the public releases repository. It never needs a Supabase
key, a Unity project, or access to the private game source.
"""
import base64
import json
import os
import re
import urllib.request

REPOSITORY = "visualxgame-cmyk/revshift-releases"
API = f"https://api.github.com/repos/{REPOSITORY}"
BRANCH = "main"
FILES = {"windows": "REVSHIFT.zip", "android": "REVSHIFT.apk", "linux": "REVSHIFT-linux.zip"}
MAX_BYTES = 2 * 1024**3


def empty():
    return {"version": "", "url": "", "notes": "", "bytes": 0, "sha256": ""}


def version_key(tag):
    if not isinstance(tag, str) or not re.fullmatch(r"v[0-9]+(?:\.[0-9]+){1,3}", tag):
        return None
    version = tag[1:]
    if len(version) > 32:
        return None
    nums = tuple(map(int, version.split(".")))
    if any(n > 2147483647 for n in nums) or not any(nums):
        return None
    return nums + (0,) * (4 - len(nums))


def select_releases(releases):
    best = {}
    for release in releases:
        tag = release.get("tag_name")
        key = version_key(tag)
        if release.get("draft") or release.get("prerelease") or key is None:
            continue
        for platform, name in FILES.items():
            assets = [a for a in release.get("assets", []) if a.get("name") == name]
            if not assets:
                continue
            if len(assets) != 1:
                raise ValueError(f"Duplicate {name} in {tag}")
            current = best.get(platform)
            if current is None or key > current[0]:
                best[platform] = (key, release, assets[0])
            elif key == current[0] and release.get("id") != current[1].get("id"):
                raise ValueError(f"Ambiguous version {tag} for {platform}")
    return best


def generate_manifest(releases, existing):
    if not isinstance(existing, dict) or existing.get("schema") != 1:
        raise ValueError("The existing update manifest has an unsupported schema")
    result = {"schema": 1, **{p: empty() for p in FILES}, "ios": existing.get("ios") or empty()}
    for platform, (_, release, asset) in select_releases(releases).items():
        tag = release["tag_name"]
        expected = f"https://github.com/{REPOSITORY}/releases/download/{tag}/{FILES[platform]}"
        digest, size = asset.get("digest"), asset.get("size")
        if asset.get("state") != "uploaded" or not isinstance(digest, str) or not re.fullmatch(r"sha256:[0-9a-fA-F]{64}", digest):
            raise ValueError(f"{tag}/{FILES[platform]} has no completed SHA-256 metadata; retry after upload finishes")
        if type(size) is not int or not 0 < size < MAX_BYTES or asset.get("browser_download_url") != expected:
            raise ValueError(f"Invalid release asset metadata for {tag}/{FILES[platform]}")
        notes = (release.get("body") or "New REVSHIFT update.").strip()
        # Unity's string.Length counts UTF-16 code units, not Python code points.
        notes = notes.encode("utf-16-le")[:2000].decode("utf-16-le", errors="ignore")
        result[platform] = {"version": tag[1:], "url": expected, "notes": notes, "bytes": size, "sha256": digest[7:].lower()}
    return result


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def api(path, payload=None):
    # Never forward the workflow token to a downloaded asset or redirected host.
    req = urllib.request.Request(API + path, headers={
        "Authorization": "Bearer " + os.environ["GITHUB_TOKEN"],
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "REVSHIFT-Release-Manifest",
        "Content-Type": "application/json",
    }, data=None if payload is None else json.dumps(payload).encode("utf-8"), method="GET" if payload is None else "PUT")
    with urllib.request.build_opener(NoRedirect()).open(req, timeout=30) as reply:
        return json.load(reply)


def main():
    if os.environ.get("GITHUB_REPOSITORY", "").lower() != REPOSITORY:
        raise RuntimeError("Wrong release repository")
    releases = []
    for page in range(1, 101):
        batch = api(f"/releases?per_page=100&page={page}")
        releases.extend(batch)
        if len(batch) < 100:
            break
    else:
        raise RuntimeError("Too many releases; refusing to publish an incomplete list")
    previous = api(f"/contents/manifest.json?ref={BRANCH}")
    existing = json.loads(base64.b64decode(previous["content"]))
    manifest = generate_manifest(releases, existing)
    if manifest == existing:
        print("Update manifest already current.")
        return
    data = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    if len(data) > 32768:
        raise ValueError("Manifest exceeds client size limit")
    api("/contents/manifest.json", {"message": "Publish REVSHIFT update manifest", "branch": BRANCH,
        "sha": previous["sha"], "content": base64.b64encode(data).decode("ascii")})
    print("Published:", {p: manifest[p]["version"] for p in FILES})


if __name__ == "__main__":
    main()
