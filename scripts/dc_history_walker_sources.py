"""Acquire later Walker adjudication and original official project context."""
from pypdf import PdfReader
from dc_history_acquire import get,write
SOURCES=[('bega/walker-dcca-2024.pdf','https://www.dccourts.gov/sites/default/files/2024-02/Walker%20v.%20D.C.%20DOES%2021-CV-0275.pdf'),('bega/walker-dgs-buildout.html','https://dgs.dc.gov/page/office-administrative-hearings-build-out-project'),('bega/walker-oah-fy2011-par.pdf','https://oca.dc.gov/sites/default/files/dc/sites/oca/publication/attachments/OAH_FY11PAR.pdf')]
def main():
 for name,url in SOURCES:
  p=get(name,url)
  if p.suffix=='.pdf':
   pages=[{'page':i+1,'text':x.extract_text() or ''} for i,x in enumerate(PdfReader(p).pages)];write(p.with_suffix('.pages.json'),pages);p.with_suffix('.txt').write_text('\n'.join(f'PAGE {x["page"]}\n{x["text"]}' for x in pages));print(name,len(pages),'pages')
  else:print(name,p.stat().st_size,'bytes')
if __name__=='__main__':main()
