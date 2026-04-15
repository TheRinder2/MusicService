import AlbumArt from './AlbumArt';
import { CloseIcon, PlayIcon, NoteIcon } from './Icons';

export default function QueuePanel({ open, queue, currentTrack, onClose, onPlay }) {
  return (
    <>
      {/* Оверлей */}
      {open && <div className="queue-overlay" onClick={onClose} />}

      {/* Панель */}
      <aside className={`queue-panel ${open ? 'open' : ''}`}>
        <div className="queue-header">
          <h3 className="queue-title">
            <NoteIcon size={18} style={{ color: 'var(--accent)' }} />
            Очередь
          </h3>
          <button className="icon-btn" onClick={onClose} title="Закрыть">
            <CloseIcon size={20} />
          </button>
        </div>

        {queue.length === 0 ? (
          <div className="empty-state" style={{ padding: '40px 20px' }}>
            <NoteIcon size={40} style={{ color: 'var(--text-muted)', marginBottom: 12 }} />
            <p>Очередь пуста</p>
          </div>
        ) : (
          <div className="queue-list">
            {/* Сейчас играет */}
            {currentTrack && (
              <>
                <div className="queue-section-label">Сейчас играет</div>
                <div className="queue-item current">
                  <AlbumArt gradientIndex={currentTrack.gradient} size="sm" playing />
                  <div className="queue-item-info">
                    <span className="queue-item-title accent-text">{currentTrack.title}</span>
                    <span className="queue-item-artist">{currentTrack.artist}</span>
                  </div>
                  <div className="queue-playing-bars">
                    <span /><span /><span />
                  </div>
                </div>

                <div className="queue-section-label" style={{ marginTop: 16 }}>Далее</div>
              </>
            )}

            {/* Остальные треки */}
            {queue.filter(t => t.id !== currentTrack?.id).map((track, i) => (
              <div
                key={track.id}
                className="queue-item"
                onDoubleClick={() => onPlay(track)}
              >
                <span className="queue-item-num">{i + 1}</span>
                <AlbumArt gradientIndex={track.gradient} size="xs" />
                <div className="queue-item-info">
                  <span className="queue-item-title">{track.title}</span>
                  <span className="queue-item-artist">{track.artist}</span>
                </div>
                <span className="queue-item-duration">{track.duration}</span>
                <button
                  className="icon-btn queue-play-btn"
                  onClick={() => onPlay(track)}
                  title="Воспроизвести"
                >
                  <PlayIcon size={14} />
                </button>
              </div>
            ))}
          </div>
        )}
      </aside>
    </>
  );
}
