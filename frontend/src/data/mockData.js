// Градиенты для генерации обложек без реальных изображений
// Каждому треку/плейлисту/альбому присваивается индекс градиента
export const gradients = [
  'linear-gradient(135deg, #FF6B6B 0%, #FF8E53 100%)',
  'linear-gradient(135deg, #667EEA 0%, #764BA2 100%)',
  'linear-gradient(135deg, #0BC5EA 0%, #1A7A6B 100%)',
  'linear-gradient(135deg, #FC5C7D 0%, #6A3093 100%)',
  'linear-gradient(135deg, #F7971E 0%, #FFD200 100%)',
  'linear-gradient(135deg, #2C3E50 0%, #4286F4 100%)',
  'linear-gradient(135deg, #DA22FF 0%, #9733EE 100%)',
  'linear-gradient(135deg, #56CCF2 0%, #2F80ED 100%)',
  'linear-gradient(135deg, #F093FB 0%, #F5576C 100%)',
  'linear-gradient(135deg, #4FACFE 0%, #00C9FF 100%)',
  'linear-gradient(135deg, #E96C5A 0%, #C0392B 100%)',
  'linear-gradient(135deg, #2ECC71 0%, #1ABC9C 100%)',
];

export const tracks = [
  { id: 1,  title: 'Neon Cascade',    artist: 'Neon Reverie',   album: 'Voltage Dreams', duration: '3:42', durationSec: 222, gradient: 0,  genre: 'Synthwave', plays: '2.4M' },
  { id: 2,  title: 'Solar Wind',      artist: 'Solar Drift',    album: 'Helio',           duration: '4:15', durationSec: 255, gradient: 1,  genre: 'Ambient',   plays: '1.8M' },
  { id: 3,  title: 'Static Hours',    artist: 'Echo Static',    album: 'White Room',      duration: '3:58', durationSec: 238, gradient: 2,  genre: 'Indie',     plays: '3.1M' },
  { id: 4,  title: 'Lunar Phase',     artist: 'Midnight Bloom', album: 'Lunar Phase',     duration: '5:02', durationSec: 302, gradient: 3,  genre: 'Dream Pop', plays: '956K' },
  { id: 5,  title: 'Circuit Groove',  artist: 'Circuit Grove',  album: 'Wire Garden',     duration: '3:30', durationSec: 210, gradient: 4,  genre: 'Electronic',plays: '1.1M' },
  { id: 6,  title: 'Velvet Dark',     artist: 'Velvet Noise',   album: 'Monochrome',      duration: '4:45', durationSec: 285, gradient: 5,  genre: 'Jazz',      plays: '4.7M' },
  { id: 7,  title: 'Prism Light',     artist: 'Prism Ark',      album: 'Refraction',      duration: '3:22', durationSec: 202, gradient: 6,  genre: 'Electronic',plays: '678K' },
  { id: 8,  title: 'Deep Current',    artist: 'Deep Current',   album: 'Abyssal',         duration: '6:10', durationSec: 370, gradient: 7,  genre: 'Ambient',   plays: '2.1M' },
  { id: 9,  title: 'Fever Dream',     artist: 'Neon Reverie',   album: 'Voltage Dreams',  duration: '3:55', durationSec: 235, gradient: 8,  genre: 'Synthwave', plays: '1.9M' },
  { id: 10, title: 'Analog Heart',    artist: 'Echo Static',    album: 'White Room',      duration: '4:28', durationSec: 268, gradient: 9,  genre: 'Indie',     plays: '2.7M' },
  { id: 11, title: 'Cold Fusion',     artist: 'Solar Drift',    album: 'Stellar',         duration: '3:15', durationSec: 195, gradient: 10, genre: 'Electronic',plays: '887K' },
  { id: 12, title: 'Silk Road',       artist: 'Velvet Noise',   album: 'Monochrome',      duration: '5:33', durationSec: 333, gradient: 11, genre: 'Jazz',      plays: '3.4M' },
  { id: 13, title: 'Ghost Protocol',  artist: 'Prism Ark',      album: 'Refraction',      duration: '4:01', durationSec: 241, gradient: 0,  genre: 'Electronic',plays: '1.2M' },
  { id: 14, title: 'Aurora Line',     artist: 'Deep Current',   album: 'Surface',         duration: '3:48', durationSec: 228, gradient: 1,  genre: 'Ambient',   plays: '756K' },
  { id: 15, title: 'Chrome Waves',    artist: 'Circuit Grove',  album: 'Wire Garden',     duration: '4:55', durationSec: 295, gradient: 2,  genre: 'Electronic',plays: '1.5M' },
  { id: 16, title: 'Ember Fall',      artist: 'Midnight Bloom', album: 'Lunar Phase',     duration: '3:37', durationSec: 217, gradient: 3,  genre: 'Dream Pop', plays: '2.2M' },
  { id: 17, title: 'Syntax Error',    artist: 'Echo Static',    album: 'Debug Mode',      duration: '2:58', durationSec: 178, gradient: 4,  genre: 'Indie',     plays: '445K' },
  { id: 18, title: 'Neon Genesis',    artist: 'Neon Reverie',   album: 'First Light',     duration: '4:20', durationSec: 260, gradient: 5,  genre: 'Synthwave', plays: '5.1M' },
  { id: 19, title: 'Deep Space',      artist: 'Solar Drift',    album: 'Stellar',         duration: '7:02', durationSec: 422, gradient: 6,  genre: 'Ambient',   plays: '1.6M' },
  { id: 20, title: 'Brass Horizon',   artist: 'Velvet Noise',   album: 'Polished',        duration: '4:44', durationSec: 284, gradient: 7,  genre: 'Jazz',      plays: '2.9M' },
];

export const playlists = [
  { id: 'pl1', name: 'Late Night Drive',   description: 'Для пустых шоссе и ясного неба',    trackCount: 24,  gradient: 0  },
  { id: 'pl2', name: 'Focus Mode',         description: 'Глубокая концентрация',             trackCount: 18,  gradient: 1  },
  { id: 'pl3', name: 'Sunday Morning',     description: 'Медленно, тепло, легко',            trackCount: 31,  gradient: 2  },
  { id: 'pl4', name: 'Urban Pulse',        description: 'Город живёт и пульсирует',          trackCount: 42,  gradient: 3  },
  { id: 'pl5', name: 'Afterglow',          description: 'Конец идеального дня',              trackCount: 15,  gradient: 4  },
  { id: 'pl6', name: 'Introspective',      description: 'Для внутреннего диалога',           trackCount: 27,  gradient: 5  },
  { id: 'liked', name: 'Любимые треки',   description: 'Все ваши любимые',                  trackCount: 156, gradient: 8  },
];

export const albums = [
  { id: 'al1', title: 'Voltage Dreams', artist: 'Neon Reverie',   year: 2024, gradient: 0  },
  { id: 'al2', title: 'Helio',          artist: 'Solar Drift',    year: 2023, gradient: 1  },
  { id: 'al3', title: 'White Room',     artist: 'Echo Static',    year: 2024, gradient: 2  },
  { id: 'al4', title: 'Lunar Phase',    artist: 'Midnight Bloom', year: 2023, gradient: 3  },
  { id: 'al5', title: 'Wire Garden',    artist: 'Circuit Grove',  year: 2024, gradient: 4  },
  { id: 'al6', title: 'Monochrome',     artist: 'Velvet Noise',   year: 2022, gradient: 5  },
];

export const artists = [
  { id: 'ar1', name: 'Neon Reverie',   followers: '2.4M', gradient: 0 },
  { id: 'ar2', name: 'Solar Drift',    followers: '1.8M', gradient: 1 },
  { id: 'ar3', name: 'Echo Static',    followers: '3.2M', gradient: 2 },
  { id: 'ar4', name: 'Midnight Bloom', followers: '956K', gradient: 3 },
  { id: 'ar5', name: 'Circuit Grove',  followers: '1.1M', gradient: 4 },
  { id: 'ar6', name: 'Velvet Noise',   followers: '4.7M', gradient: 5 },
];

export const genres = [
  { id: 'g1', name: 'Electronic', gradient: 0  },
  { id: 'g2', name: 'Jazz',       gradient: 5  },
  { id: 'g3', name: 'Ambient',    gradient: 7  },
  { id: 'g4', name: 'Indie',      gradient: 2  },
  { id: 'g5', name: 'Synthwave',  gradient: 6  },
  { id: 'g6', name: 'Dream Pop',  gradient: 8  },
  { id: 'g7', name: 'Hip-Hop',    gradient: 3  },
  { id: 'g8', name: 'Classical',  gradient: 9  },
];

// Недавно прослушанное — микс разных типов контента
export const recentlyPlayed = [
  { type: 'track',    data: tracks[0]     },
  { type: 'playlist', data: playlists[0]  },
  { type: 'album',    data: albums[1]     },
  { type: 'track',    data: tracks[2]     },
  { type: 'playlist', data: playlists[2]  },
  { type: 'album',    data: albums[4]     },
];
