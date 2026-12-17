"""Inline site/data.json into site/template.html -> site/index.html (single self-contained page)."""
import os
S = os.path.join(os.path.dirname(__file__), "..", "site")
data = open(os.path.join(S, "data.json"), encoding="utf-8").read().replace("</", "<\\/")
page = open(os.path.join(S, "template.html"), encoding="utf-8").read().replace("__DATA__", data)
open(os.path.join(S, "index.html"), "w", encoding="utf-8").write(page)
print("site/index.html", len(page), "bytes")
