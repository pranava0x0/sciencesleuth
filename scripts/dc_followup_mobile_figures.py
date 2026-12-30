"""Render compact, readable SVG versions of three DC evidence summaries."""
from pathlib import Path
from html import escape
D=Path(__file__).resolve().parents[1]/'docs'
def svg(name,height,items):
 s=[f'<svg xmlns="http://www.w3.org/2000/svg" width="440" height="{height}" viewBox="0 0 440 {height}" role="img"><rect width="440" height="{height}" fill="#edf1e9"/>']
 for y,text,size,bold,color in items:s.append(f'<text x="24" y="{y}" font-family="Arial,sans-serif" font-size="{size}" font-weight="{700 if bold else 400}" fill="{color}">{escape(text)}</text>')
 s.append('</svg>');(D/'assets'/f'{name}-mobile.svg').write_text(''.join(s)+'\n')
g='#19382a';b='#6e432c'
svg('dc-employee-vendor',340,[(35,'2022 · PO665063',18,True,g),(83,'$62,000 paid',34,True,g),(118,'Three matched vouchers',19,False,g),(183,'2023 · PO686077',18,True,b),(226,'$30,656.67 rejected',29,True,b),(261,'$9,990 supplies + $20,666.67 services',18,False,g),(309,'Later order version: $0',20,False,g)])
svg('dc-school-insurance',390,[(37,'Eliot-Hine · 2018 contract',23,True,g),(84,'1.5% × Direct Work',31,False,g),(155,'Burroughs · signed 2024',23,True,g),(190,'Advance approval; agreed rate',20,False,g),(222,'Cost-benefit analysis required',20,False,g),(291,'Chisholm · signed 2026',23,True,g),(326,'Same approval and pricing terms',20,False,g),(368,'Terms, not verified billing.',17,False,g)])
svg('dc-overlapping-jobs',380,[(35,'APR 2020–DEC 2022',17,False,g),(72,'33 months of overlapping jobs',23,True,g),(104,'DOES + CJCC contractor',20,False,g),(165,'FEB 2024',17,False,g),(202,'$165,000 civil fine',27,True,g),(263,'JAN 2026',17,False,g),(300,'Collection case reported open',23,True,g),(345,'Current balance not established',19,False,g)])
for page,name in [('dc-employee-vendor.html','dc-employee-vendor'),('dc-school-contracts.html','dc-school-insurance'),('dc-overlapping-jobs.html','dc-overlapping-jobs')]:
 p=D/page;s=p.read_text();s=s.replace('</head>','<style>.case figure{max-width:600px}</style></head>') if '.case figure{max-width:600px}' not in s else s
 start=s.index('<img src="assets/'+name+'.svg"');end=s.index('>',start)+1;img=s[start:end]
 if '<picture>' not in s:s=s[:start]+f'<picture><source media="(max-width:600px)" srcset="assets/{name}-mobile.svg">'+img+'</picture>'+s[end:]
 p.write_text(s)
