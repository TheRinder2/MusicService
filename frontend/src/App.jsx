import { useState, useEffect, useCallback } from 'react';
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

  const removeTrackFromPlaylist = (playlistId, trackId) => {
    setUserPlaylists(prev => prev.map(pl => {
      if (pl.id !== playlistId) return pl;
      const newTracks = pl.tracks.filter(t => t.id !== trackId);
      return { ...pl, tracks: newTracks, trackCount: newTracks.length };
    }));
  };

  // ── Модалка / очередь ─────────────────────────────────────────────────────
  const [showCreatePlaylist, setShowCreatePlaylist] = useState(false);
  const [showQueue, setShowQueue] = useState(false);

  // ── Toast ─────────────────────────────────────────────────────────────────
  const [toasts, setToasts] = useState([]);
  const showToast = (message, type = 'success') => {
    const id = Date.now();
    setToasts(prev => [...prev, { id, message, type }]);
    setTimeout(() => setToasts(prev => prev.filter(t => t.id !== id)), 3000);
  };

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
  const toggleLike = (trackId) => {
    setLikedTracks(prev => {
      const next = new Set(prev);
      if (next.has(trackId)) { next.delete(trackId); showToast('Убрано из избранного', 'info'); }
      else { next.add(trackId); showToast('Добавлено в избранное'); }
      return next;
    });
  };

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
  const sharedProps = { currentTrack, isPlaying, onPlay: playTrack, likedTracks, onToggleLike: toggleLike, onNavigate: navigate };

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
          {currentNav.view === 'home'      && <HomeView {...sharedProps} />}
          {currentNav.view === 'search'    && <SearchView {...sharedProps} query={searchQuery} />}
          {currentNav.view === 'library'   && <LibraryView {...sharedProps} playlists={userPlaylists} onOpenPlaylist={(pl) => navigate('playlist', pl)} onCreatePlaylist={() => setShowCreatePlaylist(true)} />}
          {currentNav.view === 'profile'   && <ProfileView {...sharedProps} playlists={userPlaylists} />}
          {currentNav.view === 'playlist'  && <PlaylistDetailView {...sharedProps} playlist={currentNav.data} onRemoveTrack={removeTrackFromPlaylist} />}
          {currentNav.view === 'album'     && <AlbumDetailView {...sharedProps} album={currentNav.data} />}
          {currentNav.view === 'artist'    && <ArtistDetailView {...sharedProps} artist={currentNav.data} />}
          {currentNav.view === 'allTracks' && <AllTracksView {...sharedProps} filter={currentNav.data} />}
        </main>
      </div>

      <QueuePanel open={showQueue} queue={queue} currentTrack={currentTrack} onClose={() => setShowQueue(false)} onPlay={playTrack} />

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

      {showCreatePlaylist && (
        <CreatePlaylistModal onClose={() => setShowCreatePlaylist(false)} onCreate={createPlaylist} />
      )}

      <div className="toast-container">
        {toasts.map(t => <Toast key={t.id} message={t.message} type={t.type} />)}
      </div>
    </div>
  );
}
