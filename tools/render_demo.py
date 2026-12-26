"""Render two genuine synthetic run reports to an accessible standalone SVG.

Usage: python tools/render_demo.py passing.json failing.json output.svg
No network, no scripts in the SVG, no local data fetching. A report must be a
NoteInvariant declarative-filesystem result. Paths and metadata are escaped.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import html
import textwrap
import math

WIDTH = 1440
INK = "#122538"
TEAL = "#6BC2C2"
PAPER = "#F5F7F8"
SLATE = "#506577"
GOLD = "#FADE9B"
GREEN = "#12655B"
RED = "#A22D44"

def esc(s):
    return html.escape(str(s), quote=True)

def clip(s, n=47):
    s = str(s)
    return s if len(s) <= n else s[:n-1] + "…"

def get_result(path, expected_pass):
    raw = path.read_bytes()
    if len(raw)>4_000_000:
        raise ValueError("Demo input too large")
    r = json.loads(raw)
    if r.get("schemaVersion") != 1 or r.get("mode") != "declarative-filesystem" or r.get("passed") is not expected_pass:
        raise ValueError("Need genuine declarative report with expected passing/failing mode")
    return r, hashlib.sha256(raw).hexdigest()

class SVG:
    def __init__(self): self.parts = []
    def add(self, s): self.parts.append(s)
    def rect(self,x,y,w,h,fill,rx=0):
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" rx="{rx}"/>')
    def t(self,x,y,s,sz=24,fill=INK,weight=400, family="system-ui,-apple-system,sans-serif"):
        self.add(f'<text x="{x}" y="{y}" font-family="{family}" font-size="{sz}" font-weight="{weight}" fill="{fill}">{esc(s)}</text>')
    def line(self,x1,y1,x2,y2,stroke="#D9E3E8"):
        self.add(f'<path d="M{x1} {y1}H{x2}" stroke="{stroke}" stroke-width="1.5"/>')
    def svg(self,height):
        return f'<svg xmlns="http://www.w3.org/2000/svg" role="img" viewBox="0 0 {WIDTH} {height}" aria-labelledby="title desc"><title id="title">NoteInvariant actual regression evidence</title><desc id="desc">Side-by-side genuine passing and failing synthetic filesystem results. The failing test reports an unexpected change.</desc>' + ''.join(self.parts) + '</svg>\n'

def rows(group):
    for kind in ('added','modified','deleted'):
        for path in group.get(kind,[]):
            yield (kind,path)

def count(group):
    return sum(1 for _ in rows(group))

def card(d,x,y,w,r,sha):
    ispass = r['passed']
    changes = r['changes']
    actual = list(rows(changes['actual']))
    unexpected = list(rows(changes['unexpected']))
    missing = list(rows(changes['missing']))
    h=438+max(0,len(actual)-3)*29+29*(len(unexpected)+len(missing))
    d.rect(x,y,w,h,"#FFFFFF",22)
    bg = "#DBF4EC" if ispass else "#F9E0E6"
    status = GREEN if ispass else RED
    d.rect(x+24,y+24,114,42,bg,10)
    d.t(x+40,y+52,"PASS" if ispass else "FAIL",23,status,800)
    d.t(x+159,y+53,clip(r['name'],32),24,INK,700)
    d.t(x+25,y+97,"FILES BEFORE",16,SLATE,700)
    d.t(x+245,y+97,"FILES AFTER",16,SLATE,700)
    d.t(x+473,y+97,"ASSERTIONS",16,SLATE,700)
    d.t(x+25,y+146,r['before']['files'],42,INK,770)
    d.t(x+245,y+146,r['after']['files'],42,INK,770)
    statements=r.get('assertions',[])
    d.t(x+473,y+146,f"{sum(1 for a in statements if a.get('passed'))}/{len(statements)}",42,INK,770)
    d.line(x+25,y+171,x+w-25,y+171)
    d.t(x+25,y+203,"ACTUAL CHANGE SET",16,SLATE,700)
    d.t(x+397,y+203,f"{count(changes['expected'])} expected",16,SLATE,600)
    cur=y+236
    sym={"added":"+", "modified":"~","deleted":"−"}
    colors={"added":GREEN,"modified":"#795B1B","deleted":RED}
    for kind,path in actual:
        d.t(x+26,cur,sym[kind],22,colors[kind],750)
        d.t(x+56,cur,clip(path),20,INK,500,"ui-monospace,SFMono-Regular,Consolas,monospace")
        cur+=29
    cur=max(cur,y+322)
    for kind,path in unexpected:
        d.t(x+25,cur,"UNEXPECTED:",16,RED,750)
        d.t(x+166,cur,clip(path,45),17,RED,650)
        cur+=29
    for kind,path in missing:
        d.t(x+25,cur,"MISSING:",16,RED,750)
        d.t(x+166,cur,clip(path,45),17,RED,650)
        cur+=29
    if not unexpected and not missing:
        d.t(x+25,cur,"No unexpected or missing paths",19,GREEN,700)
    d.line(x+25,y+h-77,x+w-25,y+h-77)
    m=r['metrics']
    d.t(x+25,y+h-47,f"Python time {m['elapsedMs']:.1f} ms  ·  CPU {m['cpuMs']:.1f} ms",18,SLATE,550)
    d.t(x+25,y+h-21,f"JSON SHA-256 {sha[:16]}…",15,SLATE,400,"ui-monospace,SFMono-Regular,Consolas,monospace")
    return h

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('passing',type=Path)
    ap.add_argument('failing',type=Path)
    ap.add_argument('output',type=Path)
    a=ap.parse_args()
    good,gsha=get_result(a.passing,True)
    bad,bsha=get_result(a.failing,False)
    d=SVG()
    h=900+29*max(0,len(list(rows(bad['changes']['actual'])))-3)+29*(count(bad['changes']['unexpected'])+count(bad['changes']['missing']))
    d.rect(0,0,WIDTH,h,INK,0)
    # Original mark, matching logo.svg
    d.rect(45,40,90,90,"#213D53",20)
    d.add('<path d="M58 69 90 53 122 69 90 85Z" fill="#6BC2C2"/><path d="M58 76 86 91v27l-28-15Z" fill="#88A6BB"/><path d="M94 91 122 76v27l-28 15Z" fill="#2D777D"/><path d="m98 95 7 7 13-14" stroke="#FFF0BE" stroke-width="5" stroke-linecap="round" stroke-linejoin="round" fill="none"/>')
    d.t(159,78,"NoteInvariant",34,"#F5F7F8",750)
    d.t(160,108,"THE VAULT IS THE CONTRACT",15,TEAL,650)
    d.t(45,184,"A regression is a change you did not approve.",42,"#FFFFFF",750)
    d.t(47,226,"Real CLI output · synthetic filesystem scenarios · no Obsidian runtime executed",21,"#B8CEDA",500)
    w=658
    h1=card(d,45,265,w,good,gsha)
    h2=card(d,737,265,w,bad,bsha)
    y=265+max(h1,h2)+44
    d.rect(45,y,1350,97,"#213D53",15)
    d.t(70,y+36,"Observe exact changes. Preserve the notes outside the contract.",23,TEAL,700)
    d.t(70,y+68,"Elapsed and CPU time describe Python operations only. This is not an app compatibility or security certification.",17,"#F5F7F8",450)
    a.output.write_text(d.svg(h),encoding="utf-8")

if __name__ == "__main__":
    main()
