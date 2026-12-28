"""Record compiled-source reference isolation for the separate sanitized port."""
from pathlib import Path
import json,hashlib,subprocess,datetime,re
B=Path(__file__).resolve().parents[1]/'data/raw/new/shred-blind';S=B/'author-sanitized-src';binary=B/'author-sanitized-build/solver'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
compiled=sorted((S/'src/solver').glob('*.cpp'))+[S/'src/utils.cpp'];files={str(p.relative_to(S)):sha(p) for p in compiled};forbidden=[]
for p in compiled:
 for n,line in enumerate(p.read_text().splitlines(),1):
  if 'order.txt' in line or 'ifstream' in line:forbidden.append(dict(file=str(p.relative_to(S)),line=n,text=line))
assert not forbidden,'Compiled solver still contains a file-read/reference path'
solver=(S/'src/solver/stripes_solver.cpp').read_text();assert 'case Composition::USER:\n            cerr << "Reference/manual composition modes disabled in blind build."' in solver
assert solver.count('gt_order =')==1 and 'gt_order = vector<int>(stripes_n, -1);' in solver
binary_strings=subprocess.check_output(['strings',str(binary)],text=True);assert 'order.txt' not in binary_strings
r=dict(created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),binary_sha256=sha(binary),cmake_sha256=sha(S/'CMakeLists.txt'),compiled_translation_units=files,source_file_read_matches=forbidden,binary_contains_order_txt=False,manual_and_reference_modes='Explicitly return false; hardcoded manual example branches removed.',dummy_ground_truth='Only initialized to−1; remaining inactive diagnostic comparisons do not select candidates.',excluded_unlinked_tools='src/debug_tool.cpp and src/generator files contain order-file utilities but are not compiled or linked by this CMake target.',scope='Source/read-path audit, not a claim of exact2019runtime reproduction or pristine experimental holdout. General English OCR model only; no historical answers in runtime inputs.')
(B/'author-sanitized-src/isolation-audit.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2))
