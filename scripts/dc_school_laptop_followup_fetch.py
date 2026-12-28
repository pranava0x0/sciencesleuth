"""Acquire later school-laptop contracts to test the earlier approval finding."""
from pathlib import Path
import json,hashlib,datetime,sys,urllib.parse
sys.path.insert(0,str(Path(__file__).parent));from fetch_cases import fetch
R=Path('data/raw/new/history/school-laptops');R.mkdir(parents=True,exist_ok=True)
items=[('2025-invitation.pdf','https://dcps.dc.gov/sites/default/files/dc/sites/dcps/page_content/attachments/GAGA-2025-I-0142_Staff%20and%20Student%20Devices%20.pdf'),('2025-amendment.pdf','https://dcps.dc.gov/sites/default/files/dc/sites/dcps/page_content/attachments/GAGA-2025-I-0142_%20Amendment%20No.01_0.pdf'),('2025-student-staff.pdf','https://dcps.dc.gov/sites/default/files/dc/sites/dcps/page_content/attachments/GAGA-2025-C-0142%20MVS.pdf'),('2025-dunbar.pdf','https://dcps.dc.gov/sites/default/files/dc/sites/dcps/page_content/attachments/GAGA-2025-T-0233_Task%20Order_Dunbar%20HS_MVS_Fully%20Executed.pdf'),('2024-emergency-justification.pdf','https://dcps.dc.gov/sites/default/files/dc/sites/dcps/page_content/attachments/DF_Emergency%20contract_0.pdf'),('2024-emergency.pdf','https://dcps.dc.gov/sites/default/files/dc/sites/dcps/page_content/attachments/GAGA-2024-E-0478_MVS_Contract.pdf'),('CA26-0186.json','https://lims.dccouncil.gov/api/Search/GetLegislationDetails/CA26-0186')]
records=[]
existing=R/'CA26-0186.json'
if existing.exists():
 d=json.loads(existing.read_text())
 items += [(f"CA26-0186-{i}.pdf",'https://lims.dccouncil.gov'+r['url']) for i,r in enumerate(d['otherDocuments'])]
 items += [('CA26-0186-introduction.pdf','https://lims.dccouncil.gov'+d['legislationTextUrl'])]
for name,url in items:
 if name.startswith('CA26-0186-') and name.endswith('.pdf'):url=url.split('?')[0]
 p=R/name
 if not p.exists():
  try:p.write_bytes(fetch(url))
  except Exception as e:
   if '?' in url and url.endswith(tuple(str(i) for i in range(10))):
    original=url;url=url.split('?')[0]
    try:p.write_bytes(fetch(url));print(name,'downloaded without optional Id query',flush=True)
    except Exception as e2:records.append(dict(file=str(p),url=original,error=str(e),fallback_url=url,fallback_error=str(e2)));continue
   else:records.append(dict(file=str(p),url=url,error=str(e)));print(name,str(e),flush=True);continue
 records.append(dict(file=str(p),url=url,sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
(R/'manifest.json').write_text(json.dumps(dict(retrieved_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),records=records),indent=2))
print([(r['file'],Path(r['file']).stat().st_size if Path(r['file']).exists() else r.get('error')) for r in records])
