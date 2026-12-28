"""Public, case-scoped text availability checkpoint; no manual-review claim."""
import json
from dc_history_acquire import RAW,ROOT,write,now
j=json.loads((RAW/'bega/priority-2022-25-status.json').read_text())
out={k:j[k] for k in ['timezone','scope','coverage_rule','counts','errors','records','review_status']}
out['updated_at']=now();out['counts'].pop('new_ocr_pages_this_run',None)
out['limitations']=['The 66 selected catalog entries include 68 distinct PDF hashes and are not necessarily 66 distinct underlying enforcement cases.','Scope is catalog-dated 2022–25 dispositions and final/dismissal/ministerial orders in acquired BEGA publication families; 22 procedural notice/scheduling/service records are excluded.','Six quarterly reports and three advisory opinions selected by FINAL filenames in the initial broad queue are excluded from these final case counts.','Heuristic OCR queue completion does not prove flawless extraction, accessibility or manual substantive review. Blank OCR output may represent a blank page or recognition failure.','Report/settlement dates inside documents can differ from catalog dates.','No raw complaint spreadsheets, support-recipient names or individual financial-disclosure records are reproduced.']
out['reproduce']=['.venv-ocr/bin/python scripts/dc_history_bega_priority.py --inventory-only','python3 scripts/dc_history_bega_coverage.py']
write(ROOT/'docs/data/dc-bega-2022-25-text-coverage.json',out);print(out['counts'])
