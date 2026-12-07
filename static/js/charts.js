import { escapeHtml, formatCurrency } from "./api.js";

const PALETTE = ["#0ea5e9", "#f97316", "#10b981", "#8b5cf6", "#f59e0b", "#ec4899"];

function getThemeColors() {
  const styles = getComputedStyle(document.documentElement);
  return {
    textSecondary: styles.getPropertyValue("--text-secondary").trim() || "#94a3b8",
    textPrimary: styles.getPropertyValue("--text-primary").trim() || "#f1f5f9",
    grid: styles.getPropertyValue("--chart-grid").trim() || "rgba(148,163,184,0.12)",
    surface: styles.getPropertyValue("--bg-surface").trim() || "#111827",
  };
}

function showTooltip(x, y, html) {
  const tip = document.getElementById("chart-tooltip");
  if (!tip) return;
  tip.innerHTML = html;
  tip.classList.remove("hidden");
  const rect = tip.getBoundingClientRect();
  const left = Math.min(window.innerWidth - rect.width - 12, x + 14);
  const top = Math.max(12, y - rect.height - 10);
  tip.style.left = `${Math.max(12, left)}px`;
  tip.style.top = `${top}px`;
}

function hideTooltip() {
  const tip = document.getElementById("chart-tooltip");
  if (tip) tip.classList.add("hidden");
}

export function renderAreaChart(canvas, series) {
  if (!canvas) return;
  const rect = canvas.parentElement.getBoundingClientRect();
  const width = Math.max(280, rect.width);
  const height = Math.max(220, rect.height || 270);
  const dpr = window.devicePixelRatio || 1;

  canvas.width = width * dpr;
  canvas.height = height * dpr;
  canvas.style.width = `${width}px`;
  canvas.style.height = `${height}px`;

  const ctx = canvas.getContext("2d");
  ctx.scale(dpr, dpr);
  ctx.clearRect(0, 0, width, height);

  const colors = getThemeColors();
  const pad = { top: 20, right: 18, bottom: 32, left: 64 };
  const plotW = width - pad.left - pad.right;
  const plotH = height - pad.top - pad.bottom;

  if (!series || series.length === 0) {
    ctx.fillStyle = colors.textSecondary;
    ctx.font = "13px Inter, sans-serif";
    ctx.textAlign = "center";
    ctx.fillText("Sin datos de ventas en este período", width / 2, height / 2);
    return;
  }

  const maxRev = Math.max(...series.map((p) => Number(p.revenue || 0)), 1);
  const niceMax = Math.ceil(maxRev * 1.15);

  // Horizontal grid + Y labels
  ctx.strokeStyle = colors.grid;
  ctx.lineWidth = 1;
  ctx.fillStyle = colors.textSecondary;
  ctx.font = "11px Inter, sans-serif";
  ctx.textAlign = "right";
  ctx.textBaseline = "middle";

  const steps = 4;
  for (let i = 0; i <= steps; i++) {
    const val = (niceMax / steps) * i;
    const y = pad.top + plotH - (plotH * i) / steps;
    ctx.beginPath();
    ctx.moveTo(pad.left, y);
    ctx.lineTo(width - pad.right, y);
    ctx.stroke();

    const shortLabel =
      val >= 1_000_000
        ? `$${(val / 1_000_000).toFixed(1)}M`
        : val >= 1_000
        ? `$${Math.round(val / 1_000)}k`
        : `$${Math.round(val)}`;
    ctx.fillText(shortLabel, pad.left - 8, y);
  }

  // Compute point coordinates
  const coords = series.map((p, idx) => {
    const x =
      series.length === 1
        ? pad.left + plotW / 2
        : pad.left + (idx / (series.length - 1)) * plotW;
    const y = pad.top + plotH - (Number(p.revenue || 0) / niceMax) * plotH;
    return { x, y, item: p };
  });

  // Area fill
  const grad = ctx.createLinearGradient(0, pad.top, 0, pad.top + plotH);
  grad.addColorStop(0, "rgba(14, 165, 233, 0.34)");
  grad.addColorStop(1, "rgba(14, 165, 233, 0.01)");

  ctx.beginPath();
  ctx.moveTo(coords[0].x, pad.top + plotH);
  coords.forEach((pt, i) => {
    if (i === 0) {
      ctx.lineTo(pt.x, pt.y);
    } else {
      const prev = coords[i - 1];
      const cx = (prev.x + pt.x) / 2;
      ctx.bezierCurveTo(cx, prev.y, cx, pt.y, pt.x, pt.y);
    }
  });
  ctx.lineTo(coords[coords.length - 1].x, pad.top + plotH);
  ctx.closePath();
  ctx.fillStyle = grad;
  ctx.fill();

  // Line stroke
  ctx.beginPath();
  coords.forEach((pt, i) => {
    if (i === 0) ctx.moveTo(pt.x, pt.y);
    else {
      const prev = coords[i - 1];
      const cx = (prev.x + pt.x) / 2;
      ctx.bezierCurveTo(cx, prev.y, cx, pt.y, pt.x, pt.y);
    }
  });
  ctx.strokeStyle = "#0ea5e9";
  ctx.lineWidth = 2.6;
  ctx.stroke();

  // Points (draw dots when sparse or on all if <= 31)
  if (coords.length <= 35) {
    coords.forEach((pt) => {
      ctx.beginPath();
      ctx.arc(pt.x, pt.y, 3.2, 0, Math.PI * 2);
      ctx.fillStyle = "#0ea5e9";
      ctx.fill();
      ctx.strokeStyle = colors.surface;
      ctx.lineWidth = 1.5;
      ctx.stroke();
    });
  }

  // X Axis labels (smart stride)
  ctx.fillStyle = colors.textSecondary;
  ctx.textAlign = "center";
  ctx.textBaseline = "top";
  const maxLabels = Math.max(4, Math.floor(plotW / 68));
  const stride = Math.max(1, Math.ceil(coords.length / maxLabels));
  coords.forEach((pt, idx) => {
    if (idx % stride === 0 || idx === coords.length - 1) {
      ctx.fillText(pt.item.label, pt.x, pad.top + plotH + 10);
    }
  });

  // Interactive hover
  canvas.onmousemove = (ev) => {
    const cRect = canvas.getBoundingClientRect();
    const mx = ev.clientX - cRect.left;
    let nearest = coords[0];
    let bestDist = Infinity;
    for (const pt of coords) {
      const d = Math.abs(pt.x - mx);
      if (d < bestDist) {
        bestDist = d;
        nearest = pt;
      }
    }
    if (nearest && bestDist < 42) {
      showTooltip(
        ev.clientX,
        ev.clientY,
        `<strong>${escapeHtml(nearest.item.label)}</strong><br/>Ingresos: ${formatCurrency(
          nearest.item.revenue
        )}<br/>Pedidos: ${nearest.item.count}`
      );
    } else {
      hideTooltip();
    }
  };
  canvas.onmouseleave = hideTooltip;
}

export function renderDonutChart(container, data, valueKey = "total", labelKey = "method") {
  if (!container) return;
  if (!data || data.length === 0) {
    container.innerHTML = `<div class="empty-state">Sin datos registrados en este período.</div>`;
    return;
  }

  const total = data.reduce((sum, item) => sum + Number(item[valueKey] || 0), 0);
  const r = 64;
  const c = 2 * Math.PI * r;
  let offset = 0;

  const segments = data
    .map((item, idx) => {
      const val = Number(item[valueKey] || 0);
      const frac = total > 0 ? val / total : 0;
      const dash = frac * c;
      const color = PALETTE[idx % PALETTE.length];
      const seg = `<circle cx="84" cy="84" r="${r}" fill="none" stroke="${color}" stroke-width="20"
        stroke-dasharray="${dash.toFixed(2)} ${c.toFixed(2)}"
        stroke-dashoffset="${(-offset).toFixed(2)}"
        transform="rotate(-90 84 84)" />`;
      offset += dash;
      return seg;
    })
    .join("");

  const legend = data
    .map((item, idx) => {
      const val = Number(item[valueKey] || 0);
      const pct = total > 0 ? Math.round((val / total) * 100) : 0;
      const color = PALETTE[idx % PALETTE.length];
      return `
        <div class="legend-row">
          <span class="legend-label">
            <span class="legend-dot" style="background:${color}"></span>
            <span>${escapeHtml(item[labelKey])}</span>
          </span>
          <strong>${pct}% · ${formatCurrency(val)}</strong>
        </div>
      `;
    })
    .join("");

  container.innerHTML = `
    <div class="donut-wrap">
      <div class="donut-svg-box">
        <svg viewBox="0 0 168 168" width="168" height="168">
          <circle cx="84" cy="84" r="${r}" fill="none" stroke="var(--bg-elevated)" stroke-width="20" />
          ${segments}
        </svg>
        <div class="donut-center">
          <strong>${formatCurrency(total)}</strong>
          <span>Total período</span>
        </div>
      </div>
      <div class="donut-legend">${legend}</div>
    </div>
  `;
}

export function renderHorizontalBars(container, items, { labelKey, valueKey, subKey }) {
  if (!container) return;
  if (!items || items.length === 0) {
    container.innerHTML = `<div class="empty-state">No hay movimientos en este rango.</div>`;
    return;
  }
  const maxVal = Math.max(...items.map((x) => Number(x[valueKey] || 0)), 1);
  container.innerHTML = `
    <div class="hbar-list">
      ${items
        .map((item) => {
          const val = Number(item[valueKey] || 0);
          const pct = Math.max(4, Math.round((val / maxVal) * 100));
          const sub = subKey ? ` <span class="muted">(${item[subKey]})</span>` : "";
          return `
            <div class="hbar-item">
              <div class="hbar-head">
                <span><strong>${escapeHtml(item[labelKey])}</strong>${sub}</span>
                <strong>${formatCurrency(val)}</strong>
              </div>
              <div class="hbar-track">
                <div class="hbar-fill" style="width:${pct}%"></div>
              </div>
            </div>
          `;
        })
        .join("")}
    </div>
  `;
}

export function renderSparkline(svgEl, values, color = "#0ea5e9") {
  if (!svgEl) return;
  const pts = (values && values.length ? values : [1, 1]).map(Number);
  const w = 78;
  const h = 28;
  const min = Math.min(...pts);
  const max = Math.max(...pts);
  const span = max - min || 1;

  const coords = pts.map((v, i) => {
    const x = pts.length === 1 ? w / 2 : (i / (pts.length - 1)) * (w - 4) + 2;
    const y = h - 3 - ((v - min) / span) * (h - 6);
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  });

  svgEl.innerHTML = `
    <polyline fill="none" stroke="${color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" points="${coords.join(" ")}" />
  `;
}
