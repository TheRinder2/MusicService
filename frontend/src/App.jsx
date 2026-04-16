import { useState, useEffect, useCallback, useRef } from 'react';
import Sidebar from './components/Sidebar';
import Header from './components/Header';
import Player from './components/Player';
import HomeView from './components/views/HomeView';
import SearchView from './components/views/SearchView';
import LibraryView from './components/views/LibraryView';
import ProfileView from './components/views/ProfileView';
import PlaylistDetailView from './components/views/PlaylistDetailView';
import AlbumDetailView from './components/views/AlbumDetailView';
import ArtistDetailView from './components/views/ArtistDetailView';
import AllTracksView from './components/views/AllTracksView';
import CreatePlaylistModal from './components/modals/CreatePlaylistModal';
import EditPlaylistModal from './components/modals/EditPlaylistModal';
import AddTracksPanel from './components/modals/AddTracksPanel';
import QueuePanel from './components/QueuePanel';
import Toast from './components/Toast';
import { tracks, playlists as initialPlaylists } from './data/mockData';

export default function App() {
  // ── Тема ─────────────────────────────────────────────────────────────────
  const [theme, setTheme] = useState(() => localStorage.getItem('bq-theme') ?? 'dark');
  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem('bq-theme', theme);
  }, [theme]);
  const toggleTheme = () => setTheme(t => t === 'dark' ? 'light' : 'dark');

  // ── Навигационный стек ────────────────────────────────────────────────────
  const [navStack, setNavStack] = useState([{ view: 'home' }]);
  const currentNav = navStack[navStack.length - 1];
  const canGoBack  = navStack.length > 1;

  const switchMainView = (view) => { setNavStack([{ view }]); setSearchQuery(''); };
  const navigate = useCallback((view, data = null) => {
    setNavStack(prev => [...prev, { view, data }]);
  }, []);
  const goBack = () => setNavStack(prev => prev.length > 1 ? prev.slice(0, -1) : prev);

  // ── Поиск ─────────────────────────────────────────────────────────────────
  const [searchQuery, setSearchQuery] = useState('');
  const handleSearch = (q) => {
    setSearchQuery(q);
    if (q && currentNav.view !== 'search') setNavStack([{ view: 'search' }]);
  };

  // ── Плейлисты ─────────────────────────────────────────────────────────────
  const [userPlaylists, setUserPlaylists] = useState(() =>
    initialPlaylists.map(pl => ({
      ...pl,
      tracks: tracks.filter((_, i) => i % (pl.gradient + 2) === 0).slice(0, 8),
    }))
  );

  // Создание нового плейлиста
  const createPlaylist = (name, description, gradientIdx) => {
    const newPl = {
      id: 'pl-' + Date.now(),
      name, description,
      gradient: gradientIdx,
      trackCount: 0,
      tracks: [],
    };
    setUserPlaylists(prev => [...prev, newPl]);
    showToast('Плейлист «' + name + '» создан');
    setShowCreatePlaylist(false);
    navigate('playlist', newPl);
  };

  // Редактирование (название, описание, обложка)
  const updatePlaylist = (playlistId, updates) => {
    setUserPlaylists(prev => prev.map(pl =>
      pl.id === playlistId ? { ...pl, ...updates } : pl
    ));
    // Обновляем и данные в стеке навигации чтобы заголовок обновился
    setNavStack(prev => prev.map(item =>
      item.view === 'playlist' && item.data?.id === playlistId
        ? { ...item, data: { ...item.data, ...updates } }
        : item
    ));
    showToast('Плейлист обновлён');
    setEditingPlaylist(null);
  };

  // Добавление трека в плейлист
  const addTrackToPlaylist = (playlistId, track) => {
    setUserPlaylists(prev => prev.map(pl => {
      if (pl.id !== playlistId) return pl;
      if (pl.tracks.find(t => t.id === track.id)) return pl; // уже есть
      const newTracks = [...pl.tracks, track];
      return { ...pl, tracks: newTracks, trackCount: newTracks.length };
    }));
  };

  // Удаление трека из плейлиста
  const removeTrackFromPlaylist = (playlistId, trackId) => {
    setUserPlaylists(prev => prev.map(pl => {
      if (pl.id !== playlistId) return pl;
      const newTracks = pl.tracks.filter(t => t.id !== trackId);
      return { ...pl, tracks: newTracks, trackCount: newTracks.length };
    }));
  };

  // ── Подписки на артистов ──────────────────────────────────────────────────
  // ── Toast — объявляем первым, т.к. используется в коллбэках ниже ─────────
  // useRef-счётчик гарантирует уникальность ключей даже при мгновенных вызовах
  const toastCounter = useRef(0);
  const [toasts, setToasts] = useState([]);

  // useCallback — стабильная ссылка на функцию, зависимостей нет (только ref)
  const showToast = useCallback((message, type = 'success') => {
    const id = ++toastCounter.current;
    setToasts(prev => [...prev, { id, message, type }]);
    setTimeout(() => setToasts(prev => prev.filter(t => t.id !== id)), 3000);
  }, []);

  // ── Модалки ───────────────────────────────────────────────────────────────
  const [showCreatePlaylist, setShowCreatePlaylist] = useState(false);
  const [editingPlaylist, setEditingPlaylist] = useState(null);
  const [addingTracksToPlaylist, setAddingTracksToPlaylist] = useState(null);
  const [showQueue, setShowQueue] = useState(false);

  // ── Подписки на артистов ──────────────────────────────────────────────────
  const [followedArtists, setFollowedArtists] = useState(new Set(['ar1', 'ar3']));

  const toggleFollowArtist = useCallback((artistId) => {
    setFollowedArtists(prev => {
      const next = new Set(prev);
      if (next.has(artistId)) {
        next.delete(artistId);
        showToast('Подписка отменена', 'info');
      } else {
        next.add(artistId);
        showToast('Вы подписались на исполнителя');
      }
      return next;
    });
  }, [showToast]);

  // ── Плеер ─────────────────────────────────────────────────────────────────
  const [queue, setQueue]           = useState(tracks.slice(0, 15));
  const [queueIndex, setQueueIndex] = useState(0);
  const [currentTrack, setCurrentTrack] = useState(tracks[0]);
  const [isPlaying, setIsPlaying]   = useState(false);
  const [progress, setProgress]     = useState(0);
  const [volume, setVolume]         = useState(70);
  const [isShuffle, setIsShuffle]   = useState(false);
  const [repeatMode, setRepeatMode] = useState('off');

  const [likedTracks, setLikedTracks] = useState(new Set([1, 3, 6, 12]));
  const toggleLike = useCallback((trackId) => {
    setLikedTracks(prev => {
      const next = new Set(prev);
      if (next.has(trackId)) { next.delete(trackId); showToast('Убрано из избранного', 'info'); }
      else { next.add(trackId); showToast('Добавлено в избранное'); }
      return next;
    });
  }, [showToast]);

  const playTrack = (track, newQueue = null) => {
    if (currentTrack?.id === track.id) { setIsPlaying(p => !p); return; }
    if (newQueue) { setQueue(newQueue); setQueueIndex(newQueue.findIndex(t => t.id === track.id)); }
    setCurrentTrack(track); setIsPlaying(true); setProgress(0);
  };

  const playPrev = () => {
    if (progress > 3) { setProgress(0); return; }
    const idx = isShuffle ? Math.floor(Math.random() * queue.length) : (queueIndex - 1 + queue.length) % queue.length;
    setQueueIndex(idx); setCurrentTrack(queue[idx]); setProgress(0);
  };
  const playNext = () => {
    const idx = isShuffle ? Math.floor(Math.random() * queue.length) : (queueIndex + 1) % queue.length;
    setQueueIndex(idx); setCurrentTrack(queue[idx]); setProgress(0);
  };
  const toggleRepeat = () => setRepeatMode(m => m === 'off' ? 'all' : m === 'all' ? 'one' : 'off');

  const mainView = navStack[0]?.view ?? 'home';

  // Общие пропсы — передаются во все view
  const sharedProps = {
    currentTrack, isPlaying,
    onPlay: playTrack,
    likedTracks, onToggleLike: toggleLike,
    onNavigate: navigate,
  };

  // Актуальный плейлист из стейта (не из navStack.data, который устаревает при добавлении треков)
  const activePlaylist = currentNav.view === 'playlist'
    ? userPlaylists.find(p => p.id === currentNav.data?.id) ?? currentNav.data
    : null;

  return (
    <div className="app-layout">
      <Sidebar
        activeView={mainView}
        onViewChange={switchMainView}
        playlists={userPlaylists}
        onOpenPlaylist={(pl) => navigate('playlist', pl)}
        onCreatePlaylist={() => setShowCreatePlaylist(true)}
        currentTrack={currentTrack}
      />

      <div className={`main-area${showQueue ? ' queue-open' : ''}`}>
        <Header
          theme={theme}
          onToggleTheme={toggleTheme}
          activeView={currentNav.view}
          navData={currentNav.data}
          onSearch={handleSearch}
          canGoBack={canGoBack}
          onGoBack={goBack}
          onOpenProfile={() => navigate('profile')}
        />

        <main className="content-area">
          {currentNav.view === 'home' && <HomeView {...sharedProps} />}

          {currentNav.view === 'search' && <SearchView {...sharedProps} query={searchQuery} />}

          {currentNav.view === 'library' && (
            <LibraryView
              {...sharedProps}
              playlists={userPlaylists}
              onOpenPlaylist={(pl) => navigate('playlist', pl)}
              onCreatePlaylist={() => setShowCreatePlaylist(true)}
            />
          )}

          {currentNav.view === 'profile' && (
            <ProfileView
              {...sharedProps}
              playlists={userPlaylists}
              followedArtists={followedArtists}
              onToggleFollow={toggleFollowArtist}
            />
          )}

          {currentNav.view === 'playlist' && (
            <PlaylistDetailView
              {...sharedProps}
              playlist={activePlaylist}
              onRemoveTrack={removeTrackFromPlaylist}
              onEditPlaylist={(pl) => setEditingPlaylist(pl)}
              onAddTracks={(pl) => setAddingTracksToPlaylist(pl)}
            />
          )}

          {currentNav.view === 'album' && (
            <AlbumDetailView {...sharedProps} album={currentNav.data} />
          )}

          {currentNav.view === 'artist' && (
            <ArtistDetailView
              {...sharedProps}
              artist={currentNav.data}
              followedArtists={followedArtists}
              onToggleFollow={toggleFollowArtist}
            />
          )}

          {currentNav.view === 'allTracks' && (
            <AllTracksView {...sharedProps} filter={currentNav.data} />
          )}
        </main>
      </div>

      {/* ── Панель очереди ── */}
      <QueuePanel
        open={showQueue}
        queue={queue}
        currentTrack={currentTrack}
        onClose={() => setShowQueue(false)}
        onPlay={playTrack}
      />

      {/* ── Плеер ── */}
      <Player
        track={currentTrack} isPlaying={isPlaying}
        onTogglePlay={() => setIsPlaying(p => !p)}
        onPrev={playPrev} onNext={playNext}
        volume={volume} onVolumeChange={setVolume}
        progress={progress} onProgressChange={setProgress}
        isShuffle={isShuffle} onToggleShuffle={() => setIsShuffle(p => !p)}
        repeatMode={repeatMode} onToggleRepeat={toggleRepeat}
        isLiked={likedTracks.has(currentTrack?.id)}
        onToggleLike={() => toggleLike(currentTrack?.id)}
        onToggleQueue={() => setShowQueue(p => !p)}
        queueOpen={showQueue}
      />

      {/* ── Модалка создания плейлиста ── */}
      {showCreatePlaylist && (
        <CreatePlaylistModal
          onClose={() => setShowCreatePlaylist(false)}
          onCreate={createPlaylist}
        />
      )}

      {/* ── Модалка редактирования плейлиста ── */}
      {editingPlaylist && (
        <EditPlaylistModal
          playlist={editingPlaylist}
          onClose={() => setEditingPlaylist(null)}
          onSave={(updates) => updatePlaylist(editingPlaylist.id, updates)}
        />
      )}

      {/* ── Панель добавления треков ── */}
      {addingTracksToPlaylist && (
        <AddTracksPanel
          playlist={userPlaylists.find(p => p.id === addingTracksToPlaylist.id) ?? addingTracksToPlaylist}
          onClose={() => setAddingTracksToPlaylist(null)}
          onAdd={(track) => addTrackToPlaylist(addingTracksToPlaylist.id, track)}
        />
      )}

      {/* ── Тосты ── */}
      <div className="toast-container">
        {toasts.map(t => <Toast key={t.id} message={t.message} type={t.type} />)}
      </div>
    </div>
  );
}