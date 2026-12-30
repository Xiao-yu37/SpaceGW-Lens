function finite(value) {
  return value !== null && value !== undefined && String(value).trim() !== '' && isFinite(Number(value));
}

function number(value, digits) {
  if (!finite(value)) {
    return '—';
  }
  const n = Number(value);
  const d = digits === undefined ? 2 : digits;
  if (Math.abs(n) !== 0 && (Math.abs(n) < 0.001 || Math.abs(n) >= 100000)) {
    return n.toExponential(d);
  }
  const fixed = n.toFixed(d);
  return fixed.indexOf('.') >= 0 ? fixed.replace(/\.?0+$/, '') : fixed;
}

function scientific(value, digits) {
  if (!finite(value)) {
    return '—';
  }
  return Number(value).toExponential(digits === undefined ? 3 : digits);
}

function seconds(value) {
  if (!finite(value)) {
    return '—';
  }
  const n = Number(value);
  if (n >= 3600) {
    return `${(n / 3600).toFixed(2)} h`;
  }
  if (n >= 60) {
    return `${(n / 60).toFixed(2)} min`;
  }
  return `${n.toFixed(2)} s`;
}

function timeLabel(date) {
  const d = date || new Date();
  const pad = (v) => (v < 10 ? `0${v}` : `${v}`);
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

module.exports = {
  finite,
  number,
  scientific,
  seconds,
  timeLabel
};
