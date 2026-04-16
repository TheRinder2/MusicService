import { useState } from 'react';
import AlbumArt from '../AlbumArt';
import TrackRow from '../TrackRow';
import { HeartIcon, NoteIcon, SparkleIcon, ClockIcon, GridIcon, ListIcon, CheckIcon } from '../Icons';
import { tracks, artists as allArtists } from '../../data/mockData';

const STATS_DEF = [
  { label: 'Треков прослушано', value: '1 248', icon: NoteIcon },
  { label: 'Часов музыки',      value: '312',   icon: ClockIcon },
  { label: 'Любимых треков',    value: null,     icon: HeartIcon },
  { label: 'Плейлистов',        value: null,     icon: SparkleIcon },
];

const RECENT = [
  { label: 'Neon Cascade',    sub: 'Neon Reverie',   gradient: 0 },
  { label: 'Velvet Dark',     sub: 'Velvet Noise',   gradient: 5 },
  { label: 'Lunar Phase',     sub: 'Midnight Bloom', gradient: 3 },
  { label: 'Focus Mode',      sub: 'Плейлист',       gradient: 1 },
  { label: 'Deep Current',    sub: 'Deep Current',   gradient: 7 },
];

export default function ProfileView({
  currentTrack, isPlaying, onPlay, likedTracks, onToggleLike,
  playlists, onNavigate, followedArtists, onToggleFollow,
}) {
  const [viewMode, setViewMode] = useState('grid');
  const likedList = tracks.filter(t => likedTracks.has(t.id));

  // Артисты, на которых подписан пользователь
  const followedList = allArtists.filter(a => followedArtists?.has(a.id));

  const stats = STATS_DEF.map(s => ({
    ...s,
    value: s.value ?? (
      s.label === 'Любимых треков' ? String(likedList.length)
      : String(playlists.length)
    ),
  }));

  return (
    <div className="profile-view">
      {/* ── Hero ── */}
      <div className="profile-hero">
        <div className="profile-avatar-wrap">
          <div className="profile-avatar">
            <span className="profile-avatar-letter">U</span>
          </div>
          <div className="profile-avatar-badge">
            <SparkleIcon size={14} />
          </div>
        </div>
        <div className="profile-hero-info">
          <span className="profile-badge">Слушатель</span>
          <h1 className="profile-name">User</h1>
          <p className="profile-username">@user · Присоединился в 2024</p>
          <div className="profile-hero-stats">
            <span><b>{likedList.length}</b> любимых</span>
            <span className="profile-stat-sep">·</span>
            <span><b>{playlists.length}</b> плейлистов</span>
            <span className="profile-stat-sep">·</span>
            <span><b>{followedList.length}</b> подписок</span>
            <span className="profile-stat-sep">·</span>
            <span><b>1 248</b> прослушиваний</span>
          </div>
        </div>
      </div>

      {/* ── Статистика ── */}
      <section className="home-section">
        <h3 className="section-title">Статистика</h3>
        <div className="stats-grid">
          {stats.map(({ label, value, icon: Icon }) => (
            <div key={label} className="stat-card">
              <div className="stat-icon">
                <Icon size={20} style={{ color: 'var(--accent)' }} />
              </div>
              <span className="stat-value">{value}</span>
              <span className="stat-label">{label}</span>
            </div>
          ))}
        </div>
      </section>

      {/* ── Подписки на артистов ── */}
      <section className="home-section">
        <h3 className="section-title">Подписки</h3>
        {followedList.length === 0 ? (
          <div className="empty-state" style={{ padding: '32px 0' }}>
            <SparkleIcon size={40} style={{ color: 'var(--text-muted)', marginBottom: 12 }} />
            <p>Вы пока ни на кого не подписаны</p>
            <p style={{ fontSize: 13, color: 'var(--text-muted)', marginTop: 6 }}>
              Найдите артиста и нажмите «Подписаться»
            </p>
          </div>
        ) : (
          <div className="cards-scroll">
            {followedList.map(artist => (
              <div
                key={artist.id}
                className="artist-card"
                style={{ cursor: 'pointer', position: 'relative' }}
              >
                <div
                  onClick={() => onNavigate('artist', artist)}
                  style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 10, width: '100%' }}
                >
                  <div style={{ position: 'relative' }}>
                    <AlbumArt gradientIndex={artist.gradient} size="xl" rounded />
                    {/* Значок «подписан» */}
                    <div className="followed-check-badge">
                      <CheckIcon size={12} />
                    </div>
                  </div>
                  <span className="album-card-title">{artist.name}</span>
                  <span className="album-card-artist">{artist.followers} слушателей</span>
                </div>
                {/* Кнопка отписки */}
                <button
                  className="unfollow-btn"
                  onClick={() => onToggleFollow?.(artist.id)}
                  title="Отписаться"
                >
                  Отписаться
                </button>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* ── Недавняя активность ── */}
      <section className="home-section">
        <h3 className="section-title">Недавняя активность</h3>
        <div className="activity-list">
          {RECENT.map((item, i) => (
            <div key={i} className="activity-item">
              <AlbumArt gradientIndex={item.gradient} size="sm" />
              <div className="activity-info">
                <span className="activity-title">{item.label}</span>
                <span className="activity-sub">{item.sub}</span>
              </div>
              <span className="activity-time">{i === 0 ? 'Только что' : `${i + 1}ч назад`}</span>
            </div>
          ))}
        </div>
      </section>

      {/* ── Мои плейлисты ── */}
      <section className="home-section">
        <h3 className="section-title">Мои плейлисты</h3>
        <div className="cards-scroll">
          {playlists.map(pl => (
            <div
              key={pl.id}
              className="album-card"
              onClick={() => onNavigate('playlist', pl)}
              style={{ cursor: 'pointer' }}
            >
              <div className="album-card-art">
                <AlbumArt gradientIndex={pl.gradient} size="2xl" />
              </div>
              <span className="album-card-title">{pl.name}</span>
              <span className="album-card-artist">{pl.tracks?.length ?? pl.trackCount} треков</span>
            </div>
          ))}
        </div>
      </section>

      {/* ── Любимые треки ── */}
      <section className="home-section">
        <div className="section-header">
          <h3 className="section-title">
            <HeartIcon filled size={20} style={{ color: 'var(--accent)', verticalAlign: 'middle', marginRight: 8 }} />
            Любимые треки
          </h3>
          <div className="view-toggle">
            <button
              className={`icon-btn ${viewMode === 'grid' ? 'active' : ''}`}
              onClick={() => setViewMode('grid')}
              title="Сетка"
            >
              <GridIcon size={18} />
            </button>
            <button
              className={`icon-btn ${viewMode === 'list' ? 'active' : ''}`}
              onClick={() => setViewMode('list')}
              title="Список"
            >
              <ListIcon size={18} />
            </button>
          </div>
        </div>

        {likedList.length === 0 ? (
          <div className="empty-state">
            <HeartIcon size={48} style={{ color: 'var(--text-muted)', marginBottom: 16 }} />
            <p>Нажмите ♥ рядом с любым треком</p>
          </div>
        ) : viewMode === 'list' ? (
          <>
            <div className="track-table-header">
              <span>#</span><span>Название</span><span>Альбом</span>
              <span>Прослушиваний</span><span style={{ textAlign: 'right' }}>Длина</span>
            </div>
            <div className="track-table">
              {likedList.map((track, i) => (
                <TrackRow
                  key={track.id}
                  track={track}
                  index={i}
                  isActive={currentTrack?.id === track.id}
                  isPlaying={isPlaying}
                  onPlay={onPlay}
                  isLiked
                  onToggleLike={onToggleLike}
                />
              ))}
            </div>
          </>
        ) : (
          <div className="liked-grid">
            {likedList.map(track => (
              <div
                key={track.id}
                className={`liked-card ${currentTrack?.id === track.id ? 'active' : ''}`}
                onDoubleClick={() => onPlay(track)}
              >
                <AlbumArt
                  gradientIndex={track.gradient}
                  size="lg"
                  playing={currentTrack?.id === track.id && isPlaying}
                />
                <div className="liked-card-info">
                  <span className={`liked-card-title ${currentTrack?.id === track.id ? 'accent-text' : ''}`}>
                    {track.title}
                  </span>
                  <span className="liked-card-artist">{track.artist}</span>
                </div>
                <button
                  className="icon-btn liked"
                  onClick={() => onToggleLike(track.id)}
                  title="Убрать из любимых"
                >
                  <HeartIcon filled size={16} />
                </button>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
