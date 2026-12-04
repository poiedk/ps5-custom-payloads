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

def approved_custom(s):
    """Load a reviewed PNG from custom_icons/ when present."""
    path=Path(__file__).resolve().parent/'custom_icons'/(s['id']+'.png')
    if not path.is_file():
        return None
    with Image.open(path) as asset:
        return asset.convert('RGBA').resize((128,128),Image.Resampling.LANCZOS)

def custom(s):
    # Shared, small-screen-safe neon design. Official artwork is preferred by build_icons.
    variants = {
        'lpz-framegen': ('LPZ', 'FPS', None, '#A855F7', 'pad', None),
        'ps5-mvfg-base': ('MVFG', None, 'BASE', '#22D3EE', 'pad', None),
        'ps5-mvfg-auto-baseps5': ('MVFG', 'AUTO', 'BASE', '#22D3EE', 'pad', None),
        'ps5-mvfg-auto-mvfg120': ('MVFG', 'AUTO', '120HZ', '#E879F9', 'pad', None),
        'ps5-mvfg-fwprobe': ('MVFG', 'PROBE', None, '#38BDF8', 'chip', 'FW'),
        'ps5-mvfg-lsfg60': ('MVFG', None, 'LSFG', '#FACC15', 'screen', '60'),
        'ps5-mvfg-mvfg120': ('MVFG', None, '120HZ', '#4ADE80', 'screen', '120'),
    }
    # Render at 4x and downsample for smooth neon edges and typography.
    scale = 4
    im = Image.new('RGBA', (128*scale, 128*scale), '#080E22')
    raw = ImageDraw.Draw(im)
    class ScaledDraw:
        def coords(self, xy):
            if isinstance(xy[0], (tuple, list)):
                return [(x*scale, y*scale) for x,y in xy]
            return tuple(v*scale for v in xy)
        def rounded_rectangle(self, xy, **kw):
            kw['radius'] = kw.get('radius',0)*scale
            kw['width'] = kw.get('width',1)*scale
            raw.rounded_rectangle(self.coords(xy), **kw)
        def line(self, xy, **kw):
            kw['width'] = kw.get('width',1)*scale
            raw.line(self.coords(xy), **kw)
        def ellipse(self, xy, **kw):
            kw['width'] = kw.get('width',1)*scale
            raw.ellipse(self.coords(xy), **kw)
        def text(self, xy, value, **kw):
            raw.text(self.coords(xy), value, **kw)
    d = ScaledDraw()
    def finish():
        return im.resize((128,128), Image.Resampling.LANCZOS)
    def font(size):
        try: return ImageFont.truetype('DejaVuSans-Bold.ttf', size*scale)
        except OSError: return ImageFont.load_default(size=size*scale)
    variant = variants.get(s['id'])
    if not variant:
        d.rounded_rectangle((4,4,123,123),radius=22,outline='#22D3EE',width=4)
        d.text((64,60),'DK',font=font(43),anchor='mm',fill='white')
        return finish()
    title,detail,model,accent,symbol,value = variant
    # One quiet frame and a consistent layout. Avoid microtype at 64px.
    d.rounded_rectangle((4,4,123,123),radius=22,outline=accent,width=4)
    d.rounded_rectangle((10,10,117,117),radius=18,outline='#294267',width=1)
    d.text((64,27),title,font=font(24 if len(title)<=4 else 20),anchor='mm',fill='#F8FAFF')
    # Identical normalized DualSense-inspired outline wherever a controller appears.
    # No resize or layout shifts for AUTO: draw the same points in every variant.
    if symbol == 'pad':
        points=[(28,53),(33,47),(42,44),(51,47),(77,47),(86,44),(95,47),
                (100,53),(105,72),(103,79),(98,81),(91,77),(83,68),
                (45,68),(37,77),(30,81),(25,79),(23,72)]
        d.line(points+[points[0]],fill=accent,width=4,joint='curve')
        d.line((36,57,46,57),fill=accent,width=2)
        d.line((41,52,41,62),fill=accent,width=2)
        for x,y in ((88,54),(95,59),(88,64),(81,59)):
            d.ellipse((x-2,y-2,x+2,y+2),fill=accent)
        d.ellipse((49,61,55,67),outline=accent,width=2)
        d.ellipse((73,61,79,67),outline=accent,width=2)
    elif symbol == 'screen':
        d.rounded_rectangle((31,47,97,79),radius=5,outline=accent,width=4)
        d.line((64,80,64,87),fill=accent,width=3)
        d.line((50,88,78,88),fill=accent,width=3)
        d.text((64,62),value,font=font(24),anchor='mm',fill='#F8FAFF')
    elif symbol == 'chip':
        d.rounded_rectangle((42,46,86,84),radius=5,outline=accent,width=4)
        for n in (50,62,74):
            d.line((n,40,n,46),fill=accent,width=2)
            d.line((n,84,n,90),fill=accent,width=2)
        d.text((64,64),value,font=font(18),anchor='mm',fill='#F8FAFF')
    if detail:
        # AUTO lives below the controller, never overlapping or shrinking it.
        d.text((64,91),detail,font=font(16 if detail=='AUTO' else 13),
               anchor='mm',fill='#F8FAFF')
    if model:
        d.rounded_rectangle((32,103,96,119),radius=7,fill=accent)
        d.text((64,111),model,font=font(12),anchor='mm',fill='#071127')
    elif not detail:
        d.text((64,109),'FRAMEGEN',font=font(11),anchor='mm',fill=accent)
    return finish()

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
            old_data=previous_icons.get(old.get('icon_key'))
            approved=approved_custom(s)
            # Preserve the already published image until a reviewed custom asset
            # is committed. Never replace a previously official icon on a
            # temporary upstream lookup failure.
            retain_first=(old.get('icon_source') in ('upstream','retained'))
            def retained_image():
                if not isinstance(old_data,str) or not old_data.startswith('data:image/png;base64,'):
                    return None
                try:
                    raw=base64.b64decode(old_data.split(',',1)[1],validate=True)
                    with Image.open(io.BytesIO(raw)) as old_image:
                        return old_image.convert('RGBA')
                except Exception:
                    return None
            retained=retained_image()
            if retain_first and retained is not None:
                im=retained
                report[s['id']]={'type':'retained','reason':str(e)}
            elif approved is not None:
                im=approved
                report[s['id']]={'type':'custom','reason':str(e)}
            elif retained is not None:
                im=retained
                report[s['id']]={'type':'retained','reason':str(e)}
            else:
                im=custom(s)
                report[s['id']]={'type':'custom','reason':str(e)}
        data=bounded_png(im)
        key=hashlib.sha256(data).hexdigest()
        icons[key]='data:image/png;base64,'+base64.b64encode(data).decode('ascii')
        entry['icon_key']=key
        entry['icon_source']=report[s['id']]['type']
    return {'icons':icons},report
