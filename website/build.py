"""Build the in-browser engine from the repository's Blood sources."""
import shutil
import subprocess
import tempfile
from pathlib import Path

site = Path(__file__).resolve().parent
core = site.parent / 'engine' / 'src'
with tempfile.TemporaryDirectory() as tmp:
    src = Path(tmp) / 'src'
    src.mkdir()
    for name in ('collection', 'store', 'metrics', 'search', 'hnsw'):
        shutil.copy(core / f'{name}.blood', src)
    # Store references Memory, but the disk-backed API requires a filesystem.
    memory = (core / 'memory.blood').read_text()
    start = memory.index('priv struct Memory {')
    end = memory.index('\n}', start) + 2
    (src / 'memory.blood').write_text('namespace bloodvector\n\n' + memory[start:end] + '\n')
    shutil.copy(site / 'browser.blood', src)
    shutil.copy(site / 'package.blood', tmp)
    subprocess.run(['blood', 'build', '--release', '--target', 'wasm32-unknown-unknown',
                    '--emit', 'cdylib', '-o', str(site / 'dist' / 'bloodvector.wasm')],
                   cwd=tmp, check=True)
