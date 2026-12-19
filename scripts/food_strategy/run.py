"""Local reproduction, read-only checks, and packaging for the six-stage study."""
from pathlib import Path
import argparse, subprocess, os, sys, hashlib, json, zipfile, platform
from importlib.metadata import version

SCRIPTS=Path(__file__).resolve().parent
ROOT=SCRIPTS.parents[1]
OUT=ROOT/"outputs/food_strategy"
MANIFEST=OUT/"manifest.json"
STUDY=["baseline_audit","theory_examples","games","controls","route_floor","variants maize","variants soy",
       "extension","checks","routes","compare","detail","history_check","supplement"]
PRESENT=["explorer","report"]


def execute(job):
    name,*args=job.split()
    print(f"\n> {job}",flush=True)
    env=dict(os.environ,PYTHONUTF8="1",MKL_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1")
    subprocess.run([sys.executable,"-B",str(SCRIPTS/(name+".py")),*args],cwd=ROOT,env=env,check=True)


def files():
    return sorted([*SCRIPTS.glob("*.py"),*(p for p in OUT.iterdir() if p.is_file() and p!=MANIFEST
              and p.suffix in {".md",".csv",".parquet",".json",".html"})])


def digest(path):
    with path.open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()


def freeze():
    payload={"python":platform.python_version(),"environment":{key:version(key) for key in
             ["numpy","pandas","scipy","pyarrow","markdown-it-py","mdit-py-plugins","beautifulsoup4"]},
             "commands": STUDY+PRESENT+["verify"],
             "design":{"window":10,"cut":.2,"fresh":.5,"route":.1,"budget":.1,"sample_seed":821,
                       "kernel_seed":42,"loss_tolerance":1e-10,"base_year":2013},
             "repository_inputs":{key:digest(ROOT/key) for key in
                ["scripts/food/network_model.py","papers/catalog.csv",
                 "data/fabio_2013/input/country-index.csv","data/fabio_2013/input/item-index.csv"]},
             "sha256":{p.relative_to(ROOT).as_posix():digest(p) for p in files()}}
    MANIFEST.write_text(json.dumps(payload,ensure_ascii=False,indent=2)+"\n",encoding="utf8")


def integrity():
    payload=json.loads(MANIFEST.read_text(encoding="utf8"))
    hashes=payload["sha256"]
    for rel,expected in hashes.items():
        if digest(ROOT/rel)!=expected: raise ValueError("Changed file: "+rel)
    print(f"OK: {len(hashes)} study files match manifest.json.", flush=True)


def package():
    archive=OUT.parent/"food_strategy_bundle.zip"
    inputs=json.loads(MANIFEST.read_text(encoding="utf8"))["sha256"]
    with zipfile.ZipFile(archive,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=5) as z:
        for p in [MANIFEST]+[ROOT/key for key in inputs]:
            z.write(p,p.relative_to(ROOT).as_posix(),
                    compress_type=zipfile.ZIP_STORED if p.suffix==".parquet" else zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(archive) as z:
        if len(z.namelist())!=len(inputs)+1 or z.testzip() is not None:
            raise ValueError("Archive integrity failed")
    print("Archive verified:",archive,archive.stat().st_size)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group()
    group.add_argument("--verify",action="store_true",help="Verify frozen outputs and hashes without rewriting anything.")
    group.add_argument("--render",action="store_true",help="Verify numerical outputs, rebuild the two HTML pages and refresh hashes.")
    group.add_argument("--all",action="store_true",help="Re-run repository-dependent study, verify it and rebuild pages.")
    parser.add_argument("--bundle",action="store_true",help="Also create a local ZIP of the study and its code.")
    args=parser.parse_args()
    if args.all:
        for job in STUDY: execute(job)
    execute("verify")
    if args.render or args.all:
        for job in PRESENT: execute(job)
        freeze()
    integrity()
    if args.bundle: package()


if __name__=="__main__":main()

