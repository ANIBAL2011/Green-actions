// Simple progress chart without external libs
document.addEventListener("DOMContentLoaded", async () => {
  const canvas = document.getElementById("progressChart");
  if (!canvas) return;
  const endpoint = canvas.getAttribute("data-endpoint");
  const res = await fetch(endpoint);
  const data = await res.json(); // [{date, points}]

  const ctx = canvas.getContext("2d");
  const w = canvas.width = canvas.clientWidth;
  const h = canvas.height = 300;

  const padding = 30;
  const xs = data.map(d => new Date(d.date));
  const ys = data.map(d => d.points);
  const maxY = Math.max(10, ...ys);
  const stepX = (w - padding*2) / (data.length - 1 || 1);

  // axes
  ctx.strokeStyle = "#6b7280";
  ctx.beginPath();
  ctx.moveTo(padding, h - padding);
  ctx.lineTo(w - padding, h - padding);
  ctx.moveTo(padding, h - padding);
  ctx.lineTo(padding, padding);
  ctx.stroke();

  // line
  ctx.beginPath();
  const scaleY = (val) => (h - padding) - (val / maxY) * (h - padding*2);
  data.forEach((d, i) => {
    const x = padding + i * stepX;
    const y = scaleY(d.points);
    if (i === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  });
  ctx.lineWidth = 2;
  ctx.strokeStyle = "#5bc0be";
  ctx.stroke();

  // points
  ctx.fillStyle = "#6fffe9";
  data.forEach((d, i) => {
    const x = padding + i * stepX;
    const y = scaleY(d.points);
    ctx.beginPath();
    ctx.arc(x, y, 3, 0, Math.PI*2);
    ctx.fill();
  });

  // labels (every 3rd day)
  ctx.fillStyle = "#9ca3af";
  ctx.font = "12px system-ui";
  data.forEach((d, i) => {
    if (i % 3 !== 0) return;
    const x = padding + i * stepX;
    ctx.fillText(new Date(d.date).toLocaleDateString(undefined, { month: "short", day: "numeric"}), x-18, h - 8);
  });
});
