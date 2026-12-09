"""Short-lived camera motion and microphone level from the local studio page."""
from time import monotonic

_levels = (None, None)
_updated = 0


def update(data):
    global _levels, _updated
    if not isinstance(data, dict) or data.keys() != {"motion", "sound"}:
        raise ValueError("Expected motion and sound levels.")
    levels = data["motion"], data["sound"]
    for level in levels:
        if level is not None and (type(level) not in (int, float) or not 0 <= level <= 1):
            raise ValueError("Input levels must be between zero and one.")
    _levels = levels
    _updated = monotonic()


def levels():
    """Treat a closed, disconnected, or suspended page as inactive."""
    return _levels if monotonic() - _updated < 1.5 else (None, None)
