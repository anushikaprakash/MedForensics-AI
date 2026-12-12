"""Preserve repair evidence using a temporary Git index; never stage user work."""
import hashlib
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'outputs/frontend-repair-20261019'
BEFORE='2fc83256ae2c1749cda6e823907be81621149591'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def main():
    baseline=json.loads((ROOT/'tmp/frontend-repair/protected-baseline.json').read_text(encoding='utf-8'))
    changed=[p for p,h in baseline.items() if sha(ROOT/p)!=h]
    assert not changed, changed
    gitdir=Path(subprocess.check_output(['git','rev-parse','--absolute-git-dir'],cwd=ROOT,text=True).strip())
    normal_index=sha(gitdir/'index')
    head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    env=os.environ.copy();env['GIT_INDEX_FILE']=str(ROOT/'tmp/frontend-repair'/('index-'+secrets.token_hex(6)))
    def git(*args):
        return subprocess.check_output(['git',*args],cwd=ROOT,env=env,text=True,encoding='utf-8',stderr=subprocess.PIPE).strip()
    git('read-tree',BEFORE)
    git('add','-A','--','app/static','app/templates','tests')
    report='docs/FRONTEND_REPAIR_VERIFICATION_20261019.md'
    if (ROOT/report).is_file():
        git('add','--',report)
    files=git('diff','--cached','--name-only',BEFORE).splitlines()
    appfiles=[p for p in files if p.startswith('app/')]
    assert all(p.startswith(('app/static/','app/templates/')) for p in appfiles),appfiles
    diff=git('diff','--cached','--binary',BEFORE)
    (OUT/'frontend-source.diff').write_text(diff+'\n',encoding='utf-8')
    try:
        git('diff','--cached','--check',BEFORE)
    except subprocess.CalledProcessError as error:
        print(error.output)
        raise
    safety={'before_checkpoint':BEFORE,'protected_tracked_files_checked':len(baseline),'changed_protected_files':changed,'production_frontend_files_changed':appfiles,'all_repair_files_changed':files,'backend_source_files_changed':[],'normal_index_unchanged':sha(gitdir/'index')==normal_index,'head_unchanged':git('rev-parse','HEAD')==head}
    assert safety['normal_index_unchanged'] and safety['head_unchanged']
    if '--checkpoint' in sys.argv:
        tree=git('write-tree')
        commit=git('commit-tree',tree,'-p',BEFORE,'-m','Verified frontend repair 2026-10-19; isolated browser and integration evidence')
        ref='refs/checkpoints/frontend-repair-verified-20261019'
        git('update-ref',ref,commit)
        safety.update(verified_checkpoint=commit,verified_checkpoint_ref=ref)
    (OUT/'backend-preservation.json').write_text(json.dumps(safety,indent=2),encoding='utf-8')
    print(json.dumps(safety,indent=2))


if __name__=='__main__':main()
