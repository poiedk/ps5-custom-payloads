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
    # Procedural neon artwork; model badges are explicit, never inferred.
    variants={
        'lpz-framegen':('LPZ','FPS',None,'#16C8EF','screen'),
        'ps5-mvfg-base':('FG','FRAMEGEN','BASE','#22D3EE','pad'),
        'ps5-mvfg-auto-baseps5':('AUTO','FRAMEGEN','BASE','#22D3EE','pad'),
        'ps5-mvfg-auto-mvfg120':('AUTO','120 FPS','PRO','#A78BFA','screen'),
        'ps5-mvfg-fwprobe':('FW','PROBE',None,'#FBBF24','chip'),
        'ps5-mvfg-lsfg60':('60','LSFG','PRO','#34D399','screen'),
        'ps5-mvfg-mvfg120':('120','MVFG','PRO','#A78BFA','screen'),
    }
    im=Image.new('RGBA',(128,128),(0,0,0,0))
    d=ImageDraw.Draw(im)
    d.rounded_rectangle((3,3,124,124),radius=26,fill='#15213D',outline='#22D3EE',width=3)
    d.rounded_rectangle((12,12,115,115),radius=19,outline='#52658D',width=2)
    def font(sz):
        try: return ImageFont.truetype('DejaVuSans-Bold.ttf',sz)
        except OSError: return ImageFont.load_default(size=sz)
    variant=variants.get(s['id'])
    if variant:
        main,subtitle,model,accent,symbol=variant
        # Distinct functional pictograms, kept behind the primary label.
        if symbol=='screen':
            d.rounded_rectangle((23,26,105,79),radius=7,outline=accent,width=4)
            d.line((64,80,64,86),fill=accent,width=3)
            d.line((47,87,81,87),fill=accent,width=3)
        elif symbol=='pad':
            d.rounded_rectangle((18,33,110,82),radius=23,outline=accent,width=4)
            d.line((34,53,48,53),fill=accent,width=3)
            d.line((41,46,41,60),fill=accent,width=3)
            d.ellipse((85,49,91,55),fill=accent)
            d.ellipse((94,58,100,64),fill=accent)
        elif symbol=='chip':
            d.rounded_rectangle((32,28,94,79),radius=8,outline=accent,width=4)
            for x in (42,58,74,90):
                d.line((x,22,x,28),fill=accent,width=2)
                d.line((x,79,x,85),fill=accent,width=2)
            d.ellipse((75,64,91,80),outline=accent,width=3)
            d.line((89,78,99,88),fill=accent,width=3)
        if s['id'].startswith('ps5-mvfg-auto'):
            d.arc((12,13,35,36),start=25,end=315,fill=accent,width=3)
            d.polygon([(34,17),(35,28),(25,24)],fill=accent)
        d.rounded_rectangle((14,13,114,24),radius=5,fill=accent)
        d.text((64,55),main,font=font(26 if len(main)>3 else 31),anchor='mm',fill='#FFFFFF',stroke_width=1,stroke_fill='#15213D')
        d.text((64,99),subtitle,font=font(12),anchor='mm',fill=accent)
        if model:
            d.rounded_rectangle((37,107,91,121),radius=6,fill=accent)
            d.text((64,114),model,font=font(10),anchor='mm',fill='#15213D')
    else:
        d.text((64,58),'DK',font=font(38),anchor='mm',fill='#FFFFFF')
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

PROCEDURAL_IDS = {'lpz-framegen', 'ps5-mvfg-base', 'ps5-mvfg-auto-baseps5', 'ps5-mvfg-auto-mvfg120', 'ps5-mvfg-fwprobe', 'ps5-mvfg-lsfg60', 'ps5-mvfg-mvfg120'}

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
            if old.get('icon_key') and old_data and old_data.startswith('data:image/png;base64,') and s['id'] not in PROCEDURAL_IDS:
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
