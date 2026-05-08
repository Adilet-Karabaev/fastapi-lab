import bleach

ALLOWED_TAGS = ["b", "i", "em", "strong", "p", "br", "ul", "ol", "li", "a"]
ALLOWED_ATTRIBUTES = {"a": ["href", "title"], "*": ["class"]}


def sanitize_html(dirty_html: str) -> str:
    if not dirty_html:
        return ""
    return bleach.clean(
        dirty_html,
        
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        strip=True,
    )


def sanitize_plain_text(text: str) -> str:
    if not text:
        return ""
    return bleach.clean(text, tags=[], strip=False)
