"""Lossless optional HTML tags and hidden search-index compaction."""
import re

# Retain raw text, RCDATA, scripting-sensitive noscript and comments byte for byte.
_PROTECTED = re.compile(
    r"<!--(?:.*?-->|.*\Z)|<(?P<rawtag>script|style|textarea|title|xmp|iframe|noembed|noframes|noscript)\b[^>]*>(?:.*?</(?P=rawtag)\s*>|.*\Z)|<plaintext\b.*\Z",
    re.IGNORECASE | re.DOTALL,
)
# Quote-aware start-tag matching keeps empty-attribute compaction out of text.
_START_TAG = re.compile(r"<[A-Za-z](?:[^<>\"']|\"[^\"]*\"|'[^']*')*>")
_EMPTY_ATTRIBUTE = re.compile(r"(?P<empty>\s+[^\s/>=]+)=\"\"|\"[^\"]*\"|'[^']*'")

def _compact_empty_attributes(match):
    return _EMPTY_ATTRIBUTE.sub(lambda attribute: attribute.group("empty") or attribute.group(0), match.group(0))


# All lookaheads require direct adjacency: no whitespace/comment relocation.
_RULES = (
    (re.compile(r"<head>(?=<(?:base|link|meta|title|noscript|script|style|template)\b)", re.I), "head-start"),
    (re.compile(r"</p>(?=<(?:address|article|aside|blockquote|details|dialog|fieldset|figcaption|figure|footer|header|hgroup|hr|main|menu|nav|pre|search|section|table)\b|</(?:article|aside|blockquote|details|dialog|fieldset|figcaption|figure|footer|form|header|hgroup|main|menu|nav|section|dd|dt|body|caption|td|th)>)", re.I), "paragraph"),
    (re.compile(r"</option>(?=<(?:option\b|optgroup\b|/(?:select|datalist|optgroup)>))", re.I), "option"),
    (re.compile(r"</(?:td|th)>(?=<(?:td\b|th\b|/tr>))", re.I), "cell"),
    (re.compile(r"</tr>(?=<(?:tr\b|/(?:thead|tbody|tfoot|table)>))", re.I), "row"),
    (re.compile(r"</thead>(?=<(?:tbody|tfoot)\b)", re.I), "thead"),
    (re.compile(r"</tbody>(?=<(?:tbody\b|tfoot\b|/table>))", re.I), "tbody"),
    (re.compile(r"</tfoot>(?=</table>)", re.I), "tfoot"),
    (re.compile(r"</head>(?=<body\b)", re.I), "head"),
)

def compact_optional_tags(document):
    """Omit permitted optional tags while retaining text, attributes and comments.

    Raw text, RCDATA and noscript content are preserved. Foreign-content or
    unusual declaration pages are conservatively left unchanged.
    """
    if re.search(r"<(?:svg|math)\b|<\?|<!(?!--|doctype\b)", document, re.I):
        return document
    def compact_markup(markup, document_end=False):
        markup = _START_TAG.sub(_compact_empty_attributes, markup)
        for pattern, label in _RULES:
            markup = pattern.sub("", markup)
        if document_end:
            markup = re.sub(r"</body></html>\Z", "", markup, flags=re.I)
        return markup
    out = []
    previous = 0
    for match in _PROTECTED.finditer(document):
        out.append(compact_markup(document[previous:match.start()]))
        out.append(match.group(0))
        previous = match.end()
    out.append(compact_markup(document[previous:], document_end=True))
    return "".join(out)


def compact_search_terms(value):
    if not value.isascii():
        return " ".join(dict.fromkeys(re.findall(r"[^ \t\n\r\f\v]+", value)))
    runs=list(dict.fromkeys(re.findall(r"[a-z0-9]+", value.lower())))
    # A shorter run contributes no query-term substring if a longer retained
    # run contains it. Keep only maximal runs, preserving their source order.
    return " ".join(run for run in runs if not any(len(other)>len(run) and run in other for other in runs))
