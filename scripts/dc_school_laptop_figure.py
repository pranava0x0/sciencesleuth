"""Draw dates reported in the original solicitation, amendment and Council packet."""
from pathlib import Path
R=Path('docs/assets')
head='<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="t d"'
colors='style="font-family:Arial,sans-serif;color:#21352c"'
mobile=f'''{head} viewBox="0 0 380 350" {colors}><title id="t">Eight days from advertisement to deadline</title><desc id="d">March16newspaper advertisement,March17invitation issued,March20specifications changed with deadline unchanged,March24deadline and one bid. Dates in2025.</desc><rect width="380" height="350" rx="8" fill="#edf2ed"/><text x="22" y="33" font-size="20" fill="#203a2c">School laptops · March 2025</text><path d="M44 65V274" stroke="#8ba79a" stroke-width="3"/>
'''
for y,day,line1,line2 in [(76,'16','Newspaper advertisement','Reported in the Council packet'),(138,'17','Invitation issued','Bids due March 24'),(200,'20','Specifications changed','Deadline not extended'),(262,'24','Bidding closed','One bid received')]:
 mobile+=f'<circle cx="44" cy="{y}" r="18" fill="#285e47"/><text x="44" y="{y+6}" text-anchor="middle" font-size="17" fill="white">{day}</text><text x="77" y="{y-3}" font-size="17" fill="#203a2c">{line1}</text><text x="77" y="{y+19}" font-size="13" fill="#52665a">{line2}</text>'
mobile+='<text x="22" y="320" font-size="15" fill="#203a2c">Written deadline exception: not yet located</text></svg>'
(R/'dc-laptop-notice-mobile.svg').write_text(mobile)
desktop=f'''{head} viewBox="0 0 900 235" {colors}><title id="t">The2025school-laptop bidding window</title><desc id="d">Eight elapsed days between the reported newspaper advertisement and bidding deadline; one bid received.</desc><rect width="900" height="235" rx="8" fill="#edf2ed"/><text x="28" y="36" font-size="23" fill="#203a2c">Eight days from advertisement to deadline</text><path d="M82 93H792" stroke="#8ba79a" stroke-width="3"/>
'''
for x,day,line1,line2 in [(82,'Mar 16','Newspaper ad','Council packet’s date'),(300,'Mar 17','Invitation issued','Bids due March 24'),(544,'Mar 20','Specifications changed','Deadline unchanged'),(792,'Mar 24','Bidding closed','One bid received')]:
 desktop+=f'<circle cx="{x}" cy="93" r="7" fill="#285e47"/><text x="{x}" y="76" text-anchor="middle" font-size="18" fill="#203a2c">{day}</text><text x="{x}" y="130" text-anchor="middle" font-size="17" fill="#203a2c">{line1}</text><text x="{x}" y="154" text-anchor="middle" font-size="14" fill="#52665a">{line2}</text>'
desktop+='<text x="28" y="204" font-size="17" fill="#203a2c">2025 · Written authorization for the shorter deadline has not yet been located.</text></svg>'
(R/'dc-laptop-notice.svg').write_text(desktop)
