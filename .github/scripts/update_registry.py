"""Zero-dependency autonomous updater for torrent registry: mirror latency probe & tracker sync."""

import concurrent.futures
import hashlib
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import urllib.request
import urllib.error

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

PROVIDER_HEALTH_PATHS = {
    "piratebay": "/precompiled/data_top100_recent_48.json",
    "yts": "/api/v2/list_movies.json?limit=1",
    "eztv": "/api/get-torrents?limit=1",
    "nyaa": "/?page=rss",
    "1337x": "/top-100",
    "limetorrents": "/top100",
}

UPSTREAM_TRACKERS = [
    "https://raw.githubusercontent.com/ngosang/trackerslist/master/trackers_best.txt",
    "https://raw.githubusercontent.com/XIU2/TrackersListCollection/master/best.txt",
]
VALID_PROTOCOLS = ("udp://", "http://", "https://", "wss://")
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"


def validate_mirror_content(provider_name: str, content: bytes) -> bool:
    """Validate that the mirror returned expected payload rather than a Cloudflare challenge/block page."""
    if not content:
        return False
    name = (provider_name or "").lower()
    if name in ("piratebay", "yts", "eztv"):
        stripped = content.strip()
        return stripped.startswith(b"{") or stripped.startswith(b"[")
    elif name in ("nyaa",):
        lowered = content[:16384].lower()
        return b"<rss" in lowered or b"<?xml" in lowered
    elif name in ("1337x",):
        lowered = content[:16384].lower()
        if any(bad in lowered for bad in (b"for sale", b"forsale", b"abovedomains", b"buy this domain", b"just a moment", b"checking your browser")):
            return False
        has_html = b"<html" in lowered or b"<table" in lowered or b"<!doctype" in lowered
        return has_html and (b"table-list" in lowered or b"1337x" in lowered)
    elif name in ("limetorrents",):
        lowered = content[:16384].lower()
        if any(bad in lowered for bad in (b"for sale", b"forsale", b"abovedomains", b"buy this domain", b"just a moment", b"checking your browser")):
            return False
        has_html = b"<html" in lowered or b"<table" in lowered or b"<!doctype" in lowered
        return has_html and (b"table2" in lowered or b"limetorrents" in lowered)
    return True


def probe_single_mirror(url: str, probe_path: str = "/", timeout: float = 4.0, provider_name: str = "") -> Tuple[str, bool, float]:
    """Probe a single mirror URL against an active endpoint and require 200 <= status < 300 with valid content."""
    full_url = f"{url.rstrip('/')}{probe_path}"
    req = urllib.request.Request(
        full_url,
        headers={"User-Agent": USER_AGENT},
        method="GET",
    )
    start = datetime.now()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = resp.getcode()
            raw = resp.read(16384)
            content = bytes(raw) if isinstance(raw, (bytes, bytearray)) else b"[]"
            if 200 <= status < 300 and validate_mirror_content(provider_name, content):
                latency_ms = (datetime.now() - start).total_seconds() * 1000.0
                return (url, True, latency_ms)
            return (url, False, 99999.0)
    except Exception:
        return (url, False, 99999.0)


def update_provider_mirrors(provider_file: Path) -> bool:
    """Probe and re-order provider mirrors with hysteresis tie-breaker."""
    with open(provider_file, "r", encoding="utf-8") as f:
        data = json.load(f)

    mirrors = data.get("mirrors", [])
    if not mirrors or len(mirrors) <= 1:
        return False

    old_primary = mirrors[0]
    provider_name = provider_file.stem.lower()
    probe_path = PROVIDER_HEALTH_PATHS.get(provider_name, "/")

    with concurrent.futures.ThreadPoolExecutor(max_workers=min(len(mirrors), 8)) as executor:
        futures = [executor.submit(probe_single_mirror, m, probe_path, 4.0, provider_name) for m in mirrors]
        results = [f.result() for f in futures]

    healthy = [(url, lat) for url, ok, lat in results if ok]
    failed = [url for url, ok, _ in results if not ok]

    if not healthy:
        logger.warning("No healthy mirrors found for %s; keeping current order", provider_file.name)
        return False

    healthy.sort(key=lambda x: x[1])

    if provider_name == "piratebay":
        apibay_entry = next((item for item in healthy if "apibay.org" in item[0]), None)
        if apibay_entry:
            healthy.remove(apibay_entry)
            healthy.insert(0, apibay_entry)
    else:
        best_url, best_lat = healthy[0]
        old_primary_entry = next((item for item in healthy if item[0] == old_primary), None)
        if old_primary_entry and old_primary_entry[0] != best_url:
            old_lat = old_primary_entry[1]
            if old_lat - best_lat < 50.0:
                healthy.remove(old_primary_entry)
                healthy.insert(0, old_primary_entry)

    new_order = [u for u, _ in healthy] + failed
    if new_order != mirrors:
        logger.info("Reordering mirrors for %s: %s (was %s)", provider_file.name, new_order[0], mirrors[0])
        data["mirrors"] = new_order
        with open(provider_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        return True

    return False


def sync_trackers(trackers_file: Path) -> bool:
    """Fetch upstream tracker lists with defensive fallback shield."""
    existing_trackers = []
    if trackers_file.exists():
        try:
            with open(trackers_file, "r", encoding="utf-8") as f:
                existing_trackers = json.load(f).get("trackers", [])
        except Exception:
            pass

    fetched = []
    for url in UPSTREAM_TRACKERS:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=5.0) as resp:
                text = resp.read().decode("utf-8")
                for line in text.splitlines():
                    cleaned = line.strip()
                    if cleaned and cleaned.startswith(VALID_PROTOCOLS):
                        fetched.append(cleaned)
        except Exception as exc:
            logger.warning("Failed to fetch %s: %s", url, exc)

    if not fetched:
        logger.info("No upstream trackers fetched; keeping existing list")
        return False

    seen = set()
    merged = []
    DEAD_DOMAINS = ('coppersurfer.tk', 'leechers-paradise.org', 'rarbg.com', 'rarbg.me', 'rarbg.to', 'pirateparty.gr')
    for tr in fetched + existing_trackers:
        if tr not in seen and tr.startswith(VALID_PROTOCOLS) and not any(d in tr for d in DEAD_DOMAINS):
            seen.add(tr)
            merged.append(tr)

    new_trackers = merged[:20]
    if new_trackers != existing_trackers:
        logger.info("Updating %s with %d fresh trackers", trackers_file.name, len(new_trackers))
        with open(trackers_file, "w", encoding="utf-8") as f:
            json.dump({"trackers": new_trackers}, f, indent=2)
        return True

    return False


def compute_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def update_manifest_if_needed(repo_root: Path, changed: bool) -> None:
    v1_dir = repo_root / "v1"
    manifest_file = v1_dir / "manifest.json"
    if not manifest_file.exists():
        return

    with open(manifest_file, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    files = manifest.get("files", {})
    providers = files.get("providers", {})
    any_diff = False

    for name, item in files.items():
        if name == "providers":
            for p_name, p_item in providers.items():
                p_path = repo_root / p_item["path"]
                if p_path.exists():
                    new_sha = compute_sha256(p_path)
                    if new_sha != p_item["sha256"]:
                        p_item["sha256"] = new_sha
                        any_diff = True
        else:
            item_path = repo_root / item["path"]
            if item_path.exists():
                new_sha = compute_sha256(item_path)
                if new_sha != item["sha256"]:
                    item["sha256"] = new_sha
                    any_diff = True

    exts = manifest.get("extensions", {})
    for ext_name, ext_item in exts.items():
        ext_path = repo_root / ext_item["path"]
        if ext_path.exists():
            new_sha = compute_sha256(ext_path)
            if new_sha != ext_item["sha256"]:
                ext_item["sha256"] = new_sha
                any_diff = True

    if changed or any_diff:
        manifest["generated_at"] = datetime.now(timezone.utc).isoformat()
        manifest["revision"] = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M")
        with open(manifest_file, "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2)
        logger.info("Manifest updated with new SHA-256 digests and revision %s", manifest["revision"])
    else:
        logger.info("No changes detected; manifest unchanged")


def main() -> None:
    repo_root = Path(__file__).resolve().parent.parent.parent
    v1_dir = repo_root / "v1"
    if not v1_dir.exists():
        logger.error("v1 directory not found at %s", v1_dir)
        return

    changed = False

    prov_dir = v1_dir / "providers"
    if prov_dir.exists():
        for prov_file in sorted(prov_dir.glob("*.json")):
            if update_provider_mirrors(prov_file):
                changed = True

    trackers_file = v1_dir / "trackers.json"
    if sync_trackers(trackers_file):
        changed = True

    update_manifest_if_needed(repo_root, changed)


if __name__ == "__main__":
    main()
