import { useEffect, useMemo, useState } from 'react';

const API_URL = (import.meta.env.VITE_ADMIN_API_URL || '/api/music').replace(/\/$/, '');
const STORAGE_KEY = 'beatquest-admin-token';

const emptyUploadForm = {
  title: '',
  artistName: '',
  albumTitle: '',
  genreName: '',
  year: new Date().getFullYear(),
  gradient: 0,
  trackNumber: 1,
  audioFile: null,
  coverFile: null,
};

function normalize(value) {
  return value.trim().toLowerCase();
}

function readErrorMessage(rawText) {
  if (!rawText) return '';
  try {
    const parsed = JSON.parse(rawText);
    return parsed.detail || rawText;
  } catch {
    return rawText;
  }
}

function matchByName(items, key, value) {
  const normalized = normalize(value);
  return items.find((item) => normalize(item[key]) === normalized) ?? null;
}

function StatCard({ label, value, accent }) {
  return (
    <div className="stat-card">
      <span className="stat-accent" style={{ background: accent }} />
      <span className="stat-label">{label}</span>
      <strong className="stat-value">{value}</strong>
    </div>
  );
}

function TrackCard({ track, onEdit, onDelete }) {
  return (
    <article className="track-card">
      <div className="track-cover-wrap">
        {track.coverUrl ? (
          <img className="track-cover" src={track.coverUrl} alt="" />
        ) : (
          <div className="track-cover fallback">{track.title.slice(0, 1)}</div>
        )}
      </div>
      <div className="track-copy">
        <div className="track-heading">
          <h3>{track.title}</h3>
          <span className="track-chip">{track.genre}</span>
        </div>
        <p>{track.artist} · {track.album} · {track.year}</p>
        <div className="track-meta">
          <span>{track.duration}</span>
          <span>{track.plays}</span>
          <span>#{track.trackNumber}</span>
        </div>
      </div>
      <div className="track-actions">
        <button className="ghost-btn" onClick={() => onEdit(track)}>Редактировать</button>
        <button className="danger-btn" onClick={() => onDelete(track)}>Удалить</button>
      </div>
    </article>
  );
}

function Field({ label, children, hint }) {
  return (
    <label className="field">
      <span className="field-label">{label}</span>
      {children}
      {hint ? <span className="field-hint">{hint}</span> : null}
    </label>
  );
}

function SelectionSummary({ artist, album, genre }) {
  return (
    <div className="selection-summary">
      <div className="helper-card">
        <span className="helper-label">Артист</span>
        {artist ? (
          <>
            <strong>{artist.name}</strong>
            <span>{artist.followersCount} подписчиков</span>
            <p>{artist.bio || 'Био не заполнено.'}</p>
          </>
        ) : (
          <>
            <strong>Новый артист</strong>
            <p>Будет создан автоматически, если имени пока нет в каталоге.</p>
          </>
        )}
      </div>
      <div className="helper-card">
        <span className="helper-label">Альбом</span>
        {album ? (
          <>
            <strong>{album.title}</strong>
            <span>{album.year} · {album.artistName}</span>
            <p>Если выберешь этот альбом, год и градиент подставятся автоматически.</p>
          </>
        ) : (
          <>
            <strong>Новый альбом</strong>
            <p>Можно просто ввести название — альбом создастся внутри выбранного артиста.</p>
          </>
        )}
      </div>
      <div className="helper-card">
        <span className="helper-label">Жанр</span>
        {genre ? (
          <>
            <strong>{genre.name}</strong>
            <p>Градиент каталога синхронизирован с выбранным жанром.</p>
          </>
        ) : (
          <>
            <strong>Новый жанр</strong>
            <p>Если такого жанра ещё нет, он тоже будет создан автоматически.</p>
          </>
        )}
      </div>
    </div>
  );
}

function CatalogField({
  label,
  value,
  onChange,
  listId,
  placeholder,
  hint,
  options,
}) {
  return (
    <Field label={label} hint={hint}>
      <input
        className="text-input"
        value={value}
        onChange={(event) => onChange(event.target.value)}
        list={listId}
        placeholder={placeholder}
        required
      />
      <datalist id={listId}>
        {options.map((option) => (
          <option key={option.value} value={option.value} label={option.label} />
        ))}
      </datalist>
    </Field>
  );
}

function buildTrackPayload(track) {
  return {
    title: track.title,
    artistName: track.artist,
    albumTitle: track.album,
    genreName: track.genre,
    year: track.year,
    gradient: track.gradient,
    trackNumber: track.trackNumber,
  };
}

async function apiRequest(path, token, options = {}) {
  const isForm = options.body instanceof FormData;
  const response = await fetch(`${API_URL}${path}`, {
    ...options,
    headers: {
      ...(isForm ? {} : { 'Content-Type': 'application/json' }),
      'X-Admin-Token': token,
      ...(options.headers || {}),
    },
  });

  if (!response.ok) {
    throw new Error(readErrorMessage(await response.text()) || `Request failed: ${response.status}`);
  }

  if (response.status === 204) {
    return null;
  }

  return response.json();
}

export default function App() {
  const [adminToken, setAdminToken] = useState(() => localStorage.getItem(STORAGE_KEY) ?? '');
  const [tokenDraft, setTokenDraft] = useState(() => localStorage.getItem(STORAGE_KEY) ?? '');
  const [tokenError, setTokenError] = useState('');
  const [isAuthenticating, setIsAuthenticating] = useState(false);

  const [overview, setOverview] = useState(null);
  const [tracks, setTracks] = useState([]);
  const [catalogOptions, setCatalogOptions] = useState({ genres: [], artists: [], albums: [] });
  const [search, setSearch] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [pageError, setPageError] = useState('');
  const [successMessage, setSuccessMessage] = useState('');

  const [uploadForm, setUploadForm] = useState(emptyUploadForm);
  const [isUploading, setIsUploading] = useState(false);
  const [editingTrack, setEditingTrack] = useState(null);
  const [editForm, setEditForm] = useState(null);
  const [isSavingTrack, setIsSavingTrack] = useState(false);

  const recentTracks = overview?.recentTracks ?? [];
  const catalogTitle = useMemo(
    () => (search.trim() ? `Каталог · найдено ${tracks.length}` : `Каталог · ${tracks.length} треков`),
    [search, tracks.length]
  );

  const selectedUploadArtist = useMemo(
    () => matchByName(catalogOptions.artists, 'name', uploadForm.artistName),
    [catalogOptions.artists, uploadForm.artistName]
  );
  const selectedUploadAlbum = useMemo(
    () => catalogOptions.albums.find((album) => normalize(album.title) === normalize(uploadForm.albumTitle)
      && (!selectedUploadArtist || album.artistId === selectedUploadArtist.id)) ?? null,
    [catalogOptions.albums, selectedUploadArtist, uploadForm.albumTitle]
  );
  const selectedUploadGenre = useMemo(
    () => matchByName(catalogOptions.genres, 'name', uploadForm.genreName),
    [catalogOptions.genres, uploadForm.genreName]
  );

  const selectedEditArtist = useMemo(
    () => matchByName(catalogOptions.artists, 'name', editForm?.artistName ?? ''),
    [catalogOptions.artists, editForm?.artistName]
  );
  const selectedEditAlbum = useMemo(
    () => catalogOptions.albums.find((album) => normalize(album.title) === normalize(editForm?.albumTitle ?? '')
      && (!selectedEditArtist || album.artistId === selectedEditArtist.id)) ?? null,
    [catalogOptions.albums, selectedEditArtist, editForm?.albumTitle]
  );
  const selectedEditGenre = useMemo(
    () => matchByName(catalogOptions.genres, 'name', editForm?.genreName ?? ''),
    [catalogOptions.genres, editForm?.genreName]
  );

  const artistOptions = useMemo(
    () => catalogOptions.artists.map((artist) => ({ value: artist.name, label: `${artist.name} · ${artist.followersCount} подписчиков` })),
    [catalogOptions.artists]
  );

  const uploadAlbumOptions = useMemo(() => {
    const albums = selectedUploadArtist
      ? catalogOptions.albums.filter((album) => album.artistId === selectedUploadArtist.id)
      : catalogOptions.albums;
    return albums.map((album) => ({ value: album.title, label: `${album.artistName} · ${album.year}` }));
  }, [catalogOptions.albums, selectedUploadArtist]);

  const editAlbumOptions = useMemo(() => {
    const albums = selectedEditArtist
      ? catalogOptions.albums.filter((album) => album.artistId === selectedEditArtist.id)
      : catalogOptions.albums;
    return albums.map((album) => ({ value: album.title, label: `${album.artistName} · ${album.year}` }));
  }, [catalogOptions.albums, selectedEditArtist]);

  const genreOptions = useMemo(
    () => catalogOptions.genres.map((genre) => ({ value: genre.name, label: `Градиент ${genre.gradient}` })),
    [catalogOptions.genres]
  );

  const loadOverview = async (token) => {
    const data = await apiRequest('/admin/overview', token);
    setOverview(data);
  };

  const loadTracks = async (token, query = '') => {
    const suffix = query.trim() ? `?q=${encodeURIComponent(query.trim())}&limit=120` : '?limit=120';
    const data = await apiRequest(`/admin/tracks${suffix}`, token);
    setTracks(data);
  };

  const loadOptions = async (token) => {
    const data = await apiRequest('/admin/options', token);
    setCatalogOptions(data);
  };

  const bootstrap = async (token) => {
    setIsLoading(true);
    setPageError('');
    try {
      await Promise.all([loadOverview(token), loadTracks(token, search), loadOptions(token)]);
    } catch (error) {
      setPageError(error.message || 'Не удалось загрузить админ-панель');
      throw error;
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    if (!adminToken) return;
    bootstrap(adminToken).catch(() => {});
  }, [adminToken]);

  useEffect(() => {
    if (!adminToken) return;
    const timeout = setTimeout(() => {
      loadTracks(adminToken, search).catch((error) => setPageError(error.message || 'Не удалось загрузить каталог'));
    }, 250);
    return () => clearTimeout(timeout);
  }, [adminToken, search]);

  useEffect(() => {
    if (!successMessage) return;
    const timeout = setTimeout(() => setSuccessMessage(''), 2800);
    return () => clearTimeout(timeout);
  }, [successMessage]);

  const refreshAdminData = async () => {
    await Promise.all([loadOverview(adminToken), loadTracks(adminToken, search), loadOptions(adminToken)]);
  };

  const handleTokenSubmit = async (event) => {
    event.preventDefault();
    setTokenError('');
    setIsAuthenticating(true);
    try {
      await apiRequest('/admin/overview', tokenDraft);
      localStorage.setItem(STORAGE_KEY, tokenDraft);
      setAdminToken(tokenDraft);
    } catch {
      setTokenError('Токен не подошёл. Проверь `MUSIC_ADMIN_TOKEN` и попробуй ещё раз.');
    } finally {
      setIsAuthenticating(false);
    }
  };

  const handleLogout = () => {
    localStorage.removeItem(STORAGE_KEY);
    setAdminToken('');
    setTokenDraft('');
    setOverview(null);
    setTracks([]);
    setEditingTrack(null);
  };

  const setUploadValue = (key, value) => {
    setUploadForm((prev) => ({ ...prev, [key]: value }));
  };

  const setEditValue = (key, value) => {
    setEditForm((prev) => ({ ...prev, [key]: value }));
  };

  const handleUploadArtistChange = (value) => {
    setUploadForm((prev) => ({ ...prev, artistName: value, albumTitle: '' }));
  };

  const handleUploadAlbumChange = (value) => {
    const album = catalogOptions.albums.find((item) => normalize(item.title) === normalize(value)
      && (!selectedUploadArtist || item.artistId === selectedUploadArtist.id));
    setUploadForm((prev) => ({
      ...prev,
      albumTitle: value,
      year: album?.year ?? prev.year,
      gradient: album?.gradient ?? prev.gradient,
    }));
  };

  const handleUploadGenreChange = (value) => {
    const genre = matchByName(catalogOptions.genres, 'name', value);
    setUploadForm((prev) => ({
      ...prev,
      genreName: value,
      gradient: genre?.gradient ?? prev.gradient,
    }));
  };

  const handleEditArtistChange = (value) => {
    setEditForm((prev) => ({ ...prev, artistName: value, albumTitle: '' }));
  };

  const handleEditAlbumChange = (value) => {
    const album = catalogOptions.albums.find((item) => normalize(item.title) === normalize(value)
      && (!selectedEditArtist || item.artistId === selectedEditArtist.id));
    setEditForm((prev) => ({
      ...prev,
      albumTitle: value,
      year: album?.year ?? prev.year,
      gradient: album?.gradient ?? prev.gradient,
    }));
  };

  const handleEditGenreChange = (value) => {
    const genre = matchByName(catalogOptions.genres, 'name', value);
    setEditForm((prev) => ({
      ...prev,
      genreName: value,
      gradient: genre?.gradient ?? prev.gradient,
    }));
  };

  const handleUpload = async (event) => {
    event.preventDefault();
    if (!uploadForm.audioFile) return;

    setIsUploading(true);
    setPageError('');

    const formData = new FormData();
    formData.append('title', uploadForm.title.trim());
    formData.append('artist_name', uploadForm.artistName.trim());
    formData.append('album_title', uploadForm.albumTitle.trim());
    formData.append('genre_name', uploadForm.genreName.trim());
    formData.append('year', String(uploadForm.year));
    formData.append('gradient', String(uploadForm.gradient));
    formData.append('track_number', String(uploadForm.trackNumber));
    formData.append('audio_file', uploadForm.audioFile);
    if (uploadForm.coverFile) {
      formData.append('cover_file', uploadForm.coverFile);
    }

    try {
      await apiRequest('/admin/upload-track', adminToken, {
        method: 'POST',
        body: formData,
      });
      setUploadForm(emptyUploadForm);
      await refreshAdminData();
      setSuccessMessage('Трек загружен и появился в каталоге.');
    } catch (error) {
      setPageError(error.message || 'Не удалось загрузить трек');
    } finally {
      setIsUploading(false);
    }
  };

  const handleEditStart = (track) => {
    setEditingTrack(track);
    setEditForm(buildTrackPayload(track));
  };

  const handleEditSave = async (event) => {
    event.preventDefault();
    if (!editingTrack || !editForm) return;
    setIsSavingTrack(true);
    setPageError('');
    try {
      await apiRequest(`/admin/tracks/${editingTrack.id}`, adminToken, {
        method: 'PATCH',
        body: JSON.stringify({
          ...editForm,
          title: editForm.title.trim(),
          artistName: editForm.artistName.trim(),
          albumTitle: editForm.albumTitle.trim(),
          genreName: editForm.genreName.trim(),
        }),
      });
      setEditingTrack(null);
      setEditForm(null);
      await refreshAdminData();
      setSuccessMessage('Метаданные трека обновлены.');
    } catch (error) {
      setPageError(error.message || 'Не удалось обновить трек');
    } finally {
      setIsSavingTrack(false);
    }
  };

  const handleDeleteTrack = async (track) => {
    if (!window.confirm(`Удалить трек «${track.title}»?`)) return;
    setPageError('');
    try {
      await apiRequest(`/admin/tracks/${track.id}`, adminToken, { method: 'DELETE' });
      await refreshAdminData();
      setSuccessMessage('Трек удалён из каталога.');
    } catch (error) {
      setPageError(error.message || 'Не удалось удалить трек');
    }
  };

  if (!adminToken) {
    return (
      <div className="login-shell">
        <div className="login-card">
          <span className="eyebrow">BeatQuest Admin</span>
          <h1>Контент-панель для музыкального каталога</h1>
          <p>
            Отдельный административный frontend для загрузки, обновления и ревизии треков.
            Логика остаётся в `music-service`, а админка работает через gateway.
          </p>
          <form className="token-form" onSubmit={handleTokenSubmit}>
            <Field label="Admin token" hint="По умолчанию берётся из `MUSIC_ADMIN_TOKEN` в `.env`.">
              <input
                className="text-input"
                type="password"
                value={tokenDraft}
                onChange={(event) => setTokenDraft(event.target.value)}
                placeholder="Введите admin token"
                autoFocus
              />
            </Field>
            {tokenError ? <div className="inline-error">{tokenError}</div> : null}
            <button className="primary-btn wide" disabled={!tokenDraft || isAuthenticating}>
              {isAuthenticating ? 'Проверяем доступ...' : 'Войти в админ-панель'}
            </button>
          </form>
        </div>
      </div>
    );
  }

  return (
    <div className="admin-shell">
      <header className="hero">
        <div className="hero-copy">
          <span className="eyebrow">BeatQuest Admin</span>
          <h1>Управляй каталогом так, как будто это уже живой продукт</h1>
          <p>
            Здесь админ работает с каталогом, а не “рисует статистику руками”.
            Артисты, альбомы и жанры подсказываются из реальных данных сервиса.
          </p>
        </div>
        <div className="hero-actions">
          <a className="ghost-btn link-btn" href="/" target="_blank" rel="noreferrer">Открыть пользовательский frontend</a>
          <button className="ghost-btn" onClick={handleLogout}>Выйти</button>
        </div>
      </header>

      {pageError ? <div className="banner error">{pageError}</div> : null}
      {successMessage ? <div className="banner success">{successMessage}</div> : null}

      <section className="stats-grid">
        <StatCard label="Треков в каталоге" value={overview?.trackCount ?? '—'} accent="linear-gradient(135deg, #ff7b54, #ffb86b)" />
        <StatCard label="Альбомов" value={overview?.albumCount ?? '—'} accent="linear-gradient(135deg, #ff6b6b, #feca57)" />
        <StatCard label="Артистов" value={overview?.artistCount ?? '—'} accent="linear-gradient(135deg, #1dd1a1, #48dbfb)" />
        <StatCard label="Жанров" value={overview?.genreCount ?? '—'} accent="linear-gradient(135deg, #5f27cd, #54a0ff)" />
      </section>

      <main className="content-grid">
        <section className="panel upload-panel">
          <div className="panel-heading">
            <div>
              <span className="panel-kicker">Новая поставка</span>
              <h2>Загрузить трек</h2>
            </div>
            <span className="panel-badge">Каталог подсказывает значения</span>
          </div>

          <form className="form-grid" onSubmit={handleUpload}>
            <Field label="Название трека" hint="Нельзя создать дубль трека у того же артиста.">
              <input className="text-input" value={uploadForm.title} onChange={(e) => setUploadValue('title', e.target.value)} required />
            </Field>
            <CatalogField
              label="Артист"
              value={uploadForm.artistName}
              onChange={handleUploadArtistChange}
              listId="artist-options"
              placeholder="Начни вводить имя артиста"
              hint="Можно выбрать существующего артиста или ввести нового."
              options={artistOptions}
            />
            <CatalogField
              label="Альбом"
              value={uploadForm.albumTitle}
              onChange={handleUploadAlbumChange}
              listId="upload-album-options"
              placeholder={selectedUploadArtist ? `Альбомы ${selectedUploadArtist.name}` : 'Начни вводить название альбома'}
              hint="Список подстраивается под выбранного артиста."
              options={uploadAlbumOptions}
            />
            <CatalogField
              label="Жанр"
              value={uploadForm.genreName}
              onChange={handleUploadGenreChange}
              listId="genre-options"
              placeholder="Например, Synthwave"
              hint="Есть поиск по существующим жанрам."
              options={genreOptions}
            />
            <Field label="Год альбома">
              <input className="text-input" type="number" value={uploadForm.year} onChange={(e) => setUploadValue('year', Number(e.target.value))} required />
            </Field>
            <Field label="Градиент">
              <input className="text-input" type="number" min="0" max="11" value={uploadForm.gradient} onChange={(e) => setUploadValue('gradient', Number(e.target.value))} />
            </Field>
            <Field label="Номер трека">
              <input className="text-input" type="number" min="1" value={uploadForm.trackNumber} onChange={(e) => setUploadValue('trackNumber', Number(e.target.value))} />
            </Field>
            <Field label="Аудиофайл" hint="Длительность определится автоматически.">
              <input className="file-input" type="file" accept="audio/*" onChange={(e) => setUploadValue('audioFile', e.target.files?.[0] ?? null)} required />
            </Field>
            <Field label="Обложка">
              <input className="file-input" type="file" accept="image/*" onChange={(e) => setUploadValue('coverFile', e.target.files?.[0] ?? null)} />
            </Field>

            <SelectionSummary artist={selectedUploadArtist} album={selectedUploadAlbum} genre={selectedUploadGenre} />

            <button className="primary-btn wide" disabled={isUploading || !uploadForm.audioFile}>
              {isUploading ? 'Загружаем трек...' : 'Опубликовать в каталог'}
            </button>
          </form>
        </section>

        <section className="panel side-panel">
          <div className="panel-heading compact">
            <div>
              <span className="panel-kicker">Сразу после входа</span>
              <h2>Последние добавления</h2>
            </div>
          </div>
          <div className="recent-list">
            {recentTracks.map((track) => (
              <button key={track.id} className="recent-item" onClick={() => handleEditStart(track)}>
                {track.coverUrl ? (
                  <img src={track.coverUrl} alt="" />
                ) : (
                  <div className="track-cover fallback">{track.title.slice(0, 1)}</div>
                )}
                <div>
                  <strong>{track.title}</strong>
                  <span>{track.artist} · {track.album}</span>
                </div>
              </button>
            ))}
            {!recentTracks.length && <p className="muted-copy">Пока пусто — после загрузки треки появятся здесь.</p>}
          </div>
        </section>

        <section className="panel catalog-panel">
          <div className="panel-heading compact">
            <div>
              <span className="panel-kicker">Контроль каталога</span>
              <h2>{catalogTitle}</h2>
            </div>
            <input
              className="search-input"
              placeholder="Поиск по треку, артисту, альбому, жанру..."
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />
          </div>

          <div className="catalog-list">
            {isLoading ? <p className="muted-copy">Подгружаем каталог...</p> : null}
            {!isLoading && tracks.map((track) => (
              <TrackCard key={track.id} track={track} onEdit={handleEditStart} onDelete={handleDeleteTrack} />
            ))}
            {!isLoading && !tracks.length ? <p className="muted-copy">По текущему фильтру ничего не найдено.</p> : null}
          </div>
        </section>
      </main>

      {editingTrack && editForm ? (
        <div className="modal-backdrop" onClick={() => setEditingTrack(null)}>
          <div className="modal-card" onClick={(event) => event.stopPropagation()}>
            <div className="panel-heading compact">
              <div>
                <span className="panel-kicker">Редактирование</span>
                <h2>{editingTrack.title}</h2>
              </div>
              <button className="ghost-btn" onClick={() => setEditingTrack(null)}>Закрыть</button>
            </div>

            <form className="form-grid" onSubmit={handleEditSave}>
              <Field label="Название трека" hint="Статистика прослушиваний и подписчиков больше не редактируется вручную.">
                <input className="text-input" value={editForm.title} onChange={(e) => setEditValue('title', e.target.value)} required />
              </Field>
              <CatalogField
                label="Артист"
                value={editForm.artistName}
                onChange={handleEditArtistChange}
                listId="artist-options-edit"
                placeholder="Выбери артиста"
                hint="Можно выбрать другого существующего артиста или создать нового."
                options={artistOptions}
              />
              <CatalogField
                label="Альбом"
                value={editForm.albumTitle}
                onChange={handleEditAlbumChange}
                listId="edit-album-options"
                placeholder="Выбери альбом"
                hint="Список фильтруется по выбранному артисту."
                options={editAlbumOptions}
              />
              <CatalogField
                label="Жанр"
                value={editForm.genreName}
                onChange={handleEditGenreChange}
                listId="genre-options-edit"
                placeholder="Выбери жанр"
                hint="Жанр можно выбрать из каталога или ввести новый."
                options={genreOptions}
              />
              <Field label="Год альбома">
                <input className="text-input" type="number" value={editForm.year} onChange={(e) => setEditValue('year', Number(e.target.value))} required />
              </Field>
              <Field label="Градиент">
                <input className="text-input" type="number" min="0" max="11" value={editForm.gradient} onChange={(e) => setEditValue('gradient', Number(e.target.value))} />
              </Field>
              <Field label="Номер трека">
                <input className="text-input" type="number" min="1" value={editForm.trackNumber} onChange={(e) => setEditValue('trackNumber', Number(e.target.value))} />
              </Field>

              <SelectionSummary artist={selectedEditArtist} album={selectedEditAlbum} genre={selectedEditGenre} />

              <button className="primary-btn wide" disabled={isSavingTrack}>
                {isSavingTrack ? 'Сохраняем изменения...' : 'Сохранить изменения'}
              </button>
            </form>
          </div>
        </div>
      ) : null}
    </div>
  );
}
