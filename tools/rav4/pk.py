"""`import pk` loads Zelbrad's packer (VIda-R34 tools/pack_r34_into_elegy.py, with the v10 changes) under the name pk."""
import importlib.util, sys
from paths import VIDA_TOOLS
_f = VIDA_TOOLS / 'pack_r34_into_elegy.py'
if not _f.exists():
    raise SystemExit(f'pack_r34_into_elegy.py not found in {VIDA_TOOLS}: set VIDA_TOOLS to a VIda-R34 tools folder')
_spec = importlib.util.spec_from_file_location('pk', _f)
_mod = importlib.util.module_from_spec(_spec)
sys.modules['pk'] = _mod
_spec.loader.exec_module(_mod)
