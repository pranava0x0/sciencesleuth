"""Retrieve CC0 Met papyrus photographs through links exposed by object pages.

Files are cached and hashed. Downloaded main-image derivatives are1200px;
this script makes no native-resolution or complete reverse-coverage claim.
"""
from pathlib import Path
from urllib.request import urlopen
from PIL import Image
import json,hashlib,datetime
BASE=Path(__file__).resolve().parents[1]/'data/raw/new/shred-met';BASE.mkdir(exist_ok=True)
OBJECTS={565440:dict(accession='22.3.526a–p',title='Meketre papyrus',date='ca.1981–1975 BCE',provenance='Thebes, Southern Asasif, Tomb of Meketre TT280; MMA excavations1919–20; accession1922.',images=[1217094,1221560]),475004:dict(accession='14.1.534',title='Papyrus Fragment of a Letter and Grain Account',date='580–640 CE',provenance='Thebes, Byzantine Egypt; Rogers Fund1914.',images=[964891,964892]),546511:dict(accession='15.3.1136',title='Nine fragments of hieratic text',date='ca.1981–1640 BCE',provenance='Lisht North, Pyramid Temple of Amenemhat I, temple-area debris; MMA excavations; Rogers Fund1915.',images=[1213723,1213724]),546512:dict(accession='15.3.1137',title='Seven papyrus fragments',date='ca.1981–1640 BCE',provenance='Lisht North, Pyramid Temple of Amenemhat I, temple-area debris; MMA excavations1915–16; Rogers Fund1915.',images=[1213726,1213725])}
records=[]
for obj,metadata in OBJECTS.items():
 for img in metadata['images']:
  url=f'https://collectionapi.metmuseum.org/api/collection/v1/iiif/{obj}/{img}/main-image';p=BASE/f'{obj}-{img}.jpg'
  if not p.exists():p.write_bytes(urlopen(url,timeout=60).read())
  records.append(dict(object_id=obj,image_id=img,object_page=f'https://www.metmuseum.org/art/collection/search/{obj}',url=url,file=p.name,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),actual_image_dimensions=list(Image.open(p).size)))
(BASE/'source-metadata.json').write_text(json.dumps(dict(recorded_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),objects=OBJECTS,photographs=records,rights='Object pages mark these images Public Domain. Met Open Access makes public-domain images available underCC0 for unrestricted use.',rights_source='https://www.metmuseum.org/hubs/open-access',research_question='Can any clearly isolated Meketre source patches support a direct physical join independently corroborated by visible fibers/ink? The reference record does not specify pairwise placements.',historical_limit='Met considers original context unresolved and tentatively suggests an account from surviving words; no newly recovered reading claimed.',photo_limit='These are1200px main-image derivatives. Alternate photos show only subsets; complete recto/verso coverage is not established.'),indent=2)+'\n')
print('Verified cached files:',len(records))
