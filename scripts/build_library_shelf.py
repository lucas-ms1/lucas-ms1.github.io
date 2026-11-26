"""Build the portable HTML, embedding every locally saved cover image."""
import base64
import html
import json
from pathlib import Path
from collections import Counter
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]

def spine_style(file):
    """Carry the cover's color bands onto a typographic spine."""
    with Image.open(file) as source:
        image=source.convert('RGB').resize((48,72)).quantize(colors=8).convert('RGB')
    bands=[]
    for y in range(0,72,6):
        # Dominant colors avoid transferring tiny cover lettering to the spine.
        color=Counter(image.crop((0,y,48,y+6)).getdata()).most_common(1)[0][0]
        bands.append(color)
    stops=[]
    for i,color in enumerate(bands):
        hex_color='#'+''.join(f'{v:02x}' for v in color)
        stops.append(f'{hex_color} {i*100/12:.2f}% {(i+1)*100/12:.2f}%')
    def luminance(color):
        channels=[v/255 for v in color]
        linear=[v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in channels]
        return sum(v*w for v,w in zip(linear,(.2126,.7152,.0722)))
    light=sum(luminance(c) for c in bands[2:10])/8
    text='#171717' if light>.179 else '#ffffff'
    return {'spineBackground':'linear-gradient(180deg,'+','.join(stops)+')','spineText':text}

def build():
    books=json.loads((ROOT/'library-catalog.json').read_text(encoding='utf-8'))
    for b in books:
        if b.get('coverFile'):
            file=ROOT/b['coverFile']
            if file.is_file():
                b.update(spine_style(file))
                mime='image/'+('jpeg' if file.suffix.lower() in ('.jpg','.jpeg') else file.suffix.lstrip('.'))
                b['embeddedCover']='data:'+mime+';base64,'+base64.b64encode(file.read_bytes()).decode()
    import re
    css=(ROOT/'library-bookshelf.css').read_text(encoding='utf-8')
    js=(ROOT/'library-bookshelf.js').read_text(encoding='utf-8')
    count=sum('embeddedCover' in b for b in books)
    page=(ROOT/'scripts'/'library-template.html').read_text(encoding='utf-8')
    def replace_section(match):
        section=match.group(0)
        category=re.search(r'id="([^"]+)"',section).group(1)
        items=[]
        for b in books:
            if b['category']!=category:continue
            style='--spine:'+b.get('spineBackground','#69736d')+';--spine-text:'+b.get('spineText','#ffffff')+';--book-height:'+str(204+int(b['id'])*17%35)+'px'
            label=html.escape(b['title']+' by '+b['author'],quote=True)
            items.append('<div class="book-slot"><button class="shelf-book" data-book="'+b['id']+'" style="'+style+'" aria-label="Pull out '+label+'" aria-haspopup="dialog" title="'+label+'"><span class="spine-title">'+html.escape(b['title'])+'</span><span class="spine-author">'+html.escape(b['author'])+'</span></button></div>')
        shelf='<div class="bookshelf" aria-label="Books in '+category+'">'+''.join(items)+'</div>'
        # Keep the existing text catalog available when scripts are disabled.
        return re.sub(r'<ul class="book-list">.*?</ul>',lambda m:shelf+'<noscript>'+m.group(0)+'</noscript>',section,flags=re.S)
    page=re.sub(r'<section\b.*?</section>',replace_section,page,flags=re.S)
    page=page.replace('</head>','<style>'+css+'</style></head>')
    modal='''<dialog id="book-reader" aria-labelledby="reader-title"><button class="reader-close" aria-label="Return to shelf">&times;</button><div class="reader-layout"><div class="reader-cover" id="reader-cover"></div><div class="reader-info"><h2 id="reader-title"></h2><p id="reader-description" hidden></p><a id="reader-link" target="_blank" rel="noopener">View book online</a><button id="return-book">Return to shelf</button></div></div></dialog>'''
    data=json.dumps(books,ensure_ascii=False).replace('</','<\\/')
    page=page.replace('</body>',modal+'<script id="catalog" type="application/json">'+data+'</script><script>'+js+'</script></body>')
    (ROOT/'library-prototype.html').write_text(page,encoding='utf-8')
    print(f'Built full shelf: {len(books)} entries, {count} embedded covers.')

if __name__=='__main__':build()
