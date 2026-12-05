# Client-Side Developer Specification: Torrent Registry Engine

## 1. Overview & Architecture

The Torrent Registry provides a declarative, decoupled architecture enabling client applications (specifically a **Rust Core** data layer paired with a **React Native UI**) to execute multi-source indexing without hardcoding brittle provider scraping logic inside application binaries.

## 2. Synchronization Protocol

### 2.1 Two-Phase Differential Sync
1. **Manifest Probe (Fast Edge Sync)**:
   - Client queries `https://raw.githubusercontent.com/cuckcoder/torrentapi-registry/main/v1/manifest.json` (~800 bytes).
   - GitHub raw CDN edge cache refreshes within 5 minutes of any registry commit.
2. **SHA-256 Checksum Diffing**:
   - Compare `files[name].sha256` in the manifest against the locally cached SHA-256 hashes.
   - If identical, zero network bandwidth is consumed.
3. **CDN Asset Download (High-Bandwidth Accelerated Sync)**:
   - For only the files with modified checksums, download via the global jsDelivr CDN edge:
     `https://cdn.jsdelivr.net/gh/cuckcoder/torrentapi-registry@main/v1/<file>`
   - Benefiting from global CDN multi-region points of presence (PoP).

### 2.2 Offline-First / Bundled Fallback
- Applications bundle a baseline snapshot of `v1/` directly inside the app bundle (e.g. `assets/registry/v1/`).
- On first launch or when the device has zero internet connectivity, the Rust core loads the bundled snapshot.
- The UI renders instantly with zero splash-screen blocking, achieving true **100% offline-first resilience**.
- Differential sync runs asynchronously in the background.

## 3. Generic Client Execution Engines

### 3.1 JSON Engine (e.g., YTS, The Pirate Bay, EZTV)
- **Endpoint Formatting**: Interpolates query parameters (`{query}`, `{page}`, `{limit}`, `{category_id}`).
- **Root Traversal**: Navigates JSON document using `root_path` (`data.movies`, `torrents`, or `$`).
- **Multi-Item Expansion**: If `multi_item_expansion` is defined (e.g., YTS `torrents` array under each movie), expands child torrent items into individual release streams.
- **Field Mappings**: Evaluates dot-notation or template strings (`{movie.title_long} [{torrent.quality}]`).

### 3.2 RSS Engine (e.g., Nyaa)
- **Feed Retrieval**: Queries XML feed endpoints formatted with query and category code.
- **Node Selection**: Iterates over XML children matching `item_selector` (`item`).
- **Namespaced Extraction**: Extracts standard RSS tags (`title`, `link`, `guid`) and custom XML namespace tags (`nyaa:infoHash`, `nyaa:seeders`, `nyaa:trusted`).

### 3.3 HTML Engine (e.g., 1337x, LimeTorrents)
- **URL Routing**: Formats URL templates (`/search/{query}/{page}/`, `/category-search/{query}/{category}/{page}/`).
- **DOM Parsing**: Traverses DOM tree using CSS selectors (`row_selector`: `table.table-list tbody tr`).
- **Attribute Extraction**: Extracts text, inner attributes (`href`, `src`), or applies regex capture groups (e.g. `id`, `size`, `category`).
- **Top-N Detail Page Resolution**: Evaluates detail page selectors (`detail_fields`) on demand for top search results to extract magnet links and info-hashes.

## 4. Video & Cinema Isolation

- Default registry schemas (`categories.json`, `feeds.json`, and core `providers/*.json`) strictly contain **video cinema content**:
  - `movies`: 4K UHD, 1080p, 720p feature films.
  - `tv`: TV series, full seasons, and episodes.
  - `anime`: Japanese animation, subbed, dubbed, and dual-audio.
  - `documentaries`: Science, nature, history, and factual cinema.
  - `live-action`: Asian drama and live action television.
  - `video`: Unified video umbrella across cinema categories.
- Non-video categories (Audio, Software, Games, Books) and adult releases are excluded from core files.

## 5. Adult (18+) Optional Delta Patching

- Adult content is segregated into `v1/extensions/adult.json` and is never included in the core app bundle.
- When an end-user explicitly enables adult content in application settings, the client fetches `extensions/adult.json` and performs an in-memory delta merge:
  - Appends `category` (`xxx`) to the active categories list.
  - Appends adult feeds to the home feed index.
  - Applies `provider_overrides` to provider definitions:
    - Clears `blocked_categories` / `blocked_category_prefixes` / `blocked_subcategory_ids`.
    - Merges `category_map["xxx"]`, `category_slugs["xxx"]`, `top100_map["xxx"]`, and `subcategories["xxx"]`.
- Disabling the toggle simply reloads the core registry without mutating the filesystem.

## 6. Language & Audio Detection

- Rules in `v1/languages.json` provide regular expressions for identifying Hindi, Bollywood, Dual Audio, and regional media:
  - `hindi`: `\b(hindi|hin|bollywood)\b` (with `case_insensitive: true`)
  - `dual_audio`: `\b(dual[\s._-]?audio|multi[\s._-]?audio|hin[\s._-]?eng|eng[\s._-]?hin)\b` (with `case_insensitive: true`)
  - `english_sub`: `\b(esubs?|msubs?|multi[\s._-]?subs?|eng[\s._-]?subs?|subbed)\b` (with `case_insensitive: true`)
  - `south_indian`: `\b(tamil|telugu|malayalam|kannada|south[\s._-]?dub)\b` (with `case_insensitive: true`)
  - `asian_drama`: `\b(kdrama|k-drama|c-drama|cdrama|jdrama|j-drama|korean|japanese|mandarin|cantonese)\b` (with `case_insensitive: true`)

## 7. Metadata Normalization & Badge Rules (metadata_rules.json)

`v1/metadata_rules.json` contains declarative regex patterns for extracting and normalizing video stream badges directly in client-side applications (Rust Core / React Native UI):
- **Resolution**: Maps 4K, UHD, 1080p, 720p, etc., to canonical resolution badges (`2160p`, `1080p`, `720p`).
- **Codec**: Identifies and canonicalizes video codecs (`x265`, `x264`, `av1`, `xvid`).
- **Source**: Classifies release sources (`bluray`, `web-dl`, `webrip`, `hdtv`, `dvdrip`, `remux`).
- **Audio**: Extracts surround and high-fidelity audio formats (`atmos`, `truehd`, `dts-hd`, `dts`, `eac3`, `ddp5.1`, `aac`, `flac`).
- **HDR**: Detects high-dynamic-range standards (`dolby-vision`, `hdr10+`, `hdr10`, `hdr`, `hlg`).
- **Language**: Detects dual-audio, multi-audio, and regional language dubs.

## 8. TMDB & Cinemeta Metadata / Poster Enrichment Protocol

Mobile client apps can enrich lean torrent metadata with rich cover art, backdrops, and cinema summaries:
1. **IMDb ID Resolution**: When a torrent release includes an IMDb ID (e.g. `tt15239678` from EZTV or YTS), the client directly queries Cinemeta:
   `https://v3-cinemeta.strem.io/meta/{type}/{imdb_id}.json`
   or the TMDB Find endpoint:
   `https://api.themoviedb.org/3/find/{imdb_id}?external_source=imdb_id`
2. **Fuzzy Title & Year Matching**: When IMDb ID is absent, the client extracts clean title and year using regex rules, then queries TMDB search (`/search/movie` or `/search/tv`).
3. **Zero-Latency Cached Posters**: Enriched posters and metadata are cached in local SQLite/MMKV on the device.

## 9. Sentinel Rules & Empty Result Handling

Certain upstream JSON APIs (e.g. APIBay / The Pirate Bay) return HTTP 200 with sentinel error payloads when no results match a search (e.g. `[{"id": "0", "name": "No results returned"}]`).
- Provider definitions declare `sentinel_rules`: an array of field-equality rules.
- The client engine inspects incoming items against `sentinel_rules`; if any sentinel condition matches, the item is discarded and treated as an empty result set.

## 10. Regex Info-Hash & Detail Page Extraction

For providers whose torrent detail pages lack structured magnet link elements (e.g. LimeTorrents), the HTML engine evaluates regex patterns defined in `detail_fields.info_hash.regex`:
- Pattern: `Torrent Hash\s*:\s*([0-9a-fA-F]{40})` with `case_insensitive: true`
- The extracted 40-character hex string is combined with public tracker announce URLs from `v1/trackers.json` to construct a standard BitTorrent magnet URI (`magnet:?xt=urn:btih:<hash>&tr=...`) on the client.
