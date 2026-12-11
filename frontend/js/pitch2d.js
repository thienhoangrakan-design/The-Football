// 60 FPS HTML5 Canvas 2D Pitch Renderer (Match Engine, Tactics Board & Data Hub Shot Map)

export function drawPitchBase(ctx, w, h, pad = 22) {
  const pw = w - pad * 2;
  const ph = h - pad * 2;

  // Mown turf stripes
  const stripes = 12;
  const sw = pw / stripes;
  ctx.fillStyle = '#0f3d21';
  ctx.fillRect(0, 0, w, h);
  for (let i = 0; i < stripes; i++) {
    ctx.fillStyle = i % 2 === 0 ? '#165a31' : '#1a6839';
    ctx.fillRect(pad + i * sw, pad, sw + 0.5, ph);
  }

  // Crisp pitch lines
  ctx.strokeStyle = 'rgba(255,255,255,0.72)';
  ctx.lineWidth = 1.6;
  ctx.strokeRect(pad, pad, pw, ph);

  // Halfway line & center circle
  const cx = pad + pw / 2;
  const cy = pad + ph / 2;
  ctx.beginPath();
  ctx.moveTo(cx, pad);
  ctx.lineTo(cx, pad + ph);
  ctx.stroke();

  ctx.beginPath();
  ctx.arc(cx, cy, ph * 0.145, 0, Math.PI * 2);
  ctx.stroke();

  ctx.fillStyle = '#fff';
  ctx.beginPath();
  ctx.arc(cx, cy, 2.8, 0, Math.PI * 2);
  ctx.fill();

  // Penalty boxes (16.5m / 105m = 0.157)
  const penW = pw * 0.155;
  const penH = ph * 0.56;
  const sixW = pw * 0.055;
  const sixH = ph * 0.26;
  const goalW = 8;
  const goalH = ph * 0.13;

  // Left box & goal
  ctx.strokeRect(pad, cy - penH / 2, penW, penH);
  ctx.strokeRect(pad, cy - sixH / 2, sixW, sixH);
  ctx.strokeStyle = 'rgba(255,255,255,0.9)';
  ctx.strokeRect(pad - goalW, cy - goalH / 2, goalW, goalH);

  // Right box & goal
  ctx.strokeStyle = 'rgba(255,255,255,0.72)';
  ctx.strokeRect(pad + pw - penW, cy - penH / 2, penW, penH);
  ctx.strokeRect(pad + pw - sixW, cy - sixH / 2, sixW, sixH);
  ctx.strokeStyle = 'rgba(255,255,255,0.9)';
  ctx.strokeRect(pad + pw, cy - goalH / 2, goalW, goalH);

  return { pad, pw, ph };
}

export class MatchPitch2D {
  constructor(canvas) {
    this.canvas = canvas;
    this.ctx = canvas.getContext('2d');
    this.homeColors = { primary: '#ef0107', secondary: '#ffffff' };
    this.awayColors = { primary: '#1d4ed8', secondary: '#ffffff' };
    this.prevFrame = null;
    this.currFrame = null;
    this.interp = 1.0;
    this.frameQueue = [];
    this.goalFlashTimer = 0;
    this.goalFlashText = '';
    this._raf = null;
  }

  setTeamColors(home, away) {
    this.homeColors = { primary: home.primary_color, secondary: home.secondary_color };
    this.awayColors = { primary: away.primary_color, secondary: away.secondary_color };
  }

  pushFrames(frames, goalText = '') {
    if (goalText) {
      this.goalFlashTimer = 95;
      this.goalFlashText = goalText;
    }
    for (const f of frames) {
      this.frameQueue.push(f);
    }
    if (!this.currFrame && this.frameQueue.length) {
      this.currFrame = this.frameQueue.shift();
      this.prevFrame = this.currFrame;
      this.interp = 1.0;
    }
  }

  setImmediateFrame(frame) {
    this.prevFrame = frame;
    this.currFrame = frame;
    this.interp = 1.0;
    this.render();
  }

  startLoop() {
    if (this._raf) return;
    const loop = () => {
      if (this.interp < 1.0) {
        this.interp = Math.min(1.0, this.interp + 0.16);
      } else if (this.frameQueue.length > 0) {
        this.prevFrame = this.currFrame;
        this.currFrame = this.frameQueue.shift();
        this.interp = 0.0;
      }
      if (this.goalFlashTimer > 0) this.goalFlashTimer--;
      this.render();
      this._raf = requestAnimationFrame(loop);
    };
    this._raf = requestAnimationFrame(loop);
  }

  stopLoop() {
    if (this._raf) {
      cancelAnimationFrame(this._raf);
      this._raf = null;
    }
  }

  render() {
    const ctx = this.ctx;
    const w = this.canvas.width;
    const h = this.canvas.height;
    const { pad, pw, ph } = drawPitchBase(ctx, w, h, 24);
    if (!this.currFrame) return;

    const t = this.interp;
    const prevMap = new Map((this.prevFrame?.players || []).map((p) => [p.id, p]));
    const ownerId = this.currFrame.ball?.owner_id;

    // Draw 22 players
    for (const p of this.currFrame.players) {
      const pp = prevMap.get(p.id) || p;
      const nx = pp.x + (p.x - pp.x) * t;
      const ny = pp.y + (p.y - pp.y) * t;
      const px = pad + nx * pw;
      const py = pad + ny * ph;
      const colors = p.side === 'home' ? this.homeColors : this.awayColors;

      // Ground shadow
      ctx.fillStyle = 'rgba(0,0,0,0.35)';
      ctx.beginPath();
      ctx.ellipse(px, py + 8, 9, 4, 0, 0, Math.PI * 2);
      ctx.fill();

      // Highlight ring for ball carrier
      if (p.id === ownerId) {
        ctx.strokeStyle = '#fbbf24';
        ctx.lineWidth = 2.5;
        ctx.beginPath();
        ctx.arc(px, py, 13.5, 0, Math.PI * 2);
        ctx.stroke();
      }

      // Player dot (classic FM 2D circle)
      ctx.fillStyle = colors.primary;
      ctx.beginPath();
      ctx.arc(px, py, 10, 0, Math.PI * 2);
      ctx.fill();
      ctx.lineWidth = 2;
      ctx.strokeStyle = colors.secondary;
      ctx.stroke();

      // Shirt number
      ctx.fillStyle = colors.primary.toLowerCase() === '#ffffff' ? '#111111' : '#ffffff';
      ctx.font = 'bold 9px Segoe UI, sans-serif';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(String(p.num), px, py + 0.5);

      // Nameplate for ball carrier
      if (p.id === ownerId) {
        ctx.font = 'bold 10px Segoe UI, sans-serif';
        const tw = ctx.measureText(p.name).width + 10;
        ctx.fillStyle = 'rgba(15, 23, 42, 0.88)';
        ctx.fillRect(px - tw / 2, py - 26, tw, 14);
        ctx.fillStyle = '#fbbf24';
        ctx.fillText(p.name, px, py - 19);
      }
    }

    // Draw Ball with height shadow
    const pb = this.prevFrame?.ball || this.currFrame.ball;
    const cb = this.currFrame.ball;
    if (cb) {
      const bx = pad + (pb.x + (cb.x - pb.x) * t) * pw;
      const by = pad + (pb.y + (cb.y - pb.y) * t) * ph;
      const bz = (pb.z || 0) + ((cb.z || 0) - (pb.z || 0)) * t;

      ctx.fillStyle = 'rgba(0,0,0,0.42)';
      ctx.beginPath();
      ctx.arc(bx + 2, by + 4 + bz * 6, 4.5, 0, Math.PI * 2);
      ctx.fill();

      const radius = 4.8 + bz * 2.2;
      ctx.fillStyle = '#ffffff';
      ctx.beginPath();
      ctx.arc(bx, by - bz * 8, radius, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = '#0f172a';
      ctx.lineWidth = 1.2;
      ctx.stroke();
    }

    // Goal celebration overlay banner
    if (this.goalFlashTimer > 0) {
      ctx.fillStyle = 'rgba(16, 185, 129, 0.90)';
      ctx.fillRect(w * 0.22, h * 0.41, w * 0.56, 48);
      ctx.strokeStyle = '#ffffff';
      ctx.lineWidth = 2;
      ctx.strokeRect(w * 0.22, h * 0.41, w * 0.56, 48);
      ctx.fillStyle = '#ffffff';
      ctx.font = '900 18px Segoe UI, sans-serif';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(this.goalFlashText || 'GOAL!', w / 2, h * 0.41 + 24);
    }
  }
}

export function renderTacticsPitch(canvas, formationSlots, tacticSlots, playersById, clubColor = '#10b981') {
  const ctx = canvas.getContext('2d');
  const w = canvas.width;
  const h = canvas.height;
  // Vertical tactical board (own goal at bottom, attack upward)
  ctx.fillStyle = '#0f3d21';
  ctx.fillRect(0, 0, w, h);
  const pad = 18;
  const pw = w - pad * 2;
  const ph = h - pad * 2;
  for (let i = 0; i < 10; i++) {
    ctx.fillStyle = i % 2 === 0 ? '#15542e' : '#196236';
    ctx.fillRect(pad, pad + (ph / 10) * i, pw, ph / 10 + 0.5);
  }
  ctx.strokeStyle = 'rgba(255,255,255,0.65)';
  ctx.lineWidth = 1.5;
  ctx.strokeRect(pad, pad, pw, ph);
  ctx.beginPath();
  ctx.moveTo(pad, pad + ph / 2);
  ctx.lineTo(pad + pw, pad + ph / 2);
  ctx.stroke();
  ctx.beginPath();
  ctx.arc(pad + pw / 2, pad + ph / 2, pw * 0.14, 0, Math.PI * 2);
  ctx.stroke();
  // Penalty boxes top & bottom
  ctx.strokeRect(pad + pw * 0.22, pad, pw * 0.56, ph * 0.14);
  ctx.strokeRect(pad + pw * 0.22, pad + ph - ph * 0.14, pw * 0.56, ph * 0.14);

  tacticSlots.forEach((slot, idx) => {
    const fc = formationSlots[idx] || { x: 0.5, y: 0.5 };
    // Map horizontal formation coords (x=0 own goal -> x=1 opp goal) to vertical board (bottom -> top)
    const px = pad + fc.y * pw;
    const py = pad + (1.0 - fc.x) * ph;
    const p = playersById.get(slot.player_id);

    ctx.fillStyle = clubColor;
    ctx.beginPath();
    ctx.arc(px, py, 13, 0, Math.PI * 2);
    ctx.fill();
    ctx.lineWidth = 2;
    ctx.strokeStyle = '#ffffff';
    ctx.stroke();

    ctx.fillStyle = clubColor.toLowerCase() === '#ffffff' ? '#0f172a' : '#ffffff';
    ctx.font = 'bold 10px Segoe UI, sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(slot.pos, px, py);

    const name = p ? p.last_name : 'Empty';
    const roleShort = `${slot.role.split(' ').map((w) => w[0]).join('')}-${slot.duty[0]}`;
    ctx.font = 'bold 10px Segoe UI, sans-serif';
    const tw = Math.max(ctx.measureText(name).width, ctx.measureText(roleShort).width) + 10;
    ctx.fillStyle = 'rgba(15,23,42,0.88)';
    ctx.fillRect(px - tw / 2, py + 15, tw, 23);
    ctx.fillStyle = '#f8fafc';
    ctx.fillText(name, px, py + 22);
    ctx.fillStyle = '#38bdf8';
    ctx.font = '600 9px Segoe UI, sans-serif';
    ctx.fillText(roleShort, px, py + 33);
  });
}

export function renderShotMap(canvas, shots) {
  const ctx = canvas.getContext('2d');
  const w = canvas.width;
  const h = canvas.height;
  const { pad, pw, ph } = drawPitchBase(ctx, w, h, 20);

  for (const s of shots) {
    const px = pad + s.x * pw;
    const py = pad + s.y * ph;
    const r = Math.max(4, Math.min(13, 4 + s.xg * 16));
    if (s.outcome === 'goal' || s.event_type === 'goal') {
      ctx.fillStyle = 'rgba(16, 185, 129, 0.9)';
      ctx.strokeStyle = '#ffffff';
      ctx.lineWidth = 2;
    } else if (s.outcome === 'saved') {
      ctx.fillStyle = 'rgba(56, 189, 248, 0.72)';
      ctx.strokeStyle = '#e0f2fe';
      ctx.lineWidth = 1.2;
    } else {
      ctx.fillStyle = 'rgba(148, 163, 184, 0.45)';
      ctx.strokeStyle = 'rgba(226, 232, 240, 0.6)';
      ctx.lineWidth = 1;
    }
    ctx.beginPath();
    ctx.arc(px, py, r, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
  }
}
