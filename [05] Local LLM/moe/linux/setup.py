"""Install a self-contained, user-owned RX 9070 runtime."""
import argparse, fcntl, hashlib, json, os, re, shlex, shutil, subprocess, sys, tempfile
from pathlib import Path

here=Path(__file__).resolve().parent
root=Path(os.environ.get('LLMS_ROOT',Path.home()/'llms')).expanduser().absolute()
var=root/'.local'
model=root/'models/Qwen4-35B-A3B'
engine=root/'runtime/llama.cpp'
config=root/'config/server.json'
repo='https://github.com/ggml-org/llama.cpp'
hf='https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/resolve/3260a77d6f04ad2a5b227b1915b6a1d148140fad/UD-IQ4_XS'
shards=[
 ('Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf',20516282464,'9ac1d6d207656af457571f7acd06896f0af1a71c40cd14ea1c99d2c1d2bd1832'),
 ('Qwen4-35B-A3B-UD-IQ4_XS-00002-of-00002.gguf',11520258240,'419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4')]
# Pinned fallback for --offline builds (stable release v1.2.0 -> b13368).
pinned=('b13368','7b923e60af99239b876f33c192b736623ab573cf',2773807,'9b8560c2acd252181c10924d99081cd85c529106b3fd5c9ee27090ab4544fd1a')
curl=['curl','-fsSL','--proto','=https','--retry','4','--retry-all-errors']

def run(*cmd,**kwargs):
    print('+',shlex.join(map(str,cmd)),flush=True)
    subprocess.run(cmd,check=True,**kwargs)

def api_json(url):
    return json.loads(subprocess.check_output([*curl,'--compressed',url]))

def resolve_stable():
    """Return the latest non-prerelease, non-draft GitHub release mapped to its b-tag UI asset."""
    stable=api_json('https://api.github.com/repos/ggml-org/llama.cpp/releases/latest')
    if stable.get('draft') or stable.get('prerelease'):
        raise ValueError('GitHub latest release is not a stable release.')
    stable_tag=stable['tag_name']
    if not re.fullmatch(r'v?[0-9]+\.[0-9]+\.[0-9]+',stable_tag):
        raise ValueError(f'Unexpected stable release tag: {stable_tag}')
    marker=next((a for a in stable.get('assets',[]) if a['name']=='nightly-tag.txt'),None)
    if not marker:
        raise ValueError(f'Stable release {stable_tag} is missing nightly-tag.txt.')
    raw=subprocess.check_output([*curl,marker['browser_download_url']])
    digest=marker.get('digest') or ''
    if re.fullmatch('sha256:[a-f0-9]{64}',digest) and hashlib.sha256(raw).hexdigest()!=digest[7:]:
        raise ValueError(f'SHA-256 mismatch for {stable_tag} nightly-tag.txt.')
    tag=raw.decode().strip()
    if not re.fullmatch(r'b[0-9]+',tag):
        raise ValueError(f'Unexpected build tag in {stable_tag} nightly-tag.txt: {tag}')
    build_rel=api_json(f'https://api.github.com/repos/ggml-org/llama.cpp/releases/tags/{tag}')
    if build_rel.get('draft'):
        raise ValueError(f'Mapped build release {tag} is a draft.')
    commit=build_rel.get('target_commitish') if re.fullmatch(r'[a-f0-9]{40}',build_rel.get('target_commitish') or '') else None
    stable_commit=stable.get('target_commitish') if re.fullmatch(r'[a-f0-9]{40}',stable.get('target_commitish') or '') else None
    if stable_commit and commit and commit!=stable_commit:
        raise ValueError(f'Commit mismatch between {stable_tag} ({stable_commit}) and {tag} ({commit}).')
    for asset in build_rel.get('assets',[]):
        adigest=asset.get('digest') or ''
        if asset['name']==f'llama-{tag}-ui.tar.gz' and re.fullmatch('sha256:[a-f0-9]{64}',adigest):
            return (tag,commit or stable_commit,asset['size'],adigest[7:])
    raise ValueError(f'No verified UI archive with SHA-256 digest for {stable_tag} ({tag}).')

def release(offline):
    return pinned if offline else resolve_stable()

def verify(file,size,digest):
    print('Checking',file,flush=True)
    if file.is_symlink() or not file.is_file() or file.stat().st_size!=size:
        raise ValueError(f'Missing, linked or wrong size: {file}')
    with file.open('rb') as stream:
        actual=subprocess.check_output(['sha256sum'],stdin=stream).split()[0].decode()
    if actual!=digest:raise ValueError(f'SHA-256 mismatch: {file}. Review it before retrying.')

def fetch(file,size,digest,url=None,source=None):
    if file.exists() or file.is_symlink():
        verify(file,size,digest)
        return
    if not source and not url:raise ValueError(f'Missing {file}')
    partial=file.with_suffix(file.suffix+'.part')
    if partial.is_symlink():raise ValueError(f'Refusing linked file {partial}')
    if source:
        if not source.is_file() or source.stat().st_size!=size:raise ValueError(f'Check input {source}')
        with tempfile.TemporaryDirectory(dir=file.parent) as tmp:
            copy=Path(tmp)/file.name
            shutil.copyfile(source,copy)
            verify(copy,size,digest)
            copy.rename(file)
        return
    if not partial.exists() or partial.stat().st_size<size:
        run(*curl,'--show-error','--continue-at','-','--output',partial,url)
    verify(partial,size,digest)
    partial.rename(file)

def shard(folder,name):
    normal=folder/name
    legacy=folder/name.replace('IQ4_XS','IQ3_XXS')
    if '00002-of' in name and not normal.exists() and legacy.is_file():return legacy
    return normal

def build(stage,version,offline):
    tag,commit,size,digest=version
    work=var/'builds'/tag
    work.mkdir(parents=True,exist_ok=True)
    src=work/'src'
    if not src.exists() and not offline:run('git','clone','--depth','1','--branch',tag,repo+'.git',src)
    git=['git','-C',str(src)]
    head=subprocess.check_output([*git,'rev-parse','HEAD'],text=True).strip()
    if (commit and head!=commit) or subprocess.check_output([*git,'status','--porcelain']):
        raise ValueError(f'Unexpected or edited source in {src}')
    archive=var/'cache'/f'llama-{tag}-ui.tar.gz'
    fetch(archive,size,digest,None if offline else f'{repo}/releases/download/{tag}/{archive.name}')
    ui=stage/'ui'
    ui.mkdir()
    run('tar','-xzf',archive,'--strip-components=1','-C',ui)
    if any(p.is_symlink() for p in ui.rglob('*')):raise ValueError('Unexpected link in UI archive')
    if not (ui/'index.html').is_file():raise ValueError('Expected UI index.html')
    run('bash',here/'build.sh',work,tag)
    out=stage/'bin'
    out.mkdir()
    for f in (work/'build-gfx1201/bin').iterdir():
        if f.name=='llama-server' or '.so' in f.name:
            shutil.copy2(f,out/f.name)
    local=dict(os.environ,LD_LIBRARY_PATH=str(out)+':/opt/rocm/lib')
    server=out/'llama-server'
    run(server,'--version',env=local)
    devices=subprocess.check_output([server,'--list-devices'],stderr=subprocess.STDOUT,text=True,env=local)
    print(devices)
    if not re.search(r'ROCm0:.*RX 9070',devices):raise ValueError('Expected RX 9070 on ROCm0')
    helptext=subprocess.check_output([server,'--help'],text=True,env=local)
    for flag in ('--n-cpu-moe','--spec-draft-n-max','--lazy-mode','--load-mode','--ctx-checkpoints','--lora','--ple','--cors-origins'):
        if flag not in helptext:raise ValueError('Incompatible server, missing '+flag)
    (stage/'version.json').write_text(json.dumps(dict(tag=tag,commit=head))+'\n')
    for name in ('start-qwen4.sh','memory_guard.py'):
        shutil.copy2(here/name,stage/name)

def activate(stage):
    ai=root/'bin/ai'
    backup=var/'backups/llama.cpp'
    if engine.exists() and not (engine/'version.json').is_file():raise ValueError(f'Unmanaged directory {engine}')
    if ai.exists() and not engine.exists():raise ValueError(f'Unmanaged command {ai}')
    if engine.exists():
        if not ai.is_file() or ai.is_symlink():raise ValueError('Expected an installed ai command')
        if backup.exists():
            if not (backup/'version.json').is_file():raise ValueError('Unexpected backup directory')
            shutil.rmtree(backup)
        shutil.copy2(ai,engine/'ai')
        engine.rename(backup)
    try:
        stage.rename(engine)
        shutil.copy2(here/'ai',engine/'ai.new')
        (engine/'ai.new').replace(ai)
    except BaseException:
        if engine.exists():engine.rename(stage)
        if backup.exists():backup.rename(engine)
        raise

def rollback():
    backup=var/'backups/llama.cpp'
    ai=root/'bin/ai'
    if not all(p.is_file() for p in (engine/'version.json',backup/'version.json',backup/'ai',ai)):
        raise ValueError('No complete runtime backup')
    with tempfile.TemporaryDirectory(dir=var/'tmp') as temp:
        saved=Path(temp)/'current'
        shutil.copy2(ai,engine/'ai')
        engine.rename(saved)
        try:
            backup.rename(engine)
            shutil.copy2(engine/'ai',engine/'ai.new')
            (engine/'ai.new').replace(ai)
        except BaseException:
            if engine.exists():engine.rename(backup)
            saved.rename(engine)
            raise
        saved.rename(backup)
    print('Restored', (engine/'version.json').read_text().strip())

def shell():
    rc=Path.home()/'.bashrc'
    if rc.is_symlink() or root!=Path.home()/'llms':
        print('Bash untouched. Add to PATH:',root/'bin')
        return
    line='export PATH="$HOME/llms/bin:$PATH"'
    if rc.exists() and line in rc.read_text().splitlines():return
    if rc.exists():shutil.copy2(rc,var/'backups/bashrc.before')
    with rc.open('a') as f:f.write('\n# Local inference commands\n'+line+'\n')

def main():
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--import',dest='source',type=Path,metavar='DIR')
    mode.add_argument('--download',action='store_true')
    mode.add_argument('--check',action='store_true')
    mode.add_argument('--rollback',action='store_true')
    mode.add_argument('--update',action='store_true')
    parser.add_argument('--offline',action='store_true')
    parser.add_argument('--dry-run',action='store_true')
    a=parser.parse_args()
    missing=[s for s in shards if not shard(model,s[0]).is_file()]
    print('RX 9070 · HIP gfx1201 ·',root,'·', pinned[0]+' (offline)' if a.offline else 'latest stable release')
    if missing:
        print('Missing weights: %.2f GB'%(sum(s[1] for s in missing)/1e9))
    else:
        print('Model weights: Found both GGUF shards')
        print('Download required: 0.00 GB')
    if a.dry_run:
        if missing:print('Import from',a.source or 'existing weights or Hugging Face')
        print('Runtime:',engine,'· command:',root/'bin/ai')
        return
    if a.check:
        for name,size,digest in shards:verify(shard(model,name),size,digest)
        run(root/'bin/ai','check')
        return
    if os.geteuid()==0:raise ValueError('Run as your regular user.')
    var.mkdir(parents=True,exist_ok=True)
    lock=(var/'setup.lock').open('a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    if (var/'server.json').is_file():
        record=json.loads((var/'server.json').read_text())
        proc=Path('/proc')/str(record['pid'])
        try:
            if (proc/'stat').read_text().split()[21]==record['start']:
                raise ValueError('Stop the managed server with ai stop before replacing the engine.')
        except FileNotFoundError:pass
    if a.rollback:return rollback()
    if (root/'bin/ai').is_symlink() or engine.is_symlink():raise ValueError('Refusing a linked installation')
    if config.exists():json.loads(config.read_text())
    if not (here/'ai').is_file():raise ValueError('Missing launcher')
    if not os.access('/dev/kfd',os.R_OK|os.W_OK) or not any(os.access(f,os.R_OK|os.W_OK) for f in Path('/dev/dri').glob('renderD*')):
        raise ValueError('Need access to /dev/kfd and a render node. Check ROCm and reboot after kernel upgrades.')
    if 'gfx1201' not in subprocess.check_output(['/opt/rocm/bin/rocm_agent_enumerator'],text=True).split():
        raise ValueError('Expected gfx1201')
    run(sys.executable,'-B',here/'memory_guard.py','--check')
    version=release(a.offline)
    print('Selected stable llama.cpp build',version[0],flush=True)
    if missing and not (a.source or a.download or a.offline):
        choice=input('1. Download verified weights from Hugging Face\n2. Copy existing weights\nChoice [1]: ').strip()
        if choice=='2':
            folder=input('Directory containing both GGUFs: ').strip()
            if not folder:raise ValueError('No directory given')
            a.source=Path(folder)
        elif choice not in ('','1'):raise ValueError('Choose 1 or 2')
    for d in (model,engine.parent,config.parent,root/'bin',var/'backups',var/'cache/llama',var/'logs',var/'tmp'):
        d.mkdir(parents=True,exist_ok=True)
    remaining=0
    for name,size,_ in missing:
        partial=model/(name+'.part')
        remaining+=size if a.source or not partial.is_file() else max(0,size-partial.stat().st_size)
    if shutil.disk_usage(root).free<remaining+6*1024**3:raise ValueError('Insufficient space for models and build')
    for name,size,digest in shards:
        source=shard(a.source.expanduser(),name) if a.source else None
        fetch(shard(model,name),size,digest,None if a.offline else hf+'/'+name,source)
    with tempfile.TemporaryDirectory(dir=var/'tmp') as tmp:
        stage=Path(tmp)/'llama.cpp'
        stage.mkdir()
        build(stage,version,a.offline)
        if not config.exists():shutil.copy2(here/'server.json',config)
        activate(stage)
    shell()
    print('Ready. Open a new Bash terminal and run ai. To start now:',root/'bin/ai')

if __name__=='__main__':
    try:main()
    except (OSError,ValueError,EOFError,subprocess.CalledProcessError) as e:sys.exit(f'Setup stopped: {e}')
