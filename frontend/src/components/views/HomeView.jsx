import AlbumArt from '../AlbumArt';
import TrackRow from '../TrackRow';
import { PlayIcon, ChevronRightIcon } from '../Icons';
import { tracks, recentlyPlayed, genres, albums, playlists } from '../../data/mockData';

// Определяем приветствие по времени суток
function getGreeting() {
  const h = new Date().getHours();
  if (h < 6)  return 'Доброй ночи';
  if (h < 12) return 'Доброе утро';
  if (h < 18) return 'Добрый день';
  return 'Добрый вечер';
}

// Карточка для «Недавно прослушанного»
function RecentCard({ item, onPlay }) {
  const { type, data } = item;
  const label = type === 'track' ? data.artist : type === 'album' ? data.artist : 'Плейлист';

  return (
    <div className="recent-card" onDoubleClick={() => type === 'track' && onPlay(data)}>
      <AlbumArt gradientIndex={data.gradient} size="lg" />
      <div className="recent-card-info">
        <span className="recent-card-title">{type === 'album' ? data.title : data.name ?? data.title}</span>
        <span className="recent-card-sub">{label}</span>
      </div>
    </div>
  );
}

// Горизонтальная карточка «быстрый доступ» (2 колонки × 3 строки)
function QuickCard({ item, onPlay }) {
  const { type, data } = item;
  const title = type === 'album' ? data.title : data.name ?? data.title;

  return (
    <div className="quick-card" onDoubleClick={() => type === 'track' && onPlay(data)}>
      <AlbumArt gradientIndex={data.gradient} size={52} style={{ borderRadius: 8 }} />
      <span className="quick-card-title">{title}</span>
    </div>
  );
}

// Карточка жанра
function GenreCard({ genre }) {
  return (
    <div className="genre-card" style={{ background: `var(--gradient-${genre.gradient})` }}>
      <div className="genre-card-bg" style={{
        background: `linear-gradient(135deg, transparent, rgba(0,0,0,0.3))`,
        position: 'absolute', inset: 0, borderRadius: 'inherit',
      }} />
      <span className="genre-card-name">{genre.name}</span>
      <AlbumArt
        gradientIndex={genre.gradient}
        size={60}
        style={{
          position: 'absolute', bottom: -8, right: -8,
          transform: 'rotate(15deg)',
          boxShadow: '0 8px 24px rgba(0,0,0,0.4)',
          opacity: 0.85,
        }}
      />
    </div>
  );
}

// Карточка альбома
function AlbumCard({ album, onPlay }) {
  const albumTracks = tracks.filter(t => t.album === album.title);
  return (
    <div className="album-card">
      <div className="album-card-art">
        <AlbumArt gradientIndex={album.gradient} size="2xl" />
        <button
          className="album-play-btn"
          onClick={() => albumTracks[0] && onPlay(albumTracks[0])}
        >
          <PlayIcon size={22} style={{ color: '#fff' }} />
        </button>
      </div>
      <span className="album-card-title">{album.title}</span>
      <span className="album-card-artist">{album.artist} · {album.year}</span>
    </div>
  );
}

export default function HomeView({ currentTrack, isPlaying, onPlay, likedTracks, onToggleLike }) {
  const topTracks = tracks.slice(0, 8);
  const featuredAlbums = albums.slice(0, 5);

  return (
    <div className="home-view">
      {/* Hero-секция с приветствием */}
      <section className="hero-section">
        <h1 className="greeting">{getGreeting()}</h1>
        <p className="greeting-sub">Ваша персональная подборка готова</p>
      </section>

      {/* Быстрый доступ (сетка 2×3) */}
      <section className="home-section">
        <h3 className="section-title">Быстрый доступ</h3>
        <div className="quick-grid">
          {recentlyPlayed.slice(0, 6).map((item, i) => (
            <QuickCard key={i} item={item} onPlay={onPlay} />
          ))}
        </div>
      </section>

      {/* Недавно прослушанное */}
      <section className="home-section">
        <div className="section-header">
          <h3 className="section-title">Недавно прослушанное</h3>
          <button className="see-all-btn">Все <ChevronRightIcon size={16} /></button>
        </div>
        <div className="cards-scroll">
          {recentlyPlayed.map((item, i) => (
            <RecentCard key={i} item={item} onPlay={onPlay} />
          ))}
        </div>
      </section>

      {/* Популярные треки */}
      <section className="home-section">
        <div className="section-header">
          <h3 className="section-title">Популярные треки</h3>
          <button className="see-all-btn">Все <ChevronRightIcon size={16} /></button>
        </div>

        {/* Заголовок таблицы */}
        <div className="track-table-header">
          <span>#</span>
          <span>Название</span>
          <span>Альбом</span>
          <span>Прослушиваний</span>
          <span style={{ textAlign: 'right' }}>Длина</span>
        </div>
        <div className="track-table">
          {topTracks.map((track, i) => (
            <TrackRow
              key={track.id}
              track={track}
              index={i}
              isActive={currentTrack?.id === track.id}
              isPlaying={isPlaying}
              onPlay={onPlay}
              isLiked={likedTracks.has(track.id)}
              onToggleLike={onToggleLike}
            />
          ))}
        </div>
      </section>

      {/* Новые альбомы */}
      <section className="home-section">
        <div className="section-header">
          <h3 className="section-title">Новые альбомы</h3>
          <button className="see-all-btn">Все <ChevronRightIcon size={16} /></button>
        </div>
        <div className="cards-scroll">
          {featuredAlbums.map(album => (
            <AlbumCard key={album.id} album={album} onPlay={onPlay} />
          ))}
        </div>
      </section>

      {/* Жанры */}
      <section className="home-section">
        <h3 className="section-title">Обзор по жанрам</h3>
        <div className="genres-grid">
          {genres.map(genre => (
            <GenreCard key={genre.id} genre={genre} />
          ))}
        </div>
      </section>
    </div>
  );
}
