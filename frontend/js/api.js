// API client and FM formatting helpers (1-100 scale, 1908 Pioneers, Trilingual support)

export async function api(path, opts = {}) {
  const res = await fetch(path, {
    headers: { 'Content-Type': 'application/json', ...(opts.headers || {}) },
    ...opts,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.error || `Request failed (${res.status})`);
  }
  return data;
}

export function fmtMoney(n) {
  if (n == null) return '£0';
  const abs = Math.abs(n);
  const sign = n < 0 ? '-' : '';
  if (abs >= 1_000_000) return `${sign}£${(abs / 1_000_000).toFixed(2)}M`;
  if (abs >= 1_000) return `${sign}£${(abs / 1_000).toFixed(0)}K`;
  return `${sign}£${abs}`;
}

export function posClass(pos) {
  if (pos === 'GK') return 'pos-GK';
  if (['DL', 'DC', 'DR', 'WBL', 'WBR'].includes(pos)) return 'pos-DEF';
  if (pos === 'ST') return 'pos-FWD';
  return 'pos-MID';
}

// 1-100 Detailed Attribute Scale colors
export function attrClass(val) {
  const n = Number(val);
  if (Number.isNaN(n)) return 'attr-masked';
  if (n >= 85) return 'attr-elite';
  if (n >= 70) return 'attr-good';
  if (n >= 50) return 'attr-avg';
  return 'attr-low';
}

export function attrLabel(key) {
  return key
    .replace(/^gk_/, 'GK ')
    .replace(/_/g, ' ')
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

export function packBadge(originPack) {
  if (!originPack || originPack === 'procedural') return '';
  const labels = {
    pioneers_1908: '1908 Legend',
    blue_lock: 'Blue Lock',
    ao_ashi: 'Ao Ashi',
    captain_tsubasa: 'Tsubasa',
    real_import: 'Real DB',
  };
  const label = labels[originPack] || originPack;
  return `<span class="pack-tag pack-${originPack}">${label}</span>`;
}

export function playerFullName(p) {
  const fn = p.display_first_name || p.first_name || '';
  const ln = p.display_last_name || p.last_name || '';
  return `${fn} ${ln}`.trim() || p.name || '';
}

export function starRating(val) {
  const stars = Math.max(1, Math.min(5, Math.round(((val - 75) / 110) * 4 + 1)));
  return '★'.repeat(stars) + '☆'.repeat(5 - stars);
}

export function toast(msg, isErr = false) {
  const root = document.getElementById('toast-root');
  if (!root) return;
  const el = document.createElement('div');
  el.className = `toast ${isErr ? 'err' : ''}`;
  el.textContent = msg;
  root.appendChild(el);
  setTimeout(() => el.remove(), 3600);
}

export function esc(str) {
  return String(str ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}
