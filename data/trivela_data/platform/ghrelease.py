"""GitHub Releases, resumable and verified (PR 38, C1).

A release is published in steps, and any step can be interrupted (cancelled job, lost runner, network error):

1. find the releases that already carry the tag (drafts included: they are invisible to the public);
2. create a **draft** if there is none (never a second one: two releases with the tag stop everything);
3. upload the assets the draft does not have yet; an asset left half-uploaded by an interrupted run is replaced;
4. download every asset back and compare its sha256 with the local package (and the package's own manifest);
5. only then make it public: `draft=false`, a prerelease for a candidate, the latest release for an approved one.

A retry runs the same steps and resumes where the previous attempt stopped. Two attempts of the same release build the
same *content* (IDENTITY: the app data and the approved state) but their own reports and timestamped metadata; a draft
is resumed only if its identity assets are this package's (the earlier attempt's run-specific files are replaced), and
an asset the package does not know, a different identity asset, or a public release that differs from the package or is
incomplete blocks the run (`ReleaseMismatch`): nothing public is ever overwritten, nothing is declared approved or
made latest before every asset has been downloaded back and verified.

The tag of a candidate or approved release points at the commit that was built (`target`); a public release whose tag
points elsewhere is reported, never moved.
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from .util import sha256_file

API = "https://api.github.com"
UPLOADS = "https://uploads.github.com"
PREFIX = {"candidate": "candidate-", "approved": "data-", "bronze": "bronze-"}


class ReleaseMismatch(RuntimeError):
    """An existing release does not match the package: the run stops, nothing is changed."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):  # the asset download redirects to storage: follow it without the token
        return None


class GitHubAPI:
    """The REST calls of a release (no GraphQL). Retries transient failures of idempotent calls."""

    def __init__(self, repo: str | None = None, token: str | None = None):
        self.repo = repo or os.environ.get("GITHUB_REPOSITORY") or "Sciassa/trivela"
        self.token = token or os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or ""

    # ---- transport ----
    def _open(self, method: str, url: str, *, data: bytes | None = None, headers: dict | None = None,
              retries: int = 3, follow: bool = True):
        h = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28", **(headers or {})}
        if self.token:
            h["Authorization"] = f"Bearer {self.token}"
        opener = urllib.request.build_opener() if follow else urllib.request.build_opener(_NoRedirect)
        last = None
        for attempt in range(retries if method in ("GET", "PATCH", "DELETE") else 1):
            try:
                return opener.open(urllib.request.Request(url, data=data, method=method, headers=h), timeout=600)
            except urllib.error.HTTPError as e:
                if not follow and e.code in (301, 302, 303, 307, 308):
                    return e
                if e.code < 500 or attempt == retries - 1:
                    raise
                last = e
            except (urllib.error.URLError, TimeoutError) as e:
                if attempt == retries - 1:
                    raise
                last = e
            time.sleep(2 ** attempt * 3)
        raise RuntimeError(f"{method} {url}: {last}")

    def _json(self, method: str, path: str, body: dict | None = None):
        data = json.dumps(body).encode() if body is not None else None
        with self._open(method, f"{API}/repos/{self.repo}/{path}", data=data,
                        headers={"Content-Type": "application/json"} if data else None) as r:
            raw = r.read()
        return json.loads(raw) if raw else None

    def _pages(self, path: str) -> list[dict]:
        out, page = [], 1
        while True:
            sep = "&" if "?" in path else "?"
            rows = self._json("GET", f"{path}{sep}per_page=100&page={page}")
            out += rows
            if len(rows) < 100:
                return out
            page += 1

    # ---- releases ----
    def releases(self) -> list[dict]:
        return self._pages("releases")

    def create_release(self, **body) -> dict:
        return self._json("POST", "releases", body)

    def update_release(self, rid: int, **body) -> dict:
        return self._json("PATCH", f"releases/{rid}", body)

    def delete_release(self, rid: int) -> None:
        self._json("DELETE", f"releases/{rid}")

    def assets(self, rid: int) -> list[dict]:
        return self._pages(f"releases/{rid}/assets")

    def upload_asset(self, rid: int, path: Path) -> dict:
        url = f"{UPLOADS}/repos/{self.repo}/releases/{rid}/assets?name={urllib.parse.quote(path.name)}"
        with self._open("POST", url, data=path.read_bytes(), headers={"Content-Type": "application/octet-stream"}) as r:
            return json.loads(r.read())

    def delete_asset(self, aid: int) -> None:
        self._json("DELETE", f"releases/assets/{aid}")

    def download_asset(self, aid: int, dest: Path) -> None:
        r = self._open("GET", f"{API}/repos/{self.repo}/releases/assets/{aid}",
                       headers={"Accept": "application/octet-stream"}, follow=False)
        location = r.headers.get("Location") if getattr(r, "code", 200) in (301, 302, 303, 307, 308) else None
        src = urllib.request.urlopen(location, timeout=600) if location else r      # storage URL: no token sent
        with src, open(dest, "wb") as fh:
            while chunk := src.read(1 << 20):
                fh.write(chunk)

    def delete_tag(self, tag: str) -> None:
        try:
            self._json("DELETE", f"git/refs/tags/{urllib.parse.quote(tag)}")
        except urllib.error.HTTPError as e:
            if e.code not in (404, 422):
                raise

    def tag_commit(self, tag: str) -> str | None:
        try:
            ref = self._json("GET", f"git/ref/tags/{urllib.parse.quote(tag)}")
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            raise
        obj = ref["object"]
        if obj["type"] == "tag":                       # annotated tag: the commit it points at
            obj = self._json("GET", f"git/tags/{obj['sha']}")["object"]
        return obj["sha"]


# the assets that define what a release *is*: under one tag they never change. The others (reports, metadata with
# timestamps, the open database) belong to the run that built them and may differ between two attempts.
IDENTITY = {"approved": ("app-data.tar.gz", "approved-state.json"), "candidate": ("app-data.tar.gz",), "bronze": None}


@dataclass
class Outcome:
    tag: str
    status: str                      # created | resumed | already_published | promoted
    release_id: int | None = None
    notes: list[str] = field(default_factory=list)


def _local_assets(path: Path) -> dict[str, str]:
    return {f.name: sha256_file(f) for f in sorted(path.iterdir()) if f.is_file()}


def _final_flags(kind: str) -> dict:
    return {"draft": False, "prerelease": kind == "candidate"}


def _is_final(rel: dict, kind: str) -> bool:
    return all(rel.get(k) == v for k, v in _final_flags(kind).items())


def _identity(kind: str, local: dict[str, str]) -> set[str]:
    ids = IDENTITY[kind]
    return set(local) if ids is None else set(ids) & set(local)


def _download_all(api: GitHubAPI, rid: int, dest: Path) -> dict[str, dict]:
    remote = {a["name"]: a for a in api.assets(rid)}
    dest.mkdir(parents=True, exist_ok=True)
    for n, a in remote.items():
        if a.get("state", "uploaded") == "uploaded":
            api.download_asset(a["id"], dest / n)
    return remote


def _self_consistent(dest: Path, remote: dict[str, dict]) -> list[str]:
    """A downloaded release against its own manifest: every asset listed, present, complete and with its checksum."""
    mf = dest / "release-manifest.json"
    if not mf.exists():
        return ["release-manifest.json missing"]
    listed = json.loads(mf.read_text(encoding="utf-8")).get("assets", {})
    bad = [f"{n}: not in its manifest" for n in sorted(set(remote) - set(listed) - {"release-manifest.json"})]
    for n, meta in sorted(listed.items()):
        f = dest / n
        if not f.exists():
            bad.append(f"{n}: missing or incomplete")
        elif sha256_file(f) != meta["sha256"]:
            bad.append(f"{n}: checksum differs from its manifest")
    return bad


def verify_remote(api: GitHubAPI, rid: int, local: dict[str, str], tmp: Path) -> list[str]:
    """Download every asset of the release and compare it with the local package; differences as text."""
    import shutil
    shutil.rmtree(tmp, ignore_errors=True)
    remote = _download_all(api, rid, tmp)
    bad = [f"{n}: on the release, not in the package" for n in sorted(set(remote) - set(local))]
    bad += [f"{n}: missing on the release" for n in sorted(set(local) - set(remote))]
    for n in sorted(set(local) & set(remote)):
        f = tmp / n
        if remote[n].get("state", "uploaded") != "uploaded" or not f.exists():
            bad.append(f"{n}: upload not complete")
        elif sha256_file(f) != local[n]:
            bad.append(f"{n}: checksum differs")
    shutil.rmtree(tmp, ignore_errors=True)
    return bad


def publish(api: GitHubAPI, path: Path, tag: str, *, kind: str, title: str, notes: str, target: str | None,
            work: Path) -> Outcome:
    """Publish the package directory `path` as `tag`, resuming a previous attempt; see the module docstring."""
    import shutil
    if kind not in PREFIX or not tag.startswith(PREFIX[kind]):
        raise ValueError(f"tag {tag!r} is not a {kind} tag ({PREFIX.get(kind)}…)")
    manifest = json.loads((path / "release-manifest.json").read_text(encoding="utf-8"))
    if manifest.get("kind") != kind:
        raise ValueError(f"package kind {manifest.get('kind')!r} is not {kind!r}")
    local = _local_assets(path)
    for name, meta in manifest["assets"].items():
        if local.get(name) != meta["sha256"]:
            raise ReleaseMismatch(f"{tag}: local package is corrupted ({name})")
    identity = _identity(kind, local)
    same = [r for r in api.releases() if r["tag_name"] == tag]
    if len(same) > 1:
        raise ReleaseMismatch(f"{tag}: {len(same)} releases carry this tag; remove the extra ones by hand")
    rel = same[0] if same else None
    notes_out: list[str] = []

    if rel is not None and not rel["draft"]:
        # already public: never overwritten. It must hold this content (identity assets) and be complete.
        dest = work / "public"
        shutil.rmtree(dest, ignore_errors=True)
        remote = _download_all(api, rel["id"], dest)
        bad = [f"{n}: differs from the package" for n in sorted(identity)
               if not (dest / n).exists() or sha256_file(dest / n) != local[n]]
        bad += _self_consistent(dest, remote)
        shutil.rmtree(dest, ignore_errors=True)
        if bad:
            raise ReleaseMismatch(f"{tag} is already public and does not match the package: {bad}")
        commit = api.tag_commit(tag)
        if target and commit and commit != target:
            notes_out.append(f"the tag points at {commit[:12]}, this run built {target[:12]} (same content)")
        if _is_final(rel, kind):
            return Outcome(tag, "already_published", rel["id"], notes_out)
        # left public but not promoted by an earlier version of the pipeline: complete and verified, so promote it
        final = api.update_release(rel["id"], **_final_flags(kind), make_latest="true" if kind == "approved" else "false")
        if not _is_final(final, kind):
            raise ReleaseMismatch(f"{tag}: GitHub did not publish the release as {kind}")
        return Outcome(tag, "promoted", rel["id"], notes_out)

    if rel is None:
        body = {"tag_name": tag, "name": title, "body": notes[:120000], "draft": True, "prerelease": kind != "approved"}
        if target:
            body["target_commitish"] = target
        rel = api.create_release(**body)
        status = "created"
    else:
        status = "resumed"
        # a draft of an interrupted attempt: its content must be this package's (identity assets)
        dest = work / "draft"
        shutil.rmtree(dest, ignore_errors=True)
        remote = _download_all(api, rel["id"], dest)
        foreign = [n for n in remote if n not in local]
        wrong = [n for n in identity if n in remote and remote[n].get("state", "uploaded") == "uploaded"
                 and sha256_file(dest / n) != local[n]]
        if foreign or wrong:
            shutil.rmtree(dest, ignore_errors=True)
            raise ReleaseMismatch(f"{tag}: the draft holds other content (unknown assets {foreign}, "
                                  f"different {wrong}); nothing was changed")
        for n, a in remote.items():
            # half-uploaded files and the run-specific files of the earlier attempt are replaced by this run's
            if a.get("state", "uploaded") != "uploaded" or sha256_file(dest / n) != local[n]:
                api.delete_asset(a["id"])
        shutil.rmtree(dest, ignore_errors=True)
        body = {"name": title, "body": notes[:120000]}
        if target and rel.get("target_commitish") != target:
            body["target_commitish"] = target          # still a draft: no tag exists yet
        api.update_release(rel["id"], **body)
    have = {a["name"] for a in api.assets(rel["id"])}
    uploaded_now = []
    for n in local:
        if n not in have:
            api.upload_asset(rel["id"], path / n)
            uploaded_now.append(n)
    bad = verify_remote(api, rel["id"], local, work / "check")
    if bad:
        mine = {b.split(":", 1)[0] for b in bad} & set(uploaded_now)
        for a in api.assets(rel["id"]):
            if a["name"] in mine:
                api.delete_asset(a["id"])                # our own corrupted uploads: the next attempt redoes them
        raise ReleaseMismatch(f"{tag}: assets do not match the package after upload: {bad}")
    existing = api.tag_commit(tag)
    if target and existing and existing != target:
        raise ReleaseMismatch(f"{tag}: a tag with this name already points at {existing[:12]}, not at {target[:12]}")
    final = api.update_release(rel["id"], tag_name=tag, **_final_flags(kind),
                               make_latest="true" if kind == "approved" else "false")
    if not _is_final(final, kind):
        raise ReleaseMismatch(f"{tag}: GitHub did not publish the release as {kind}")
    commit = api.tag_commit(tag)
    if target and commit and commit != target:
        raise ReleaseMismatch(f"{tag}: the tag points at {commit[:12]}, not at the built commit {target[:12]}")
    return Outcome(tag, status, rel["id"], notes_out)
