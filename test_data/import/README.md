# Local Music Import

Put one album per folder here, then run:

```bash
python scripts/import_music_library.py
```

Folders whose names start with `_` are ignored, so `_example` is safe to keep as a template.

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
