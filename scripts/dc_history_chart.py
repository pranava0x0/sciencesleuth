"""Plot source coverage; counts are distinct full PO IDs within each calendar year."""
import json
from pathlib import Path
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
rows=json.loads(Path('docs/data/dc-history-coverage.json').read_text())['pass']['years']
years=[r['year'] for r in rows];counts=[r['unique_po_numbers'] for r in rows]
fig,ax=plt.subplots(figsize=(9,3.1),facecolor='#f8faf7');ax.set_facecolor('#f8faf7')
ax.bar(years,counts,color=['#a5b5ac' if y in [2012,2026] else '#285c45' for y in years],width=.75)
ax.set_xticks([2012,2015,2018,2021,2024,2026]);ax.set_yticks([0,10000,20000],['0','10,000','20,000']);ax.tick_params(length=0,labelsize=11)
ax.spines[['top','right','left']].set_visible(False);ax.spines['bottom'].set_color('#b5c1b9');ax.grid(axis='y',alpha=.2);ax.set_axisbelow(True)
ax.set_ylabel('PO identifiers',fontsize=11);fig.tight_layout();fig.savefig('docs/assets/dc-historical-orders.svg')
