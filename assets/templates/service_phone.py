"""Reuse the reviewed phone CTA in every service card, without changing contact routing."""
import re

_HEADER = re.compile(r'<(button|a)\b[^>]*\bclass="header-phone"[^>]*>.*?</\1>',re.S)
_CARD = re.compile(r'<article class="service-card[^"]*">.*?</article>',re.S)
_REQUEST = re.compile(r'<button\b[^>]*class="text-btn"[^>]*\bdata-book\b[^>]*>')
_STYLE = re.compile(r'((?:brand-)?styles\.css\?v=[^"]+)(")')

def apply(markup):
    header = _HEADER.search(markup)
    if not header: return markup
    phone = header.group(0).replace('class="header-phone"','class="service-phone"',1)
    # Keep the desktop/mobile header-specific "call-word" rule out of cards.
    phone = phone.replace('class="call-word"','class="service-call-word"')
    def card(m):
        text=m.group(0)
        if 'class="service-phone"' in text: return text
        if not _REQUEST.search(text): raise ValueError("Missing service request CTA")
        return _REQUEST.sub(lambda m:phone+m.group(0),text,count=1)
    result=_CARD.sub(card,markup)
    if result==markup:return result
    return _STYLE.sub(lambda m:m[1]+('' if m[1].endswith('-service-call-1') else '-service-call-1')+m[2],result)
