import json, os, re, urllib.request, pathlib, sys, hashlib
from payload_icons import build_icons
ROOT = pathlib.Path(__file__).resolve().parent
OUT = ROOT / 'payloads_v2.json'
def get(repo):
    headers = {'Accept':'application/vnd.github+json','User-Agent':'dk-custom-catalog','X-GitHub-Api-Version':'2022-11-28'}
    if os.getenv('GITHUB_TOKEN'):
        headers['Authorization'] = 'Bearer ' + os.environ['GITHUB_TOKEN']
    with urllib.request.urlopen(urllib.request.Request('https://api.github.com/repos/'+repo+'/releases?per_page=30',headers=headers),timeout=30) as response:
        return json.load(response)
def get_codeberg(repo):
    url='https://codeberg.org/api/v1/repos/'+repo+'/releases?limit=30'
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'dk-custom-catalog','Accept':'application/json'}),timeout=30) as response:
        return json.load(response)
def codeberg_digest(s,r,a):
    base='https://codeberg.org/'+s['repo']+'/releases/download/'
    for side in r['assets']:
        if side['name'].lower() not in (a['name'].lower()+'.sha256','sha256sums','sha256sums.txt'):
            continue
        url=side['browser_download_url']
        if not url.lower().startswith(base.lower()):
            raise ValueError('unexpected checksum URL')
        with urllib.request.urlopen(url,timeout=30) as response:
            raw=response.read(65537).decode('utf-8')
        for line in raw.splitlines():
            m=re.fullmatch(r'([a-fA-F0-9]{64})(?:\s+\*?(.+))?',line.strip())
            if m and ((not m[2] and side['name'].lower()==a['name'].lower()+'.sha256') or m[2]==a['name']):
                return 'sha256:'+m[1]
    return ''
def asset_digest(asset, url):
    digest = asset.get('digest') or ''
    if re.fullmatch(r'sha256:[a-fA-F0-9]{64}', digest):
        return digest
    h = hashlib.sha256()
    total = 0
    with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent':'dk-custom-catalog'}), timeout=60) as response:
        while True:
            chunk = response.read(1024 * 1024)
            if not chunk:
                break
            total += len(chunk)
            if total > 100 * 1024 * 1024:
                raise ValueError('asset exceeds 100 MiB')
            h.update(chunk)
    if not total:
        raise ValueError('empty release asset')
    return 'sha256:' + h.hexdigest()

def select(s, releases):
    releases = sorted(releases, key=lambda r: r.get('published_at') or r.get('created_at') or '', reverse=True)
    for r in releases:
        if r['draft'] or (r['prerelease'] and not s.get('prerelease')):
            continue
        assets = [a for a in r['assets'] if re.fullmatch(s['pattern'],a['name'],re.I)]
        if len(assets)>1:
            raise ValueError('ambiguous assets')
        if not assets:
            continue
        a=assets[0]
        url=a['browser_download_url']
        host='https://codeberg.org/' if s.get('provider')=='codeberg' else 'https://github.com/'
        if not url.lower().startswith((host+s['repo']+'/releases/download/').lower()):
            raise ValueError('unexpected download URL')
        digest = (codeberg_digest(s,r,a) or asset_digest(a,url)) if s.get('provider')=='codeberg' else asset_digest(a,url)
        return dict(id=s['id'],name=s['name'],filename=s['id']+'.elf',url=url,source_direct=url,version=r['tag_name'],last_update=r['published_at'][:10],category='Utilities & Tools',checksum=digest[7:].lower(),source=host+s['repo']+'/releases',description=('MANUAL LAUNCH ONLY. Bundles kstuff-lite and ShadowMountPlus; may conflict with an existing jailbreak payload chain. Verify PS5 firmware 13.60 and active services before running.' if s['id']=='titan-core' else s.get('description','Verify firmware compatibility before use.')))
    raise ValueError('no matching release asset')
def write(path,data):
    path.write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n')
def main():
    previous={x['id']:x for x in json.loads(OUT.read_text())['payloads']} if OUT.exists() else {}
    results=[]; errors=[]
    sources=json.loads((ROOT/'sources.json').read_text())
    for s in sources:
        try:
            results.append(select(s,(get_codeberg(s['repo']) if s.get('provider')=='codeberg' else get(s['repo']))))
        except Exception as e:
            errors.append(s['id']+': '+str(e))
            if s['id'] in previous:
                results.append(previous[s['id']])
    for e in errors:
        print(e,file=sys.stderr)
    if not results:
        raise SystemExit('No qualifying assets; refusing to overwrite catalog')
    previous_icons=json.loads((ROOT/'icons.json').read_text()).get('icons',{}) if (ROOT/'icons.json').exists() else {}
    icons,icon_report=build_icons(results,{s['id']:s for s in sources},previous,previous_icons)
    # Keep historical icons for payloads already installed in PLDMGR.
    icons['icons'] = {**previous_icons, **icons['icons']}
    write(ROOT/'icons.json',icons)
    write(OUT,{'name':'DK PS5 Custom Payloads','icons_url':'icons.json','payloads':results})
    write(ROOT/'payloads.json',results)
    write(ROOT/'status.json',{'warnings':errors,'icons':icon_report})
if __name__=='__main__':
    main()
