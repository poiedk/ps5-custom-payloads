import base64, hashlib, io, json, os, re, urllib.request
from urllib.parse import quote
from pathlib import Path, PurePosixPath
from PIL import Image, ImageDraw, ImageFont
Image.MAX_IMAGE_PIXELS = 16000000
LIMIT = 3*1024*1024

def fetch(url, api=False):
    headers={'User-Agent':'dk-custom-catalog'}
    if api and url.startswith('https://api.github.com/') and os.getenv('GITHUB_TOKEN'):
        headers['Authorization']='Bearer '+os.environ['GITHUB_TOKEN']
    with urllib.request.urlopen(urllib.request.Request(url,headers=headers),timeout=15) as response:
        data=response.read(LIMIT+1)
    if len(data)>LIMIT:
        raise ValueError('image or metadata too large')
    return data

def official(s):
    repo=s['repo']
    cb=s.get('provider')=='codeberg'
    api=('https://codeberg.org/api/v1/repos/' if cb else 'https://api.github.com/repos/')+repo
    branch=json.loads(fetch(api,True))['default_branch']
    tree=json.loads(fetch(api+'/git/trees/'+quote(branch,safe='')+'?recursive=1',True))
    candidates=[]
    for item in tree.get('tree',[]):
        p=item.get('path','')
        if item.get('type')!='blob' or item.get('size',0)>LIMIT:
            continue
        path=PurePosixPath(p)
        if path.suffix.lower() not in ('.png','.jpg','.jpeg','.webp','.ico'):
            continue
        if any(x.lower() in ('vendor','third_party','node_modules','dependencies','screenshots','examples','tests','lib','libs') for x in path.parts[:-1]):
            continue
        stem=path.stem.lower()
        if not re.search(r'(^|[-_ ])(logo|icon|icon0|appicon|favicon)([-_ ]|$)',stem):
            continue
        score=0 if 'logo' in stem else 1 if stem in ('icon','icon0','appicon') else 2
        candidates.append((score,len(path.parts),p))
    for _,__,p in sorted(candidates)[:5]:
        url=('https://codeberg.org/'+repo+'/raw/branch/' if cb else 'https://raw.githubusercontent.com/'+repo+'/')+quote(branch,safe='')+'/'+quote(p,safe='/')
        try:
            with Image.open(io.BytesIO(fetch(url))) as im:
                im=im.convert('RGBA')
                if min(im.size)<24: continue
                im.thumbnail((116,116),Image.Resampling.LANCZOS)
                canvas=Image.new('RGBA',(128,128),(0,0,0,0))
                canvas.alpha_composite(im,((128-im.width)//2,(128-im.height)//2))
                return canvas,url
        except Exception:
            continue
    raise ValueError('no eligible upstream logo')

def custom(s):
    # All custom artwork is drawn at build time; no custom PNG assets are read.
    ident=s['id']
    variants={
        'lpz-framegen':('LPZ','FRAMEGEN','#16C8EF'),
        'ps5-mvfg-auto-baseps5':('AUTO','BASE PS5','#22D3EE'),
        'ps5-mvfg-auto-mvfg120':('AUTO','MVFG 120','#A78BFA'),
        'ps5-mvfg-base':('MVFG','BASE','#22D3EE'),
        'ps5-mvfg-fwprobe':('FW','PROBE','#FBBF24'),
        'ps5-mvfg-lsfg60':('LSFG','60 FPS','#34D399'),
        'ps5-mvfg-mvfg120':('MVFG','120 FPS','#A78BFA'),
    }
    im=Image.new('RGBA',(128,128),(0,0,0,0))
    d=ImageDraw.Draw(im)
    d.rounded_rectangle((3,3,124,124),radius=26,fill='#15213D',outline='#22D3EE',width=3)
    d.rounded_rectangle((12,12,115,115),radius=19,outline='#52658D',width=2)
    if ident in variants:
        main,subtitle,accent=variants[ident]
        d.rounded_rectangle((20,18,108,23),radius=2,fill=accent)
        try:
            title_font=ImageFont.truetype('DejaVuSans-Bold.ttf',27 if len(main)>3 else 34)
            sub_font=ImageFont.truetype('DejaVuSans-Bold.ttf',13)
        except OSError:
            title_font=ImageFont.load_default(size=26)
            sub_font=ImageFont.load_default(size=13)
        d.text((64,60),main,font=title_font,anchor='mm',fill='#FFFFFF')
        d.text((64,92),subtitle,font=sub_font,anchor='mm',fill=accent)
    else:
        # Shared DK fallback when neither official nor dedicated custom artwork exists.
        try: font=ImageFont.truetype('DejaVuSans-Bold.ttf',38)
        except OSError: font=ImageFont.load_default(size=38)
        d.text((64,58),'DK',font=font,anchor='mm',fill='#FFFFFF')
        d.rounded_rectangle((36,86,92,92),radius=3,fill='#22D3EE')
    return im

def bounded_png(im):
    for size in (128,112,96,80,64,48,32):
        canvas=im.copy()
        canvas.thumbnail((size,size),Image.Resampling.LANCZOS)
        for colors in (256,128,64,32,16):
            buf=io.BytesIO()
            canvas.quantize(colors=colors,method=Image.Quantize.FASTOCTREE).save(buf,format='PNG',optimize=True)
            data=buf.getvalue()
            if len('data:image/png;base64,')+4*((len(data)+2)//3)<=12288:
                return data
    raise ValueError('icon cannot fit PLDMGR limit')

def build_icons(results,sources,previous=None,previous_icons=None):
    icons={}; report={}
    previous=previous or {}
    previous_icons=previous_icons or {}
    for entry in results:
        s=sources[entry['id']]
        try:
            im,source=official(s)
            report[s['id']]={'type':'upstream','url':source}
        except Exception as e:
            old=previous.get(s['id'],{})
            old_key=old.get('icon_key')
            old_data=previous_icons.get(old_key)
            if old_data and old_data.startswith('data:image/png;base64,'):
                try:
                    raw=base64.b64decode(old_data.split(',',1)[1],validate=True)
                    with Image.open(io.BytesIO(raw)) as old_image:
                        im=old_image.convert('RGBA')
                    source='previous catalog'
                    report[s['id']]={'type':'retained','reason':str(e)}
                except Exception:
                    im=custom(s)
                    report[s['id']]={'type':'custom','reason':str(e)}
            else:
                im=custom(s)
                report[s['id']]={'type':'custom','reason':str(e)}
        data=bounded_png(im)
        key=hashlib.sha256(data).hexdigest()
        icons[key]='data:image/png;base64,'+base64.b64encode(data).decode('ascii')
        entry['icon_key']=key
    return {'icons':icons},report
