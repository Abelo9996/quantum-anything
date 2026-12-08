"""Loaded automatically by Python when quantum-anything puts this directory on PYTHONPATH."""

import os
import sys

_here = os.path.dirname(os.path.abspath(__file__))

try:
    import quantum_anything_probe

    quantum_anything_probe.install()
except Exception:
    pass

# Hand over to the project's own sitecustomize, if it has one.
try:
    from importlib.machinery import PathFinder

    _rest = [p for p in sys.path if os.path.abspath(p or os.getcwd()) != _here]
    _spec = PathFinder.find_spec("sitecustomize", _rest)
    if _spec is not None and _spec.loader is not None:
        from importlib.util import module_from_spec

        _module = module_from_spec(_spec)
        _spec.loader.exec_module(_module)
except Exception:
    pass
