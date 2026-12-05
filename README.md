# Open Media Indexing Registry & Schema Specification (v1)

[![Schema Version](https://img.shields.io/badge/schema-v1-blue.svg)](v1/manifest.json) [![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE) [![jsDelivr CDN](https://img.shields.io/badge/CDN-jsDelivr-orange.svg)](https://cdn.jsdelivr.net/gh/cuckcoder/torrentapi-registry@main/v1/manifest.json)

Declarative, engine-agnostic JSON schemas for decoupled media indexing clients (Rust, TypeScript, Go, Python), paired with automated 12-hour mirror health probing, SHA-256 differential sync, and strict cinema isolation.

> **⚠️ EDUCATIONAL AND RESEARCH PURPOSES ONLY**
>
> This repository is published strictly for **educational, academic, and research purposes** to demonstrate the design of declarative metadata schemas, URL routing protocols, and distributed taxonomy synchronization over CDNs.
>
> **Zero Tolerance for Piracy**:
> The authors and contributors of this project strictly **do not support, encourage, promote, or condone digital piracy, copyright infringement, or any unauthorized access to or distribution of copyrighted intellectual property in any form or jurisdiction**.

## Legal Policy & DMCA Safe Harbor Notice (17 U.S.C. § 512)

This repository strictly serves as a passive, machine-readable directory of structural definitions:
- **No Torrent Files**: No `.torrent` files are hosted, cached, stored, or transferred.
- **No Magnet URIs**: No magnet links (`magnet:?xt=`) are stored or indexed in any JSON schema.
- **No Info-Hashes**: No cryptographic BitTorrent SHA-1 or SHA-256 info-hashes are present.
- **No Copyrighted Multimedia**: No media, audio, video, or data streams reside on or pass through this repository.
- **Declarative Schemas Only**: All files are abstract structural parsing selectors and endpoint templates intended for client-side processing. All network connections and content retrieval occur solely on the end-user's device under the user's voluntary direction.

Compliant with 17 U.S.C. § 512 (DMCA Safe Harbor) and the Open Search / Declarative Content protocol standard.

## Client Quick Start (Differential CDN Sync)

1. Fetch the lightweight root manifest (`~2 KB`) for SHA-256 change detection:
   ```text
   https://raw.githubusercontent.com/cuckcoder/torrentapi-registry/main/v1/manifest.json
   ```
2. Download only files whose SHA-256 checksum changed via jsDelivr CDN:
   ```text
   https://cdn.jsdelivr.net/gh/cuckcoder/torrentapi-registry@main/v1/<file>
   ```
3. Fall back cleanly to a bundled offline `assets/registry/v1/` snapshot on first launch.

See [`docs/REGISTRY_SPEC.md`](docs/REGISTRY_SPEC.md) for the complete execution engine specification.

## Supported Provider Schemas

| Provider | Engine | Scope | Schema File |
|---|---|---|---|
| `piratebay` | `json` | Movies, TV, Audio, Software, Games | [`v1/providers/piratebay.json`](v1/providers/piratebay.json) |
| `yts` | `json` | Movies (`720p`, `1080p`, `2160p`, `3D`, 26 genres) | [`v1/providers/yts.json`](v1/providers/yts.json) |
| `eztv` | `json` | TV Series & Episodes (IMDb ID + streams) | [`v1/providers/eztv.json`](v1/providers/eztv.json) |
| `nyaa` | `rss` | Anime & Live-Action Asian Media | [`v1/providers/nyaa.json`](v1/providers/nyaa.json) |
| `1337x` | `html` | Movies, TV, Anime, Documentaries | [`v1/providers/1337x.json`](v1/providers/1337x.json) |
| `limetorrents` | `html` | Verified Multi-Category Releases | [`v1/providers/limetorrents.json`](v1/providers/limetorrents.json) |

## Directory Structure

| File | Description | Path |
|---|---|---|
| Manifest | Root SHA-256 checksum index for differential sync | [`v1/manifest.json`](v1/manifest.json) |
| Categories | Cinema video categories (`movies`, `tv`, `anime`, `documentaries`, `live-action`) | [`v1/categories.json`](v1/categories.json) |
| Languages | Regional & dual-audio regex detection rules | [`v1/languages.json`](v1/languages.json) |
| Metadata Rules | Video stream badge rules (resolution, codec, source, audio, HDR) | [`v1/metadata_rules.json`](v1/metadata_rules.json) |
| Feeds | Curated home-screen shelves and time-windowed feeds | [`v1/feeds.json`](v1/feeds.json) |
| Trackers | Active BitTorrent announce trackers (auto-synced) | [`v1/trackers.json`](v1/trackers.json) |
| Providers | Declarative JSON, RSS, and HTML extraction schemas | [`v1/providers/`](v1/providers/) |
| Adult Extension | Optional isolated adult (18+) delta overrides | [`v1/extensions/adult.json`](v1/extensions/adult.json) |
| Client Spec | Client-side execution engine specification | [`docs/REGISTRY_SPEC.md`](docs/REGISTRY_SPEC.md) |
| License | MIT License | [`LICENSE`](LICENSE) |

## Automated Mirror Health & Tracker Sync

Every 12 hours, [`.github/workflows/mirror-health.yml`](.github/workflows/mirror-health.yml) runs [`.github/scripts/update_registry.py`](.github/scripts/update_registry.py) to probe upstream mirrors for HTTP 200 payload validity (rejecting Cloudflare challenges and parked domains), rank the fastest healthy mirrors first, refresh `v1/trackers.json`, recompute SHA-256 digests in `v1/manifest.json`, and purge jsDelivr edge cache.

## License

Licensed under the [MIT License](LICENSE).
