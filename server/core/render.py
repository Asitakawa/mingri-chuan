"""Only our own image slots become images. Raw HTML and embedded third-party images are off."""
import re

import bleach
from markdown_it import MarkdownIt

MARKDOWN = MarkdownIt("commonmark", {"html": False, "breaks": True}).disable("image")
TAGS = {
    "p", "br", "strong", "em", "blockquote", "ul", "ol", "li", "a",
    "hr", "pre", "code", "h1", "h2", "h3", "h4", "h5", "h6",
}
SLOT = re.compile(r"(?m)^\s*\[\[image:([1-9][0-9]{0,4})\]\]\s*$")


def render_blocks(body, attachments):
    images = list(attachments)
    blocks = []
    for pos, chunk in enumerate(SLOT.split(body)):
        if pos % 2:
            index = int(chunk)
            if index <= len(images):
                picture = images[index - 1]
                blocks.append({"image": f"/api/media/attachments/{picture.pk}", "alt": picture.label})
                continue
            chunk = f"（插图 {index} 暂缺）"
        if chunk.strip():
            html = MARKDOWN.render(chunk)
            blocks.append({"html": bleach.clean(html, tags=TAGS, attributes={"a": ["href", "title"]},
                                                protocols=["http", "https", "mailto"], strip=True)})
    return blocks
