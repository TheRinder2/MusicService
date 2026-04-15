import { CheckIcon, CloseIcon } from './Icons';

export default function Toast({ message, type = 'success' }) {
  return (
    <div className={`toast toast-${type}`}>
      <div className="toast-icon">
        {type === 'success' && <CheckIcon size={16} />}
        {type === 'info'    && <CheckIcon size={16} />}
        {type === 'error'   && <CloseIcon size={16} />}
      </div>
      <span className="toast-message">{message}</span>
    </div>
  );
}
