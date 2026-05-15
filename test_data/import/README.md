# Local Music Import

Put one album per folder here, then run:

```bash
python scripts/import_music_library.py
```

Folders whose names start with `_` are ignored, so `_example` is safe to keep as a template.

Folders whose names start with `_` are ignored, so `_example` is safe to keep as a template.

Large real audio files should stay outside git. This directory is ignored by default except for this README and `_example`.

Expected album folder shape:

```text
some-album/
  album.json
  album-cover.png
  01 - Track One.mp3
  01 - Track One.jpg
  02 - Track Two.flac
```

Track covers are matched to audio files by the same file name stem, regardless of extension.

`album.json` can use only album-level metadata:

```json
{
  "artistName": "Artist Name",
  "albumTitle": "Album Title",
  "genreName": "Electronic",
  "year": 2026,
  "gradient": 4
}
```

For a larger demo catalog, add a `tracks` array when filenames are not good display titles:

```json
{
  "artistName": "Artist Name",
  "albumTitle": "Album Title",
  "genreName": "Electronic",
  "year": 2026,
  "gradient": 4,
  "moodTags": ["focus", "calm"],
  "energy": 0.42,
  "tempoHint": "medium",
  "tracks": [
    { "fileName": "a1.mp3", "title": "Warm Signal", "trackNumber": 1 },
    { "fileName": "a2.flac", "title": "Late City", "trackNumber": 2 }
  ]
}
```

`moodTags`, `energy`, and `tempoHint` are optional planning metadata for recommendation experiments. The current import API stores the playable catalog fields; the recommendation service can estimate mood from genre, duration, popularity, and gradient when these fields are absent.

Suggested legal sources for a diploma demo catalog:

- FMA / Free Music Archive Creative Commons tracks
- Jamendo tracks with a license suitable for demo use
- Internet Archive audio with explicit reuse permission
- Your own tracks or tracks with written permission

Recommended size for the local demo: 40-80 tracks across several genres and artists. Import from a local folder via:

```powershell
$env:IMPORT_ROOT="C:\path\to\beatquest-demo-music"
python scripts/import_music_library.py
```

To clear a local demo catalog manually, use the dry run first:

```bash
python scripts/clear_music_catalog.py
python scripts/clear_music_catalog.py --confirm
```

Add `--delete-media` only when you also want to remove referenced MinIO objects.

## Deezer 30-second Preview Catalog

For a more convincing recommendation demo, use Deezer previews instead of full tracks. The files are downloaded locally, imported through the normal admin API, and ignored by git:

```bash
python scripts/reset_demo_music_catalog.py --confirm --delete-media --clear-user-signals
python scripts/fetch_deezer_preview_catalog.py --limit 200 --import
python scripts/seed_demo_recommendation_signals.py --profile electro
```

The Deezer script writes:

```text
test_data/import/deezer_preview_catalog/
  manifest.json
  audio/
  covers/
```

`manifest.json` keeps source URLs and Deezer IDs for traceability. Use `--reuse-manifest` when you want to retry import without querying Deezer again.
