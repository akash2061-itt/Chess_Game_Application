export const TIME_CONTROL_CATEGORIES = [
  {
    key: 'RAPID',
    label: 'Rapid',
    icon: '⏱',
    color: '#81b64c',
    speedClass: 'tourn-speed-rapid',
    barClass: 'tourn-bar-rapid',
  },
  {
    key: 'BLITZ',
    label: 'Blitz',
    icon: '⚡',
    color: '#f0c15c',
    speedClass: 'tourn-speed-blitz',
    barClass: 'tourn-bar-blitz',
  },
  {
    key: 'BULLET',
    label: 'Bullet',
    icon: '🚀',
    color: '#e6a93f',
    speedClass: 'tourn-speed-bullet',
    barClass: 'tourn-bar-bullet',
  },
  {
    key: 'CLASSICAL',
    label: 'Classical',
    icon: '♜',
    color: '#6c9cc4',
    speedClass: 'tourn-speed-classical',
    barClass: 'tourn-bar-classical',
  },
]

export const TIME_CONTROL_META_BY_KEY = Object.fromEntries(
  TIME_CONTROL_CATEGORIES.map((item) => [item.key, item])
)

export function getTimeControlMeta(category) {
  return TIME_CONTROL_META_BY_KEY[category] || TIME_CONTROL_META_BY_KEY.RAPID
}
