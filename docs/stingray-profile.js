'use strict';

async function showNitrogenProfiles() {
  const response = await fetch('data/evidence-updates.json');
  if (!response.ok) throw new Error('Profile data unavailable');
  const {stingray} = await response.json();

  for (const line of stingray.lines) {
    const canvas = document.getElementById(line.wavelength < 1240 ? 'nv-1238' : 'nv-1242');
    const pen = canvas.getContext('2d');
    if (!pen) continue;
    pen.scale(2, 2);
    const x = velocity => 35 + (velocity + 420) * 402 / 840;
    const y = flux => 112 - (flux - 0.5) * 154;
    pen.font = '15px system-ui';
    pen.textBaseline = 'middle';
    pen.fillStyle = '#ece8f5';
    for (const [start, end] of [[-420, -120], [120, 420]]) {
      pen.fillRect(x(start), 10, x(end) - x(start), 102);
    }
    for (const flux of [0.5, 0.75, 1]) {
      pen.fillStyle = '#413a4d';
      pen.textAlign = 'right';
      pen.fillText(String(flux), 30, y(flux));
      pen.fillStyle = '#c3bacc';
      pen.fillRect(35, y(flux), 402, 1);
    }
    pen.fillStyle = '#413a4d';
    pen.textAlign = 'center';
    for (const velocity of [-300, 0, 300]) pen.fillText(String(velocity), x(velocity), 129);
    pen.textAlign = 'right';
    pen.fillText('km/s', 438, 129);

    for (const [key, color, dash] of [['earlier', '#575466', [5, 4]], ['later', '#51467e', []]]) {
      pen.strokeStyle = color;
      pen.lineWidth = 2.8;
      pen.setLineDash(dash);
      for (const offset of [0, 30]) {
        pen.beginPath();
        stingray.velocityKmS.slice(offset, offset + 30).forEach((velocity, index) => {
          const px = x(velocity);
          const py = y(line[key][offset + index]);
          if (index === 0) pen.moveTo(px, py);
          else pen.lineTo(px, py);
        });
        pen.stroke();
      }
    }
    canvas.hidden = false;
  }
}

showNitrogenProfiles().catch(() => {
  // The contrasts, source links and data download stay visible if plotting fails.
});
