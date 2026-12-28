"""Prepare a separate source-sanitized author binary; preserve active runs.

Disables unused reference/manual composition modes, including their hardcoded
example orders. Active mode2 algorithm and fixed parameters are unchanged.
"""
from pathlib import Path
import shutil,json,hashlib,difflib,datetime
ROOT=Path(__file__).resolve().parents[1];BASE=ROOT/'data/raw/new/shred-blind';SRC=BASE/'author-blind-src';DEST=BASE/'author-sanitized-src'
assert not DEST.exists(),'Existing sanitized source retained'
for folder in ['src','include','data']:shutil.copytree(SRC/folder,DEST/folder)
shutil.copyfile(SRC/'CMakeLists.txt',DEST/'CMakeLists.txt')
p=DEST/'src/solver/stripes_solver.cpp';old=p.read_text();start=old.index('        // 3\n        case Composition::GT:');end=old.index('        default:',start);new=old[:start]+'''        // Reference/manual modes are unavailable in the source-isolated port.
        case Composition::GT:
        case Composition::USER:
            cerr << "Reference/manual composition modes disabled in blind build." << endl;
            return false;

'''+old[end:];p.write_text(new)
(DEST/'sanitization.patch').write_text(''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile='initial-blind/src/solver/stripes_solver.cpp',tofile='sanitized/src/solver/stripes_solver.cpp')))
(DEST/'preparation.json').write_text(json.dumps(dict(created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),parent_preparation_sha256=hashlib.sha256((SRC/'preparation.json').read_bytes()).hexdigest(),source_commit='2ad2736cb11c369a79dd6b3bc545371974906ef6',change='Remove unused GT/USER branches including hardcoded manual example orders; mode2 algorithm unchanged.',files={str(f.relative_to(DEST)):hashlib.sha256(f.read_bytes()).hexdigest() for f in DEST.rglob('*') if f.is_file()}),indent=2)+'\n');print(DEST)
