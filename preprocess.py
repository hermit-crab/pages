import datetime
import os
import re
import time
from pathlib import Path

import lxml.html
import markdown

TEMPLATE = '''
<!DOCTYPE html>
<html lang='en'>
<head>
<meta charset='UTF-8'>
<meta name='viewport' content='width=device-width, initial-scale=1.0'>
<title>TITLE</title>
<link rel='stylesheet' href='main-style.css'>
</head><body>
<!-- programmatically generated from FNAME -->
<a href='index.html'>← index</a>
<main>BODY</main>
</body></html>
'''


def md(text, **kw):
    kw.setdefault('extensions', ['attr_list'])
    return markdown.markdown(text.replace('\\\n', '<br>\n'), **kw)


class Process:
    def __init__(self, source, dest):
        self.source = source
        self.dest = dest
        self.resources = Path('resources') / Path(source).stem
        self.noref = set()
        self.touched_refs = set()
        self.nofile = set()
        self.process()

    def html_process(self, html):
        doc = lxml.html.fromstring(html)
        for img in doc.iter('img'):
            if img.getparent().tag == 'a':
                continue
            src = img.get('src', '')
            if src.startswith('!'):
                impath = self.resources / src[1:]
                src = impath.as_posix()
            img.set('src', src)
            img.set('alt', Path(src).stem)
            a = lxml.html.Element('a', href=src)
            a.classes.add('imglink')
            img.addprevious(a)
            a.tail, img.tail = img.tail, None
            a.append(img)
        for vid in doc.iter('video'):
            src = vid.get('src', '')
            if src.startswith('!'):
                src = (self.resources / src[1:]).as_posix()
                vid.set('src', src)
        for a in doc.iter('a'):
            href = a.attrib['href']
            if not href.startswith('#'):
                a.set('target', '_blank')
                if href.startswith('!'):
                    href = (self.resources / href[1:]).as_posix()
                    a.set('href', href)
                if '://' not in href and not Path(href).exists():
                    self.nofile.add(href)
        return lxml.html.tostring(doc, encoding='unicode')[5:-6]

    def refs_stasher(self, m):
        title, key = m[1] or m[3], m[2] or m[4]
        stash = self.stash
        v = md(key[1:] if key.startswith('=') else self.refs.get(key, ''))
        if not v:
            self.noref.add(key)
        self.touched_refs.add(key)
        hasimg = 'hasimg' if '<img' in v or '<video' in v else ''
        code = f'info{len(stash)}'
        stash[len(stash)] = v
        return f'<button style="anchor-name: --{code}" class="info {hasimg}" popovertarget="{code}">{title}</button>'

    def process_block(self, text, inline=False):
        text = re.sub(r'\[([^]]*)\]\(\=([^)]+)\)|\[([^]]*)\]\{\=([^}]+)\}', self.refs_stasher, text)
        html = md(text).strip()
        if inline and html.count('<p>') == 1:
            return html[3:-4]
        return html

    def process(self):
        with open(source, encoding='utf8') as f:
            raw = f.read()

        body, refs_text = raw, ''
        if '==refs' in raw:
            body, refs_text = raw.split('\n==refs')

        refs = self.refs = {}
        k = None
        for l in refs_text.strip().splitlines():
            if l.startswith('='):
                k = l[1:].strip()
                refs[k] = ''
                continue
            refs[k] += '\n' + l
        for k, s in refs.items():
            refs[k] = s.strip()

        self.stash = {}

        main_title = re.search(r'^\#\s+(.+)', body, re.MULTILINE)[1]

        body_lines, body, chunk, title, chunk_id = body.splitlines(), '', '', None, None
        for l in body_lines:
            if ' #dropdown' in l:
                if chunk: body += self.process_block(chunk)
                chunk = ''
                title, chunk_id = l.rsplit(' #dropdown', 1)
                chunk_id = chunk_id[1:]
                if not chunk_id:
                    chunk_id = title[1:].casefold().strip().replace(' ', '-')
                    chunk_id = re.sub(r'[^a-zA-Z0-9-]', '', chunk_id)
                    chunk_id = re.sub(r'\-+', '-', chunk_id)
            elif l.replace(' ', '').startswith('#dropdown'):
                assert title
                title_html = self.process_block(title.lstrip("#").strip(), inline=True)
                body += f'\n<details id="{chunk_id}"><summary>{title_html}<a href="#{chunk_id}"></a></summary>{self.process_block(chunk)}</details>'
                chunk = ''
            else:
                chunk += '\n' + l
        body += self.process_block(chunk)

        for i, text in self.stash.items():
            body += f'\n<div id="info{i}" popover="hint" role="tooltip" style="position-anchor: --info{i}">{text}</div>'

        body = self.html_process(body)

        for err, vals in (
            ('no ref for', self.noref),
            ('useless refs', set(self.refs) - self.touched_refs),
            ('no file', self.nofile)
        ):
            if vals:
                print(f'--x {err}: {vals}')
        dest = source.rsplit('.', 1)[0] + '.html'
        with open(dest, 'w', encoding='utf8') as f:
            f.write(TEMPLATE.replace('BODY', body).replace('TITLE', main_title).replace('FNAME', Path(source).name))


if __name__ == '__main__':
    source = 'rank-follow-skill.md'
    # source = 'ow-s17-ranks-on-mmr-scale.md'
    dest = source.rsplit('.', 1)[0] + '.html'
    mtime = None
    while True:
        mtime_new = os.stat(source).st_mtime
        if mtime != mtime_new:
            print(f'{datetime.datetime.now()} writing {dest}')
            Process(source, dest)
            mtime = mtime_new
        time.sleep(.5)
