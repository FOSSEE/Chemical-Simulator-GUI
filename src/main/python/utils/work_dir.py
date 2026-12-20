"""Per-user scratch folder for generated simulation files and undo history.

Generated files used to go into the app's own Simulator/ folder, which needs
administrator rights when the app is installed under Program Files, and which
two running copies of the app would overwrite. Each app process now gets its
own temp folder, removed again when the app exits.
"""
import atexit
import os
import shutil
import tempfile

_root = None


def get_work_dir(name):
    """Return (and create) the sub-folder `name` of this process's scratch folder."""
    global _root
    if _root is None:
        _root = tempfile.mkdtemp(prefix="ChemicalSimulatorGUI_")
        atexit.register(shutil.rmtree, _root, ignore_errors=True)
    path = os.path.join(_root, name)
    os.makedirs(path, exist_ok=True)
    return path
