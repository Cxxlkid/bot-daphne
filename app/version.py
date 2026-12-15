"""Version affichée dans le titre de la fenêtre. `tools/build_exe.py` écrit
`app/_version.py` (non versionné) au moment de fabriquer l'exe : date et
commit. En développement, le fichier est absent : « dev »."""
from __future__ import annotations

try:
    from app._version import VERSION
except ImportError:
    VERSION = "dev"
