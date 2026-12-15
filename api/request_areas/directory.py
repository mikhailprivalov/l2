"""Read the same NSI link as the L2 constructor. Labels and local codes are not identifiers."""

from external_system.models import InstrumentalResearchRefbook


def _label(value):
    # Some spreadsheet imports stored the text representation of an empty cell.
    text = (value or '').strip()
    return '' if text.casefold() in {'none', 'null'} else text


def associations(pairs):
    """Yield (local key, metadata or None). A direction may contain several studies."""
    entries = [(key, (code or '').strip()) for key, code in pairs]
    codes = {code for _, code in entries} - {'', '-1', '0'}
    fields = ('area', 'localization', 'method', 'title', 'short_title')
    matches = {}
    for row in InstrumentalResearchRefbook.objects.filter(code_nsi__in=codes).values('code_nsi', *fields):
        code = row['code_nsi']
        data = {field: _label(row[field]) for field in fields}
        # code_nsi is indexed but not unique. Never pick an arbitrary conflicting row.
        if code in matches and matches[code] != data:
            matches[code] = None
        else:
            matches[code] = data
    for key, code in entries:
        yield key, matches.get(code)
