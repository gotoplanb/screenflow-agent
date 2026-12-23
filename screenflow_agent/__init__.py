"""Write ScreenFlow projects from a plain-text shot list, and read them back."""
__version__ = "0.1.0"


class Problem(Exception):
    """Something the person can fix. Shown without a traceback."""
