"""Accent-insensitive search folding shared by SQL filters and tests (no DB import)."""
import unicodedata


def _accent_table():
    # Latin letters with diacritics (all Vietnamese vowels, both cases) -> ASCII.
    # Built-in translate() needs no PostgreSQL extension and no migration.
    source, target = ['đĐ'], ['dd']
    for code in list(range(0xC0, 0x250)) + list(range(0x1E00, 0x1F00)):
        char = chr(code)
        base = ''.join(c for c in unicodedata.normalize('NFD', char) if not unicodedata.combining(c))
        if len(base) == 1 and base.isascii() and base.isalpha() and base != char:
            source.append(char)
            target.append(base.lower())
    return ''.join(source), ''.join(target)


ACCENT_SOURCE, ACCENT_TARGET = _accent_table()


def fold_accents(text: str) -> str:
    """Python mirror of the SQL folding used by history search."""
    return text.translate(str.maketrans(ACCENT_SOURCE, ACCENT_TARGET)).lower()
