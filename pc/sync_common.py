#!/usr/bin/env python3
"""Every page must stay one file that works offline, so the shared code stands in both of them. Edit
pc/rgb_core.js, or the CSS and the serial link in sender_RGB.html, then run:  python3 pc/sync_common.py"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
read = lambda name: open(os.path.join(HERE, name), encoding="utf-8").read()


def block(text, what):
    end = f"/* ===== {what} END ===== */"
    i = text.index(f"/* ===== {what} START")
    return i, text.index(end, i) + len(end)


core = read("rgb_core.js")
new = {"RGB CORE": core[core.index("/* ===== RGB CORE START"):core.index("if (typeof module")] + "/* ===== RGB CORE END ===== */"}
for page in ("sender_RGB.html", "receiver_RGB.html"):
    text = read(page)
    for what in ("COMMON CSS", "SERIAL LINK", "RGB CORE"):
        i, j = block(text, what)
        text = text[:i] + new.setdefault(what, text[i:j]) + text[j:]
    open(os.path.join(HERE, page), "w", encoding="utf-8").write(text)
    print(page, "updated")
