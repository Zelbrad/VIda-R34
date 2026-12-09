"""Where things are. Set these environment variables, or keep the defaults:
  GTA6_LEVELS_RPF  the game's levels.rpf (read only)
  RAV4_DLC_RPF     the GTA 5 mod's dlc.rpf (extract.py takes rav4sport_hi.yft out of it)
  RAV4_YFT         or the hi model's system block already extracted (default: work/rav4sport_hi.yft.sys.bin)
  RAV4_WORK        work folder (default: ./work beside these scripts): donor pages, outputs, the pack
  VIDA_TOOLS       the tools folder with pack_r34_into_elegy.py (default: the parent folder, tools/)
  MCI_SRC          readers from miami-car-importer (default: ./mci beside these scripts)"""
import os, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORK = Path(os.environ.get('RAV4_WORK', HERE / 'work'))
VIDA_TOOLS = Path(os.environ.get('VIDA_TOOLS', HERE.parent))
MCI_SRC = Path(os.environ.get('MCI_SRC', HERE / 'mci'))
LEVELS = os.environ.get('GTA6_LEVELS_RPF')
RAV4_YFT = Path(os.environ.get('RAV4_YFT', WORK / 'rav4sport_hi.yft.sys.bin'))
RAV4_DLC_RPF = os.environ.get('RAV4_DLC_RPF')
OUT = WORK / 'out'
DONOR = WORK / 'donor'
for p in (HERE, VIDA_TOOLS, MCI_SRC):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
