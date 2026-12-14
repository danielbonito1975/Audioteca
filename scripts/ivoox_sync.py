#!/usr/bin/env python3
"""Lee los feeds RSS de los programas de iVoox listados en ivoox.json
y escribe ivoox-feed.json con los últimos episodios de cada uno.
Lo ejecuta la GitHub Action «Actualizar iVoox». Solo usa la biblioteca estándar."""
import json, re, sys, urllib.request, xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAX_EPIS = 40
IT = '{http://www.itunes.com/dtds/podcast-1.0.dtd}'


def fetch(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (Audioteca; +https://github.com/danielbonito1975/Audioteca)'})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read()


def txt(el, tag):
    x = el.find(tag)
    return (x.text or '').strip() if x is not None and x.text else ''


def secs(d):
    d = (d or '').strip()
    if not d:
        return 0
    if d.isdigit():
        return int(d)
    p = [int(n) for n in d.split(':') if n.isdigit()]
    s = 0
    for n in p:
        s = s * 60 + n
    return s


def iso(d):
    try:
        return parsedate_to_datetime(d).astimezone(timezone.utc).isoformat()
    except Exception:
        return ''


def parse(xml_bytes, pid, nombre):
    root = ET.fromstring(xml_bytes)
    ch = root.find('channel')
    if ch is None:
        raise ValueError('el feed no tiene <channel>')
    img = ''
    ii = ch.find(IT + 'image')
    if ii is not None:
        img = ii.get('href', '')
    if not img:
        img = txt(ch, 'image/url')
    pod = {
        'id': pid,
        'titulo': txt(ch, 'title') or nombre,
        'autor': txt(ch, IT + 'author'),
        'imagen': img,
        'enlace': f'https://www.ivoox.com/podcast_sq_f1{pid}_1.html',
        'episodios': [],
    }
    link = txt(ch, 'link')
    if 'ivoox.com' in link:
        pod['enlace'] = link
    for it in ch.findall('item')[:MAX_EPIS]:
        enc = it.find('enclosure')
        mp3 = enc.get('url', '') if enc is not None else ''
        if not mp3:
            continue
        link = txt(it, 'link')
        m = re.search(r'_(?:rf|mf)_(\d+)_', link + ' ' + mp3)
        ei = it.find(IT + 'image')
        pod['episodios'].append({
            'id': m.group(1) if m else (txt(it, 'guid') or mp3),
            'titulo': txt(it, 'title'),
            'fecha': iso(txt(it, 'pubDate')),
            'duracion': secs(txt(it, IT + 'duration')),
            'mp3': mp3,
            'enlace': link,
            'imagen': ei.get('href', '') if ei is not None else '',
        })
    return pod


def main():
    cfg = json.loads((ROOT / 'ivoox.json').read_text(encoding='utf-8'))
    out = {'actualizado': datetime.now(timezone.utc).isoformat(timespec='seconds'), 'podcasts': []}
    prev = {}
    pf = ROOT / 'ivoox-feed.json'
    if pf.exists():
        try:
            prev = {p['id']: p for p in json.loads(pf.read_text(encoding='utf-8')).get('podcasts', [])}
        except Exception:
            prev = {}
    fallos = 0
    for p in cfg.get('podcasts', []):
        pid = str(p['id']).strip()
        url = f'https://www.ivoox.com/feed_fg_f1{pid}_filtro_1.xml'
        try:
            pod = parse(fetch(url), pid, p.get('nombre', ''))
            print(f"OK  {pod['titulo']}: {len(pod['episodios'])} episodios")
        except Exception as e:
            fallos += 1
            print(f"ERR {p.get('nombre', pid)}: {e}", file=sys.stderr)
            pod = prev.get(pid) or {'id': pid, 'titulo': p.get('nombre', pid), 'autor': '', 'imagen': '',
                                     'enlace': f'https://www.ivoox.com/podcast_sq_f1{pid}_1.html', 'episodios': []}
        out['podcasts'].append(pod)
    pf.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    if fallos and fallos == len(cfg.get('podcasts', [])):
        sys.exit(1)


if __name__ == '__main__':
    main()
