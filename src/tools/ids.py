"""Module 3 - point ID cleanup shared by every action that takes an ID."""


def clean_point_id(point_id):
    """' p-96 ' -> 'P-96'. Anything that is not text is passed through unchanged."""
    return point_id.strip().upper() if isinstance(point_id, str) else point_id