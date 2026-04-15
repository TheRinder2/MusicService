import { useState, useEffect, useRef } from 'react';
import AlbumArt from './AlbumArt';
import {
  PlayIcon, PauseIcon, SkipPrevIcon, SkipNextIcon,
  ShuffleIcon, RepeatIcon, RepeatOneIcon,
  VolumeIcon, VolumeMuteIcon, HeartIcon, QueueIcon,
} from './Icons';

// Форматируем секунды в mm:ss
function formatTime(sec) {
  const m = Math.floor(sec / 60);
  const s = Math.floor(sec % 60);
  return `${m}:${s.toString().padStart(2, '0')}`;
}

export default function Player({
  track, isPlaying, onTogglePlay,
  onPrev, onNext,
  volume, onVolumeChange,
  progress, onProgressChange,
  isShuffle, onToggleShuffle,
  repeatMode, onToggleRepeat,
  isLiked, onToggleLike,
}) {
  const [isMuted, setIsMuted] = useState(false);
  const [prevVolume, setPrevVolume] = useState(volume);

  // Симулируем движение прогресс-бара пока трек "играет"
  useEffect(() => {
    if (!isPlaying || !track) return;
    const interval = setInterval(() => {
      onProgressChange(p => {
        // Сбрасываем на 0 когда дошли до конца
        if (p >= track.durationSec) return 0;
        return p + 1;
      });
    }, 1000);
    return () => clearInterval(interval);
  }, [isPlaying, track]);

  const toggleMute = () => {
    if (isMuted) {
      onVolumeChange(prevVolume);
      setIsMuted(false);
    } else {
      setPrevVolume(volume);
      onVolumeChange(0);
      setIsMuted(true);
    }
  };

  const progressPct = track ? (progress / track.durationSec) * 100 : 0;

  return (
    <footer className="player">
      {/* ── Левая часть: инфо о треке ────────────────────────────────── */}
      <div className="player-track">
        {track ? (
          <>
            <AlbumArt
              gradientIndex={track.gradient}
              size="sm"
              playing={isPlaying}
              style={{ borderRadius: 8 }}
            />
            <div className="player-track-info">
              <span className="player-track-title">{track.title}</span>
              <span className="player-track-artist">{track.artist}</span>
            </div>
            <button
              className={`icon-btn ${isLiked ? 'liked' : ''}`}
              onClick={onToggleLike}
              title={isLiked ? 'Убрать' : 'Добавить в любимые'}
            >
              <HeartIcon filled={isLiked} size={18} />
            </button>
          </>
        ) : (
          <span className="player-empty">Выберите трек для воспроизведения</span>
        )}
      </div>

      {/* ── Центральная часть: контролы + прогресс-бар ───────────────── */}
      <div className="player-center">
        <div className="player-controls">
          {/* Shuffle */}
          <button
            className={`icon-btn control-btn ${isShuffle ? 'active' : ''}`}
            onClick={onToggleShuffle}
            title="Перемешать"
          >
            <ShuffleIcon size={18} />
          </button>

          {/* Prev */}
          <button className="icon-btn control-btn" onClick={onPrev} title="Предыдущий">
            <SkipPrevIcon size={22} />
          </button>

          {/* Play / Pause — главная кнопка */}
          <button className="play-pause-btn" onClick={onTogglePlay} disabled={!track}>
            {isPlaying
              ? <PauseIcon  size={24} style={{ color: 'var(--bg-base)' }} />
              : <PlayIcon   size={24} style={{ color: 'var(--bg-base)', marginLeft: 2 }} />
            }
          </button>

          {/* Next */}
          <button className="icon-btn control-btn" onClick={onNext} title="Следующий">
            <SkipNextIcon size={22} />
          </button>

          {/* Repeat */}
          <button
            className={`icon-btn control-btn ${repeatMode !== 'off' ? 'active' : ''}`}
            onClick={onToggleRepeat}
            title="Повтор"
          >
            {repeatMode === 'one'
              ? <RepeatOneIcon size={18} />
              : <RepeatIcon    size={18} />
            }
          </button>
        </div>

        {/* Прогресс-бар */}
        <div className="player-progress">
          <span className="time-label">{track ? formatTime(progress) : '0:00'}</span>
          <div className="progress-track" onClick={e => {
            if (!track) return;
            const rect = e.currentTarget.getBoundingClientRect();
            const pct  = (e.clientX - rect.left) / rect.width;
            onProgressChange(Math.round(pct * track.durationSec));
          }}>
            <div className="progress-fill" style={{ width: `${progressPct}%` }}>
              <div className="progress-thumb" />
            </div>
          </div>
          <span className="time-label">{track ? track.duration : '0:00'}</span>
        </div>
      </div>

      {/* ── Правая часть: громкость и доп. контролы ──────────────────── */}
      <div className="player-right">
        <button className="icon-btn" title="Очередь">
          <QueueIcon size={18} />
        </button>

        {/* Громкость */}
        <button className="icon-btn" onClick={toggleMute} title={isMuted ? 'Включить звук' : 'Выключить звук'}>
          {isMuted || volume === 0
            ? <VolumeMuteIcon size={18} />
            : <VolumeIcon     size={18} />
          }
        </button>
        <input
          className="volume-slider"
          type="range"
          min={0}
          max={100}
          value={volume}
          onChange={e => {
            onVolumeChange(Number(e.target.value));
            if (Number(e.target.value) > 0) setIsMuted(false);
          }}
          style={{ '--volume-pct': `${volume}%` }}
          title={`Громкость: ${volume}%`}
        />
      </div>
    </footer>
  );
}
