# Recommendation Dataset Strategy

BeatQuest recommendations must operate on the internal catalog, because every recommended track should be playable through `/media`. External datasets are useful for methodology, experiments, and diploma explanation, but they should not become the runtime source of track IDs.

## Runtime Data

The recommendation service uses HTTP data from existing services:

- `music-service`: tracks, artists, albums, genres, duration, plays, gradient, media URLs
- `user-service`: likes, listening history, followed artists, playlists
- MinIO: playable audio and covers, later optional offline audio feature extraction

The MVP model is a hybrid `scikit-learn` recommender:

- item feature matrix from genre, artist, album, duration, popularity, gradient, and an energy proxy
- user profile vector from likes, history, playlists, and follows
- cosine nearest-neighbor scoring
- mode-specific Wave scoring
- diversity reranking so one artist does not fill the whole queue

## External Dataset Options

- Last.fm 360K: good for user-artist-play collaborative filtering experiments
  https://zenodo.org/records/6090214
- FMA: Creative Commons music with genre metadata; best practical source for a playable legal demo catalog
  https://github.com/mdeff/fma
- Spotify Million Playlist Dataset: useful for playlist-continuation methodology
  https://engineering.atspotify.com/2018/05/30/introducing-the-million-playlist-dataset-and-recsys-challenge-2018/
- Million Song Dataset: metadata and audio-feature research baseline
  https://millionsongdataset.com/

## Practical Demo Plan

1. Prepare 40-80 legal demo tracks locally outside git.
2. Organize one album per folder with `album.json`, cover, audio files, and optional track covers.
3. Import with `scripts/import_music_library.py`.
4. Generate user signals during the demo by liking tracks, listening to tracks, following artists, and creating playlists.
5. Run Wave modes and show that queues differ while still using playable BeatQuest tracks.

The second stage can add an offline maintenance script that reads audio from MinIO and extracts lightweight audio features such as duration, loudness proxy, and spectral/energy proxy. This should remain optional until dependency weight is evaluated.
