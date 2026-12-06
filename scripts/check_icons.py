"""Validate self-contained 24px Figma-friendly SVGs and generate an offline preview."""
import argparse
import base64
from html import escape
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

NS = "http://www.w3.org/2000/svg"
COL = re.compile(r"(?:none|currentColor|#[0-9a-fA-F]{3}|#[0-9a-fA-F]{6})")
NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*-(?:line|fill)")
N = r"[-+]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][-+]?[0-9]+)?"
NUM = re.compile(N)
PAIR = {"cx","cy","r","rx","ry","x","y","x1","x2","y1","y2","width","height"}
COMMON = {"fill","stroke","stroke-width","stroke-linecap","stroke-linejoin","fill-rule","clip-rule"}
GEOM = {
    "svg":{"width","height","viewBox"},
    "g":set(), "path":{"d"}, "rect":{"x","y","width","height","rx","ry"},
    "circle":{"cx","cy","r"}, "ellipse":{"cx","cy","rx","ry"},
    "line":{"x1","y1","x2","y2"}, "polygon":{"points"}, "polyline":{"points"},
    "title":set(), "desc":set(),
}
PRESENT = {"path","rect","circle","ellipse","line","polygon","polyline"}
REQ = {"path":{"d"},"rect":{"width","height"},"circle":{"r"},
       "ellipse":{"rx","ry"},"line":{"x2","y2"},"polygon":{"points"},"polyline":{"points"}}
PRIMARIES = PRESENT | {"g"}
# Geometry math is rendered separately: this is a structural linter.
def lint(path):
    if not NAME.fullmatch(path.stem) or path.stem.startswith("ri-"):
        raise ValueError("use original kebab-case NAME-line.svg or NAME-fill.svg")
    with path.open("rb") as f:
        data=f.read(65537)
    if len(data)>65536:
        raise ValueError("SVG exceeds 64 KiB normal icon limit")
    t=data.decode("utf-8-sig")
    if re.search(r"<!DOCTYPE|<!ENTITY|<\?(?!xml\s)",t,re.I):
        raise ValueError("unexpected document declarations or external content")
    root=ET.fromstring(t)
    if root.tag!=f"{{{NS}}}svg":
        raise ValueError("expected a standalone SVG element with the SVG namespace")
    try:
        if tuple(map(float,re.split(r"[\s,]+",root.attrib["viewBox"].strip()))) != (0.,0.,24.,24.):
            raise ValueError
        if any(root.get(a) not in ("24","24px") for a in ("width","height")):
            raise ValueError
    except (ValueError,KeyError):
        raise ValueError("expected width/height 24 and viewBox 0 0 24 24") from None
    colors=set()
    shapes=0
    def visit(e, defaults):
        nonlocal shapes
        name=e.tag.removeprefix("{"+NS+"}")
        if name not in GEOM or e.tag!=f"{{{NS}}}{name}" or (name=="svg" and e is not root):
            raise ValueError(f"foreign or unsupported SVG element: {name}")
        if set(e.attrib)-GEOM[name]-COMMON:
            raise ValueError(f"unsupported attributes on {name}: {sorted(set(e.attrib)-GEOM[name]-COMMON)}")
        if name in PRIMARIES and e.text and e.text.strip():
            raise ValueError(f"unexpected text in {name}")
        if name not in ("g","svg") and len(e):
            raise ValueError(f"non-container {name} has children")
        if any(k not in e.attrib for k in REQ.get(name,())):
            raise ValueError(f"missing required geometry on {name}")
        for k,v in e.attrib.items():
            if k in {"fill","stroke"} and not COL.fullmatch(v):
                raise ValueError(f"invalid color {v!r}; use a single solid hex color, currentColor, or none")
            if k in {"fill-rule","clip-rule"} and v not in {"evenodd","nonzero"}:
                raise ValueError(f"invalid rule {v!r}")
            if k=="stroke-linecap" and v not in {"butt","round","square"}:
                raise ValueError("invalid stroke cap")
            if k=="stroke-linejoin" and v not in {"miter","round","bevel"}:
                raise ValueError("invalid stroke join")
            if (k in PAIR and name!="svg") or k=="stroke-width":
                if not NUM.fullmatch(v) or not (-100<=float(v)<=100):
                    raise ValueError(f"invalid geometry {k}={v}")
                if k in {"stroke-width","width","height","r","rx","ry"} and float(v)<0:
                    raise ValueError(f"negative {k}")
            if k=="d":
                remainder=re.sub(r"[MmZzLlHhVvCcSsQqTtAa]|"+N+r"|[\s,]","",v)
                if remainder or not re.match(r"[\s]*[Mm]\s*"+N,v):
                    raise ValueError("invalid path symbols or missing initial move")
            if k=="points":
                tokens=re.findall(N,v)
                remainder=re.sub(N+r"|[\s,]","",v)
                if remainder or len(tokens)%2 or len(tokens)<(6 if name=="polygon" else 4):
                    raise ValueError(f"malformed {name} points")
        vals={**defaults,**{k:e.attrib[k] for k in ("fill","stroke","stroke-width") if k in e.attrib}}
        if name in PRESENT:
            paints = [] if name=="line" else [vals["fill"]]
            if float(vals["stroke-width"])>0:
                paints.append(vals["stroke"])
            for c in paints:
                if c!="none":
                    p=c.lower()
                    colors.add("#"+"".join(a*2 for a in p[1:]) if len(p)==4 and p.startswith("#") else p)
            if any(c!="none" for c in paints):
                shapes+=1
        for kid in e:
            if kid.tail and kid.tail.strip():
                raise ValueError("unexpected free text")
            visit(kid,vals)
    visit(root,{"fill":"#000","stroke":"none","stroke-width":"1"})
    if len(colors)!=1 or not shapes:
        raise ValueError(f"expected visible monochrome artwork, found {len(colors)} paints")
    return data

CSS = """
html {color-scheme:light}
* {box-sizing:border-box}
body {margin:0;background:#f5f6f8;color:#1a1d22;font:14px system-ui;padding:32px}
main {max-width:960px;margin:auto}
h1 {font-size:23px;margin:0 0 18px}
.cards {display:grid;grid-template-columns:repeat(auto-fit,minmax(246px,1fr));gap:14px}
article {border:1px solid #e3e5e9;border-radius:12px;overflow:hidden;background:white}
h2 {font:600 13px ui-monospace,monospace;margin:0;padding:15px 16px}
.row {display:flex;justify-content:space-evenly;gap:10px;padding:12px 16px}
.row.dark {background:#20232a;color:#fff}
figure {margin:0;display:grid;justify-items:center;gap:8px;align-content:end;min-width:42px}
figcaption {font-size:11px;opacity:.72}
.dark img {filter:brightness(0) invert(1)}
section + section {margin-top:24px}
section > h2 {font:600 16px system-ui;margin:0 0 12px;padding:0}
"""
def read_reference(path):
    with path.open("rb") as source:
        data = source.read(65537)
    if len(data) > 65536:
        raise ValueError(f"{path.name}: reference exceeds 64 KiB")
    svg = data.decode("utf-8-sig")
    if re.search(r"<!DOCTYPE|<!ENTITY", svg, re.I):
        raise ValueError(f"{path.name}: unexpected document declaration")
    if ET.fromstring(svg).tag != f"{{{NS}}}svg":
        raise ValueError(f"{path.name}: expected a standalone SVG")
    return path.stem, data


def render_cards(items, *, hide_names=False):
    cards=[]
    for name,data in items:
        src="data:image/svg+xml;base64,"+base64.b64encode(data).decode("ascii")
        figures="".join(f'<figure><img alt="" width="{n}" height="{n}" src="{src}"><figcaption>{n} px</figcaption></figure>' for n in (16,20,24))
        heading = "" if hide_names else f"<h2>{escape(name)}</h2>"
        cards.append(f'<article>{heading}<div class="row">{figures}</div><div class="row dark">{figures}</div></article>')
    return '<div class="cards">' + ''.join(cards) + '</div>'


def preview(items, output, references=(), *, hide_names=False):
    content='<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>图标尺寸预览</title>'
    content += f'<style>{CSS}</style><main><h1>图标尺寸预览</h1>'
    if references:
        content += '<section><h2>本次图标</h2>' + render_cards(items, hide_names=hide_names) + '</section>'
        content += '<section><h2>参照图标</h2>' + render_cards(references, hide_names=hide_names) + '</section>'
    else:
        content += render_cards(items, hide_names=hide_names)
    content += '</main></html>'
    with output.open("x",encoding="utf-8") as f: f.write(content)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("input",type=Path,help="one SVG or a directory of SVGs")
    p.add_argument("--preview",type=Path,help="create an offline HTML preview; never overwrite")
    p.add_argument("--reference", type=Path, action="append", default=[],
                   help="add a local SVG reference to the preview; repeat for more")
    p.add_argument("--hide-names", action="store_true",
                   help="hide icon names in the preview for recognition checks")
    p.add_argument("--require-pairs",action="store_true")
    a=p.parse_args()
    if a.reference and not a.preview:
        p.error("--reference requires --preview")
    if a.hide_names and not a.preview:
        p.error("--hide-names requires --preview")
    paths=sorted(a.input.glob("*.svg")) if a.input.is_dir() else [a.input]
    if not paths:
        p.error("no SVG files found")
    errors=[]
    items=[]
    stems={x.stem for x in paths}
    for path in paths:
        try:
            items.append((path.stem,lint(path)))
            if a.require_pairs:
                stem,_,version=path.stem.rpartition("-")
                other=stem+("-fill" if version=="line" else "-line")
                if other not in stems: errors.append(f"{path.name}: missing {other}.svg")
        except (OSError,ValueError,ET.ParseError) as ex:
            errors.append(f"{path.name}: {ex}")
    if errors:
        print("\n".join(errors),file=sys.stderr)
        return 1
    if a.preview:
        try:
            references = [read_reference(path) for path in a.reference]
            preview(items, a.preview, references, hide_names=a.hide_names)
        except (OSError, ValueError, ET.ParseError) as ex:
            print(str(ex),file=sys.stderr)
            return 1
    print(f"OK: {len(items)} monochrome SVG file(s), 24 x 24")
    return 0

if __name__=="__main__":
    raise SystemExit(main())

