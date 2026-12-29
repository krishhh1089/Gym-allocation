"""Build a source-only handover zip. Exclude host credentials, data and logs."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
root=Path(__file__).resolve().parents[1]
output=root.parent/'GymSlot-source.zip'
paths=[p for p in root.iterdir() if p.is_file() and (p.suffix in ('.md','.py','.yml','.txt') or p.name in ['.gitignore','.dockerignore','.env.example'])]
for sub in ['common','services','workers','gateway','database','docs','frontend','tests','tools','infrastructure']:
    for p in (root/sub).rglob('*'):
        if set(p.parts)&{'node_modules','dist','__pycache__','.pytest_cache','.ruff_cache'}: continue
        if p.is_file() and (p.suffix in ['.md','.py','.ini','.yml','.sql','.ts','.tsx','.js','.html','.css','.json','.conf'] or p.name in ['Dockerfile','.dockerignore']):
            paths.append(p)
with ZipFile(output,'w',ZIP_DEFLATED) as out:
    for p in sorted(paths):
        assert p.resolve().is_relative_to(root) and (not p.name.startswith('.env') or p.name=='.env.example')
        out.write(p,'Gym-allocation/'+p.relative_to(root).as_posix())
with ZipFile(output) as z:
    assert z.testzip() is None
    assert len([name for name in z.namelist() if name.endswith('Dockerfile')])==12
    for s in ['.env.example','frontend/package-lock.json','docs/PROJECT-PROGRESS.md','tests/integration/workflow.py','common/peers.py','tools/providers.py','frontend/src/scanner.ts']:
        assert 'Gym-allocation/'+s in z.namelist()
    print(len(z.namelist()),'files, archive verified')
