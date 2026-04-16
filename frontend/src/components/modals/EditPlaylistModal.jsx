import { useState } from 'react';
import AlbumArt from '../AlbumArt';
import { CloseIcon, CheckIcon } from '../Icons';
import { gradients } from '../../data/mockData';

export default function EditPlaylistModal({ playlist, onClose, onSave }) {
  const [name, setName]        = useState(playlist.name ?? '');
  const [description, setDesc] = useState(playlist.description ?? '');
  const [gradient, setGradient]= useState(playlist.gradient ?? 0);

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!name.trim()) return;
    onSave({ name: name.trim(), description: description.trim(), gradient });
  };

  const hasChanges =
    name.trim() !== playlist.name ||
    description.trim() !== (playlist.description ?? '') ||
    gradient !== playlist.gradient;

  return (
    <div className="modal-overlay" onClick={(e) => e.target === e.currentTarget && onClose()}>
      <div className="modal-dialog">
        <div className="modal-header">
          <h2 className="modal-title">Редактировать плейлист</h2>
          <button className="icon-btn" onClick={onClose} title="Закрыть">
            <CloseIcon size={20} />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="modal-body">
          {/* Предпросмотр обложки — обновляется в реальном времени */}
          <div className="modal-preview">
            <AlbumArt gradientIndex={gradient} size={120} style={{ borderRadius: 16 }} />
          </div>

          {/* Выбор цвета обложки */}
          <div className="gradient-picker">
            {gradients.map((g, i) => (
              <button
                key={i}
                type="button"
                className={`gradient-swatch ${gradient === i ? 'active' : ''}`}
                style={{ background: g }}
                onClick={() => setGradient(i)}
                title={`Цвет ${i + 1}`}
              >
                {gradient === i && <CheckIcon size={14} style={{ color: '#fff' }} />}
              </button>
            ))}
          </div>

          {/* Название */}
          <div className="modal-field">
            <label className="modal-label">Название плейлиста *</label>
            <input
              className="modal-input"
              type="text"
              placeholder="Мой плейлист"
              value={name}
              onChange={e => setName(e.target.value)}
              maxLength={50}
              autoFocus
            />
          </div>

          {/* Описание */}
          <div className="modal-field">
            <label className="modal-label">Описание</label>
            <textarea
              className="modal-input modal-textarea"
              placeholder="Добавьте описание (необязательно)"
              value={description}
              onChange={e => setDesc(e.target.value)}
              maxLength={200}
              rows={3}
            />
          </div>

          {/* Кнопки */}
          <div className="modal-actions">
            <button type="button" className="modal-btn-secondary" onClick={onClose}>
              Отмена
            </button>
            <button
              type="submit"
              className="modal-btn-primary"
              disabled={!name.trim() || !hasChanges}
            >
              Сохранить
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
