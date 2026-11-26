"""Download public cover art, cache it locally, and embed it in the HTML.

Run on the local PC. No credentials, paid APIs, or publication are involved.
Existing saved covers are reused. Unmatched titles remain on the shelf.
"""
import argparse
import concurrent.futures
import io
import json
import re
import threading
import time
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image, ImageOps
from build_library_shelf import ROOT, build

TIMEOUT=18
lock=threading.Lock()
next_lookup=0.0

def get(url):
    request=urllib.request.Request(url,headers={'User-Agent':'LucasSnellerPersonalLibrary/1.0 (personal cover catalog)','Accept':'image/avif,image/webp,image/*,application/json;q=0.9,*/*;q=0.8'})
    with urllib.request.urlopen(request,timeout=TIMEOUT) as response:
        return response.read(12_000_000)

def normalized(s):
    s=unicodedata.normalize('NFKD',s)
    return re.sub(r'[^a-z0-9]+',' ',s.lower()).strip()

def plausible(book,doc):
    title=normalized(book['title'])
    candidate=normalized(doc.get('title',''))
    # Avoid assigning related books, proceedings years, or other authors.
    title_ok=candidate==title or (len(title)>25 and candidate.startswith(title+' '))
    names={normalized(a).split()[-1] for a in re.split(r'&|,| et al\.',book['author']) if normalized(a)}
    authors=' '.join(doc.get('author_name',[]))
    author_ok=any(name in normalized(authors).split() for name in names)
    return title_ok and author_ok

def lookup(book):
    global next_lookup
    if book.get('catalogNote'):return None
    with lock:
        wait=max(0,next_lookup-time.monotonic())
        if wait:time.sleep(wait)
        next_lookup=time.monotonic()+1.1
    if book.get('lookupIsbn'):
        isbn=book['lookupIsbn']
        # This identifier was checked against a bibliographic source during preparation.
        data=json.loads(get('https://openlibrary.org/api/books?'+urllib.parse.urlencode({'bibkeys':'ISBN:'+isbn,'format':'json','jscmd':'data'})))
        record=data.get('ISBN:'+isbn,{})
        cover=record.get('cover',{})
        url=cover.get('large') or cover.get('medium')
        if url:
            book['sourceUrl']=record.get('url','https://openlibrary.org/isbn/'+isbn)
            book['coverSource']='Open Library · bibliographically matched ISBN'
            return url
        with lock:
            wait=max(0,next_lookup-time.monotonic())
            if wait:time.sleep(wait)
            next_lookup=time.monotonic()+1.1
    params={'title':book['title'],'author':book.get('lookupAuthor',book['author']),'fields':'key,title,author_name,cover_i','limit':5}
    data=json.loads(get('https://openlibrary.org/search.json?'+urllib.parse.urlencode(params)))
    for doc in data.get('docs',[]):
        if doc.get('cover_i') and plausible(book,doc):
            book['sourceUrl']='https://openlibrary.org'+doc['key']
            book['coverSource']='Open Library · matched title and author'
            return 'https://covers.openlibrary.org/b/id/'+str(doc['cover_i'])+'-L.jpg?default=false'
    return None

def save_cover(book,url):
    raw=get(url)
    image=Image.open(io.BytesIO(raw))
    image.load()
    if min(image.size)<60:raise ValueError('Missing or tiny image')
    image=ImageOps.exif_transpose(image).convert('RGB')
    image.thumbnail((600,900),Image.Resampling.LANCZOS)
    # Preserve the entire artwork; do not crop away publisher text.
    destination=ROOT/'assets'/'library-covers'/(book['id']+'.jpg')
    image.save(destination,quality=87,optimize=True)
    book['coverFile']=destination.relative_to(ROOT).as_posix()
    book['coverUrl']=url
    return f'{image.width}x{image.height}'

def process(book):
    if book.get('coverFile') and (ROOT/book['coverFile']).is_file():
        return {'id':book['id'],'title':book['title'],'status':'reused'}
    errors=[]
    candidates=[]
    if book.get('coverUrl'):candidates.append(book['coverUrl'])
    # Publisher thumbnail is an alternative of the SAME identified edition.
    if 'media.springernature.com' in book.get('coverUrl',''):
        isbn=book['coverUrl'].split('/')[-1].split('?')[0].removesuffix('.jpg')
        candidates.append('https://media.springernature.com/w440/springer-static/cover/book/'+isbn+'.jpg')
        candidates.append('https://media.springernature.com/w158/springer-static/cover/book/'+isbn+'.jpg?as=webp')
    for url in candidates:
        try:
            size=save_cover(book,url)
            return {'id':book['id'],'title':book['title'],'status':'saved','dimensions':size,'source':url}
        except Exception as exc:errors.append(str(exc))
    try:
        url=lookup(book)
        if url:
            size=save_cover(book,url)
            return {'id':book['id'],'title':book['title'],'status':'saved','dimensions':size,'source':url}
    except Exception as exc:errors.append(str(exc))
    return {'id':book['id'],'title':book['title'],'status':'unresolved','reason':book.get('catalogNote') or '; '.join(errors) or 'No exact title-and-author cover match'}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--open',action='store_true',help='Open the rebuilt HTML in the default browser')
    args=parser.parse_args()
    books=json.loads((ROOT/'library-catalog.json').read_text(encoding='utf-8'))
    (ROOT/'assets'/'library-covers').mkdir(parents=True,exist_ok=True)
    results=[]
    print('Saving real book covers. Existing files will be reused.',flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        futures={pool.submit(process,b):b for b in books}
        for future in concurrent.futures.as_completed(futures):
            result=future.result();results.append(result)
            print(f"[{len(results)}/{len(books)}] {result['status']}: {result['title']}",flush=True)
            # Checkpoint after each completed book, so interruption is recoverable.
            with lock:
                (ROOT/'library-catalog.json').write_text(json.dumps(books,ensure_ascii=False,indent=2),encoding='utf-8')
    (ROOT/'library-cover-download-report.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
    build()
    unresolved=[r for r in results if r['status']=='unresolved']
    print(f"\n{len(books)-len(unresolved)}/{len(books)} entries have local covers. All {len(books)} remain visible.")
    if unresolved:print('Unresolved entries are listed in library-cover-download-report.json.')
    if args.open:
        import os
        os.startfile(str(ROOT/'library-prototype.html'))

if __name__=='__main__':main()
