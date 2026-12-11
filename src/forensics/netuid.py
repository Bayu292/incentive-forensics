"""Shared netuid validation (M1 fix, security audit R14, 11 Dec 2026).

Single source of truth for the library boundary: every function that builds
a filesystem path, a storage key, or a ``struct.pack("<H", ...)`` from a
netuid must pass through :func:`validate_netuid` first. Bittensor netuids
are u16 (0..65535); netuid 0 is the root subnet, which this tool refuses.

No internal imports — safe to import from any module in this package.
"""
from __future__ import annotations


def validate_netuid(netuid, *, allow_zero: bool = False) -> int:
    """Coerce and range-check a netuid.

    Accepts real ints and strings of pure decimal digits (``"64"``).
    Rejects bools, floats, and any string with non-digit characters
    (``"../"``, ``"1; rm"``, ``"-1"``, ``"0x40"``) — the M1 path-traversal
    vector. Returns the netuid as ``int``. Raises ``ValueError`` otherwise.
    """
    if isinstance(netuid, bool):
        raise ValueError(f"invalid netuid: {netuid!r}")
    if isinstance(netuid, int):
        n = netuid
    elif isinstance(netuid, str) and netuid.strip().isdigit():
        n = int(netuid.strip())
    else:
        raise ValueError(f"invalid netuid: {netuid!r}")
    if n < 0 or n > 65535:
        raise ValueError(f"netuid out of range (0..65535): {netuid!r}")
    if n == 0 and not allow_zero:
        raise ValueError("netuid 0 (root subnet) is not supported by this tool")
    return n
