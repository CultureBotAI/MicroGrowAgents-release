#!/usr/bin/env python3
"""Extract the text of the emailed LBL licence (IPO 2027-011) for comparison with LICENSE.

Purpose: #1605. The signed Non-Commercial Use licence arrived by email (2026-10-30) as PDF and
DOCX. This reads the DOCX's paragraphs (word/document.xml) with the standard library only and
prints them one per line, so the wording can be compared with the tracked LICENSE.
Input:  path to the .docx (untrusted; parsed as XML only, nothing executed).
Output: the paragraph text on stdout.
Date: 2026-11-20.
"""
import sys
import zipfile
import xml.etree.ElementTree as ET

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
with zipfile.ZipFile(sys.argv[1]) as z:
    root = ET.fromstring(z.read("word/document.xml"))
for p in root.iter(W + "p"):
    parts = []
    for node in p.iter():
        if node.tag == W + "t" and node.text:
            parts.append(node.text)
        elif node.tag == W + "tab":
            parts.append("\t")
    print("".join(parts))
