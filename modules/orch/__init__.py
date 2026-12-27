"""Orch (orchestration) feature crate — taxonomy, contract, capabilities, agent, root layers.

Re-exports the crate's public names so ``from orch import *`` works; the
public interface is the single ``__all__`` declared in ``orch.src``, so
this feature shim stays one line of wiring rather than a second copy.
"""

from orch.src import *
