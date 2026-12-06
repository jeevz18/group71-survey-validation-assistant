"""Module 3 - point ID cleanup shared by every action that takes an ID."""


def clean_point_id(point_id):
    """
    ' p-96 ' -> 'P-96'. Anything that is not text is passed through unchanged.

    Every action that takes an ID runs it through here first, so the
    database lookup is not tripped up by spaces or lower case. A missing
    hyphen ('P96') is NOT fixed here: that is a fuzzy search, see lookup.py.
    """
    return point_id.strip().upper() if isinstance(point_id, str) else point_id