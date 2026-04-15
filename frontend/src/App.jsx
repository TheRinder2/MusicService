import { useState, useEffect } from 'react';
import Sidebar from './components/Sidebar';
import Header from './components/Header';
import Player from './components/Player';
import HomeView from './components/views/HomeView';
import SearchView from './components/views/SearchView';
import LibraryView from './components/views/LibraryView';
import { tracks } from './data/mockData';

export default function App() {
  // ── Тема ─────────────────────────────────────────────────────────────────
  // Читаем сохранённую тему из localStorage, по умолчанию — тёмная
  const [theme, setTheme] = useState(() => localStorage.getItem('bq-theme') ?? 'dark');

  // При смене темы обновляем data-theme на <html> и сохраняем в localStorage
  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem('bq-theme', theme);
  }, [theme]);

  const toggleTheme = () => setTheme(t => t === 'dark' ? 'light' : 'dark');

  // ── Навигация ─────────────────────────────────────────────────────────────
  const [activeView, setActiveView] = useState('home');
  const [searchQuery, setSearchQuery] = useState('');

  // ── Плеер: текущий трек ───────────────────────────────────────────────────
  const [currentTrack, setCurrentTrack] = useState(tracks[0]);
  const [isPlaying, setIsPlaying]       = useState(false);
  const [progress, setProgress]         = useState(0);
  const [volume, setVolume]             = useState(70);
  const [isShuffle, setIsShuffle]       = useState(false);
  const [repeatMode, setRepeatMode]     = useState('off'); // 'off' | 'all' | 'one'

  // ── Любимые треки ─────────────────────────────────────────────────────────
  // Заранее добавим несколько треков для наглядности
  const [likedTracks, setLikedTracks] = useState(new Set([1, 3, 6, 12]));

  const toggleLike = (trackId) => {
    setLikedTracks(prev => {
      const next = new Set(prev);
      next.has(trackId) ? next.delete(trackId) : next.add(trackId);
      return next;
    });
  };

  // ── Управление треками ────────────────────────────────────────────────────
  const playTrack = (track) => {
    if (currentTrack?.id === track.id) {
      // Тот же трек — toggle play/pause
      setIsPlaying(p => !p);
    } else {
      setCurrentTrack(track);
      setIsPlaying(true);
      setProgress(0);
    }
  };

  const playPrev = () => {
    const idx = tracks.findIndex(t => t.id === currentTrack?.id);
    const prevIdx = isShuffle
      ? Math.floor(Math.random() * tracks.length)
      : (idx - 1 + tracks.length) % tracks.length;
    setCurrentTrack(tracks[prevIdx]);
    setProgress(0);
  };

  const playNext = () => {
    const idx = tracks.findIndex(t => t.id === currentTrack?.id);
    const nextIdx = isShuffle
      ? Math.floor(Math.random() * tracks.length)
      : (idx + 1) % tracks.length;
    setCurrentTrack(tracks[nextIdx]);
    setProgress(0);
  };

  const toggleRepeat = () => {
    setRepeatMode(m => m === 'off' ? 'all' : m === 'all' ? 'one' : 'off');
  };

  return (
    // data-theme прокидывается на html, но дублируем и здесь для надёжности
    <div className="app-layout">
      {/* Sidebar — фиксированная левая колонка */}
      <Sidebar
        activeView={activeView}
        onViewChange={setActiveView}
        currentTrack={currentTrack}
      />

      {/* Основная область: header + скроллируемый контент */}
      <div className="main-area">
        <Header
          theme={theme}
          onToggleTheme={toggleTheme}
          activeView={activeView}
          onViewChange={setActiveView}
          onSearch={setSearchQuery}
        />

        {/* Скроллируемая область контента */}
        <main className="content-area">
          {activeView === 'home' && (
            <HomeView
              currentTrack={currentTrack}
              isPlaying={isPlaying}
              onPlay={playTrack}
              likedTracks={likedTracks}
              onToggleLike={toggleLike}
            />
          )}
          {activeView === 'search' && (
            <SearchView
              query={searchQuery}
              currentTrack={currentTrack}
              isPlaying={isPlaying}
              onPlay={playTrack}
              likedTracks={likedTracks}
              onToggleLike={toggleLike}
            />
          )}
          {activeView === 'library' && (
            <LibraryView
              likedTracks={likedTracks}
              onPlay={playTrack}
              currentTrack={currentTrack}
              isPlaying={isPlaying}
            />
          )}
        </main>
      </div>

      {/* Player — фиксированная нижняя панель */}
      <Player
        track={currentTrack}
        isPlaying={isPlaying}
        onTogglePlay={() => setIsPlaying(p => !p)}
        onPrev={playPrev}
        onNext={playNext}
        volume={volume}
        onVolumeChange={setVolume}
        progress={progress}
        onProgressChange={setProgress}
        isShuffle={isShuffle}
        onToggleShuffle={() => setIsShuffle(p => !p)}
        repeatMode={repeatMode}
        onToggleRepeat={toggleRepeat}
        isLiked={likedTracks.has(currentTrack?.id)}
        onToggleLike={() => toggleLike(currentTrack?.id)}
      />
    </div>
  );
}
