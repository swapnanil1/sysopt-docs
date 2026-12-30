"""Offline checks with disposable weights, home and guard. No ROCm or sudo."""
import hashlib, json, os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import setup as app

class Install(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home=Path(temp.name)
        self.root=self.home/'llms'
        self.engine=self.root/'runtime/llama.cpp'
        self.var=self.root/'.local'
        self.model=self.root/'models/Qwen4-35B-A3B'
        for folder in (self.root/'bin',self.root/'config',self.engine.parent,self.var/'backups',self.var/'tmp',self.var/'logs',self.model):
            folder.mkdir(parents=True,exist_ok=True)
        with_env=patch.dict(os.environ,HOME=str(self.home))
        with_env.start()
        self.addCleanup(with_env.stop)
        paths=patch.multiple(app,root=self.root,var=self.var,engine=self.engine,model=self.model)
        paths.start()
        self.addCleanup(paths.stop)

    def test_import(self):
        file=self.model/app.shards[1][0]
        legacy=self.home/file.name.replace('IQ4_XS','IQ3_XXS')
        legacy.write_bytes(b'table')
        digest=hashlib.sha256(b'table').hexdigest()
        with self.assertRaises(ValueError):app.fetch(file,5,'bad',source=legacy)
        self.assertFalse(file.exists())
        app.fetch(file,5,digest,source=app.shard(self.home,file.name))
        self.assertFalse(file.samefile(legacy))
        app.fetch(file,5,digest)
        file.write_bytes(b'other')
        with self.assertRaises(ValueError):app.fetch(file,5,digest,source=legacy)
        self.assertEqual(file.read_bytes(),b'other')

    def test_release_stable_only(self):
        commit='7b923e60af99239b876f33c192b736623ab573cf'
        ui_digest='9b8560c2acd252181c10924d99081cd85c529106b3fd5c9ee27090ab4544fd1a'
        marker=b'b13368\n'
        marker_digest='sha256:'+hashlib.sha256(marker).hexdigest()
        stable=dict(tag_name='v1.2.0',draft=False,prerelease=False,target_commitish=commit,
                    assets=[dict(name='nightly-tag.txt',browser_download_url='https://example/nightly-tag.txt',digest=marker_digest)])
        mapped=dict(tag_name='b13368',draft=False,prerelease=True,target_commitish=commit,
                    assets=[dict(name='llama-b13368-ui.tar.gz',size=2773807,digest='sha256:'+ui_digest)])
        with patch.object(app,'api_json',side_effect=[stable,mapped]), \
             patch.object(app.subprocess,'check_output',return_value=marker):
            self.assertEqual(app.release(False),('b13368',commit,2773807,ui_digest))
        self.assertEqual(app.release(True),app.pinned)
        with patch.object(app,'api_json',return_value=dict(stable,prerelease=True)):
            with self.assertRaises(ValueError):app.resolve_stable()
        with patch.object(app,'api_json',return_value=dict(stable,draft=True)):
            with self.assertRaises(ValueError):app.resolve_stable()
        with patch.object(app,'api_json',return_value=dict(stable,assets=[])):
            with self.assertRaises(ValueError):app.resolve_stable()
        with patch.object(app,'api_json',side_effect=[stable,dict(mapped,target_commitish='0'*40)]), \
             patch.object(app.subprocess,'check_output',return_value=marker):
            with self.assertRaises(ValueError):app.resolve_stable()
        with patch.object(app,'api_json',side_effect=[stable,dict(mapped,assets=[])]), \
             patch.object(app.subprocess,'check_output',return_value=marker):
            with self.assertRaises(ValueError):app.resolve_stable()

    def test_install(self):
        for tag in ('first','next'):
            folder=self.var/'tmp'/tag
            folder.mkdir()
            (folder/'version.json').write_text(tag)
            app.activate(folder)
            app.shell()
        app.rollback()
        self.assertEqual((self.engine/'version.json').read_text(),'first')
        self.assertEqual((self.home/'.bashrc').read_text().count('llms/bin'),1)
        self.assertFalse(any(f.is_symlink() for f in self.root.rglob('*')))
        shutil.copy2(app.here/'server.json',self.root/'config')
        for path in [self.engine/'bin/llama-server',self.engine/'ui/index.html',*(self.model/s[0] for s in app.shards)]:
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_text('fixture')
        (self.engine/'memory_guard.py').write_text('import sys,json;print(json.dumps(sys.argv[1:]))')
        ai=self.root/'bin/ai'
        def args(**kwargs):
            return json.loads(subprocess.check_output([ai,'run'],env=dict(PATH=os.environ['PATH'],HOME=str(self.home),**kwargs)))
        actual=args()
        self.assertEqual(Path(actual[0]).name,'taskset')
        self.assertEqual(actual[1:3],['-c','0-5'])
        llama=actual[3:]
        for flag,value in [('-c','81920'),('--n-cpu-moe','18'),('--spec-draft-n-max','3'),('--spec-draft-n-ubatch','512'),('-ctk','q8_0'),('-ctv','q8_0'),('-ctkd','q8_0'),('-ctvd','q8_0'),('--ctx-checkpoints','2')]:
            self.assertEqual(llama[llama.index(flag)+1],value)
        self.assertNotIn('--lora',llama)
        self.assertNotIn('--spec-type',args(MTP='0'))
        self.assertIn('1536',args(QWEN_PROFILE='balanced'))
        unpinned=args(CPU_AFFINITY='')
        self.assertNotEqual(Path(unpinned[0]).name,'taskset')
        shorter=args(CONTEXT='65536',KV='f16')[3:]
        for flag,value in [('-c','65536'),('--n-cpu-moe','18'),('--spec-draft-n-max','3'),('-ctk','f16'),('-ctv','f16')]:
            self.assertEqual(shorter[shorter.index(flag)+1],value)
        adapter=self.model/'adapters/test.gguf'
        adapter.parent.mkdir()
        adapter.write_bytes(b'test')
        (self.root/'config/harness.json').write_text(json.dumps(dict(adapter=dict(file=adapter.name,sha256=hashlib.sha256(b'test').hexdigest()))))
        self.assertIn(str(adapter),args())
        self.assertNotIn('--lora',args(QWEN_LORA='0'))

if __name__=='__main__': unittest.main()
