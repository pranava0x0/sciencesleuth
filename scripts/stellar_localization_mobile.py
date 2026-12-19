"""Small, legible figures from the saved V630 pixels and validation counts."""
from pathlib import Path
import json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'rawdata/raw/new/stellar-localization'
ASSETS = ROOT / 'docs/assets'
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 12,
                     'axes.spines.top': False, 'axes.spines.right': False,
                     'figure.facecolor': '#fafbf9', 'axes.facecolor': '#fafbf9',
                     'text.color': '#202822', 'axes.labelcolor': '#202822'})
t = json.loads((DATA / 'target-result.json').read_text())
ti = next(i for i, row in enumerate(t['catalog']) if row['source_id'] == t['target_id'])
ni = next(i for i, row in enumerate(t['catalog']) if row['source_id'] == t['alternative_ids'][0])
d = np.load(DATA / 'dnb03373-target-fit.npz')
z, xx, yy, coords = [d[key] for key in ('data', 'xx', 'yy', 'coords')]
fig, ax = plt.subplots(figsize=(4.5, 4.5))
extent = [(xx.min() - .5 - coords[ti, 0]) * 1.44,
          (xx.max() + .5 - coords[ti, 0]) * 1.44,
          (yy.min() - .5 - coords[ti, 1]) * 1.44,
          (yy.max() + .5 - coords[ti, 1]) * 1.44]
ax.imshow(z, origin='lower', extent=extent, cmap='gray_r', interpolation='nearest',
          vmin=np.percentile(z, 5), vmax=np.percentile(z, 99))
ax.plot(0, 0, '+', color='#ff694a', ms=14, mew=2)
ax.annotate('V630', (0, 0), xytext=(-25, -23), textcoords='offset points',
            color='white', fontsize=13, bbox=dict(facecolor='#202822', alpha=.8, edgecolor='none', pad=3))
neighbor = (coords[ni] - coords[ti]) * 1.44
ax.plot(*neighbor, 'o', mfc='none', mec='#50d8ff', mew=2, ms=10)
ax.annotate('Nearest catalog star', neighbor, xytext=(-136, 30), textcoords='offset points',
            fontsize=11, color='white', arrowprops=dict(arrowstyle='-', color='#50d8ff'),
            bbox=dict(facecolor='#202822', alpha=.8, edgecolor='none', pad=3))
ax.plot([-24, -14], [-24, -24], color='white', lw=2)
ax.text(-19, -21, '10 arcseconds', color='white', fontsize=9, ha='center')
ax.set_axis_off(); fig.subplots_adjust(left=0, right=1, bottom=0, top=1)
fig.savefig(ASSETS / 'v630-dec14-closeup.png', dpi=180); plt.close(fig)

q = json.loads((DATA / 'injection-refit-symmetric-result.json').read_text())
values = [next(row for row in q['summary'] if row['source_id'] == sid)
          for sid in [t['target_id'], t['alternative_ids'][0]]]
fig, ax = plt.subplots(figsize=(5, 3.6))
for y, (label, row) in enumerate(zip(['Inserted at V630', 'Inserted at neighboring star'], values)):
    fraction = row['within5'] / row['cases'] * 100
    ax.barh(1-y, fraction, height=.26, color=['#275441', '#8a9f91'][y])
    ax.text(0, 1-y+.22, label, fontsize=11)
    ax.text(fraction+2, 1-y, f"{row['within5']}/{row['cases']}", va='center', fontsize=11)
ax.axvline(90, color='#a14e2d', ls='--', lw=1.4)
ax.text(89, 1.56, '90% required', ha='right', color='#a14e2d', fontsize=10)
ax.set(xlim=(0, 108), ylim=(-.4, 1.8), yticks=[], xticks=[0, 50, 100],
       xticklabels=['0%', '50%', '100%'], xlabel='Located within 5 arcseconds')
ax.spines['left'].set_visible(False);ax.spines['bottom'].set_color('#c8cec8')
ax.tick_params(axis='x', length=3, colors='#5b625d')
fig.subplots_adjust(left=.06, right=.97, top=.96, bottom=.18)
fig.savefig(ASSETS / 'v630-position-test.png', dpi=180);plt.close(fig)
