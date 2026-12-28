"""Prepare local author-code run with ground-truth input removed.

Does not distribute author source. Fetch pinned upstream separately. Patches only
build portability, deterministic sampling, and removal of ground-truth reads/
colored scoring overlays. Algorithm/rates remain upstream defaults or README.
"""
from pathlib import Path
import shutil,hashlib,json,subprocess,difflib
ROOT=Path(__file__).resolve().parents[1];BASE=ROOT/'data/raw/new/shred-blind';SRC=BASE/'author-code';DEST=BASE/'author-blind-src';PREFIX=ROOT/'.venv-shred-author'
assert subprocess.check_output(['git','-C',str(SRC),'rev-parse','HEAD'],text=True).strip()=='2ad2736cb11c369a79dd6b3bc545371974906ef6'
for folder in ['src','include']:
 shutil.copytree(SRC/folder,DEST/folder,dirs_exist_ok=True)
(DEST/'data/tesseract_model').mkdir(parents=True,exist_ok=True)
shutil.copy2(SRC/'data/tesseract_model/eng.traineddata',DEST/'data/tesseract_model/eng.traineddata')
p=DEST/'src/solver/stripes_solver.cpp';old=p.read_text();s=old
start=s.index('    // Read ground truth order.');end=s.index('    // Import stripes.',start)
s=s[:start]+'''    // BLIND RUN: no answer-key file is opened. Dummy values only disable
    // upstream diagnostic comparisons; they do not influence candidate choices.
    gt_order = vector<int>(stripes_n, -1);

'''+s[end:]
s=s.replace('random_device rand_device;\n    default_random_engine rand_engine(rand_device());','static default_random_engine rand_engine(20261218);')
# Disable answer-colored output and internal scores; external scorer is separate.
for name,nextname in [('add_seams','add_colorbar'),('add_colorbar','save_result')]:
 start=s.index('cv::Mat StripesSolver::'+name);body=s.index('{',start);end=s.index(('cv::Mat' if nextname=='add_colorbar' else 'void')+' StripesSolver::'+nextname,body)
 s=s[:body]+'''{ return img.clone(); }

'''+s[end:]
p.write_text(s)
(DEST/'blind.patch').write_text(''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True),fromfile='upstream/src/solver/stripes_solver.cpp',tofile='blind/src/solver/stripes_solver.cpp')))
# Modern portable CMake, solver only, no source algorithm changes.
(DEST/'CMakeLists.txt').write_text('''cmake_minimum_required(VERSION 3.15)
project(SHRED_BLIND LANGUAGES CXX)
set(CMAKE_CXX_STANDARD 11)
find_package(OpenCV REQUIRED)
include_directories(include ${OpenCV_INCLUDE_DIRS} "'''+str(PREFIX)+'''/include")
link_directories("'''+str(PREFIX)+'''/lib")
file(GLOB SOLVER_SRC src/solver/*.cpp)
add_executable(solver ${SOLVER_SRC} src/utils.cpp)
target_compile_options(solver PRIVATE -Xpreprocessor -fopenmp)
target_link_libraries(solver ${OpenCV_LIBRARIES} tesseract omp)
''')
manifest=dict(upstream_commit='2ad2736cb11c369a79dd6b3bc545371974906ef6',source_url='https://github.com/xmlyqing00/DocReassembly',changes=['Remove constructor order.txt input; use dummy -1 vector for unused diagnostics','Disable answer-colored overlays/internal scores','Seed stochastic sequence sampler20261218','Use modern local-prefix CMake and OpenCV/Tesseract/OpenMP'],files={str(p.relative_to(DEST)):hashlib.sha256(p.read_bytes()).hexdigest() for p in DEST.rglob('*') if p.is_file()})
(DEST/'preparation.json').write_text(json.dumps(manifest,indent=2)+'\n');print(DEST)
