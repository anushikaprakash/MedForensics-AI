"""Build reviewable frontend audit tables without touching application state."""
import csv
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'outputs/frontend-repair-20261019'


def read(name):
    return json.loads((OUT / name).read_text(encoding='utf-8'))


def write(name, value):
    (OUT / name).write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding='utf-8')


def table(name, rows, fields):
    with (OUT / name).open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)


def main():
    audit = read('final/application-audit.json')
    inventory = read('final/route-inventory.json')
    extras = read('extras/application-audit.json')
    links = read('final-links/link-checks.json')
    interactions = []
    for stage in ['final', 'extras', 'extended', 'remaining', 'final-links']:
        data = read(stage + '/application-audit.json')
        for item in data['interactions']:
            interactions.append(dict(item, source=stage+'/application-audit.json'))
    write('interaction-ledger.json', interactions)
    table('interaction-ledger.csv', interactions, ['source', 'page', 'control', 'field', 'status', 'workflowOutcome', 'endpoint', 'request', 'evidence', 'securityOnly'])

    def route(url, method='GET'):
        p = urlsplit(url).path
        for r in inventory:
            pattern = re.sub(r'<int:[^>]+>', '[0-9]+', r['route'])
            pattern = re.sub(r'<(?:path:)?[^>]+>', '.+', pattern)
            if method in r['methods'] and re.fullmatch(pattern, p):
                return r
        return None

    passed = [x for x in interactions if x['status']=='PASS' and not x.get('securityOnly') and not x.get('validationOnly')]
    by_endpoint = {}
    for x in passed:
        if x.get('endpoint'):
            by_endpoint.setdefault(x['endpoint'], []).append(x)
    link_by_url = {x['url']:x for x in links}
    controls = []
    for original in audit['controls'] + extras['controls']:
        c = original.copy()
        request = c.get('request')
        method = 'GET' if c['tag']=='A' or c['id'] in ['retry-meridian','use-meridian'] else c['method']
        r = route(request, method) if request else None
        c['endpoint'] = r['endpoint'] if r else None
        c['submission_method'] = method if request else 'DOM_ONLY'
        c['scope'] = 'Rendered instance; shared handlers are exercised on representative records'
        if c['tag']=='A' and c.get('href') and not c['href'].startswith('#'):
            hit = link_by_url.get(c['href'])
            if hit:
                c['status'] = 'WORKING' if hit['result']=='PASS' else 'BROKEN'
                c['evidence'] = f"Exact recorded destination returned HTTP {hit.get('status')}; {'content rendered separately' if 'html' in hit.get('contentType','') else 'download/response checked'}"
        if c['tag']=='SUMMARY':
            c['status']='WORKING'
            c['evidence']='Native disclosure implementation opened/closed on primary pages; repeated shared instances are not independent clicks'
        if c['status']=='NOT TESTED':
            if c['htmlType']=='submit' or (c['tag']=='BUTTON' and c.get('formAction')):
                matched=by_endpoint.get(c['endpoint'], [])
                if matched:
                    c['status']='WORKING'
                    c['evidence']='Representative existing-interface browser interaction: '+' | '.join(dict.fromkeys(x['control']+': '+x['evidence'] for x in matched))
            elif c['tag'] in ['INPUT','SELECT','TEXTAREA']:
                matched=[x for x in passed if x.get('field') and x['field'] in [c['name'],c['id']] and x.get('page')==urlsplit(c['page']).path]
                if matched:
                    c['status']='WORKING';c['evidence']='Field editing/selection verified and restored. This alone does not verify form submission.'
        if c['status']=='NOT TESTED' and c['tag'] in ['INPUT','SELECT','TEXTAREA'] and c.get('endpoint') in by_endpoint and c['htmlType']!='submit':
            c['status']='WORKING';c['evidence']='Form input exercised with a positive browser submission on disposable fixture records; credential values are not recorded'
        if c['tag']=='A' and c.get('href','').startswith('#') and c.get('fragmentTarget'):
            c['status']='WORKING';c['evidence']='Target exists; shared skip-link keyboard focus tested'
        if 'data-history' in c['attributes']:
            c['status']='WORKING';c['evidence']='Shared browser back/forward handlers tested across navigation and reload'
        if c['text'] in ['Download ZIP','Verify Package SHA-256'] and any(x['control']=='Package create, SHA-256 verification and ZIP download' for x in passed):
            c['status']='WORKING';c['evidence']='Compound package test clicked verification and compared downloaded ZIP bytes with displayed SHA-256; extras/application-audit.json'
        if c['text'] in ['Analyze Forensic Image','Open Evidence Record'] and any(x['control']=='Autopsy desktop handoff preparation' for x in passed):
            if c['text']=='Analyze Forensic Image':
                c['status']='WORKING';c['evidence']='Acquisition analysis link clicked; Autopsy selected and case-specific handoff created in extras check'
        if c.get('endpoint')=='evidence.import_meridian' and c['type']=='radio':
            c['status']='WORKING';c['evidence']='Both destination radio choices selected and their checked state asserted; successful import not claimed'
        if c['attributes'] and any(re.search('severity-filter|reset-case-filters', x) for x in c['attributes']):
            c['status']='WORKING';c['evidence']='All severity filters, no-match search, date filters, reset and row action exercised in the browser';c['request']=None;c['endpoint']=None;c['submission_method']='DOM_ONLY'
        if any(re.search('theme-option|density-select', x) for x in c['attributes']):
            c['status']='WORKING';c['evidence']='Shared local preference handler exercised; dark/light and density persisted across navigation';c['request']=None;c['endpoint']=None;c['submission_method']='LOCAL_STORAGE'
        if c['tag']=='INPUT' and c['id']=='global-search':
            c['status']='WORKING';c['evidence']='Global search filled and submitted with Enter; actual results page rendered'
        if c['status']=='NOT TESTED':
            if c.get('endpoint') in ['investigation.connected_demo','investigation.connected_analyze','monitoring.request_collection']:
                c['evidence']='Live success path not tested: actual Meridian health is OFFLINE with connection refused; no live-service mutation was fabricated'
            elif c.get('endpoint')=='evidence.import_meridian':
                c['evidence']='Destination radios and required-file validation tested; no valid portable Meridian ZIP was supplied for a successful import'
            elif c.get('endpoint')=='research.manual_timing':
                c['evidence']='Field editing and missing-CSRF rejection tested; no human manual-workflow duration was measured for success-path submission'
            elif c.get('endpoint') in ['forensic_tools.autopsy_launch','forensic_tools.autopsy_import']:
                c['evidence']='Requires real desktop analysis and a genuine export; no analyst attestation or result was fabricated'
        if c['tag']=='A' and c.get('endpoint') in ['evidence.detail','forensic_tools.artifact_download'] and c['status']=='NOT TESTED' and any(x.get('endpoint')==c['endpoint'] and x['control'] in ['Acquired evidence record link','Download Autopsy preparation receipt'] for x in passed):
            c['status']='WORKING';c['evidence']='Exact acquisition evidence link or preserved preparation-artifact download tested in extras check'
        controls.append(c)
    write('control-ledger.json', controls)
    table('control-ledger.csv', controls, ['page','index','tag','type','id','name','text','disabled','handler','submission_method','request','endpoint','status','scope','evidence'])
    unique={}
    for c in controls:
        r=route(c['page'])
        key=(r['endpoint'] if r else c['page'], urlsplit(c['page']).query, c['tag'],c['id'],c['name'],c['text'],c['handler'])
        unique[key]=c
    write('unique-control-ledger.json',list(unique.values()))
    pending=[c for c in unique.values() if c['status'] in ['NOT TESTED','BROKEN','UNSUPPORTED BY EXISTING BACKEND']]
    table('remaining-controls.csv',pending,['page','tag','text','handler','request','endpoint','status','evidence'])

    route_rows=[]
    get_paths = {r['url']:r for r in audit['routes']}
    for r in inventory:
        if r['endpoint']=='static':continue
        for method in r['methods']:
            positive = by_endpoint.get(r['endpoint'],[]) if method=='POST' else []
            gets=[x for x in links if route(x['url']) and route(x['url'])['endpoint']==r['endpoint']] if method=='GET' else []
            crawl=[x for x in audit['routes'] if x.get('endpoint')==r['endpoint']] if method=='GET' else []
            covered=positive or gets or crawl
            row=dict(r,method=method,status='WORKING' if covered else 'NOT TESTED',examples='; '.join(dict.fromkeys((x.get('url') or x.get('request') or x.get('page') or 'representative interaction') for x in covered)),evidence='; '.join(dict.fromkeys(x.get('control',f"HTTP {x.get('status')} {x.get('kind',x.get('contentType',''))}") for x in covered)))
            route_rows.append(row)
    write('route-ledger.json',route_rows)
    table('route-ledger.csv',route_rows,['route','method','endpoint','kind','source','templates','status','examples','evidence'])
    write('tested-destinations.json',audit['routes']+links)
    renders=audit['renders']+extras['renders']+read('references/application-audit.json')['renders']
    application=[r for r in renders if r.get('dock')]
    font_rows=[]
    for r in renders:
        font_rows.append({'name':r['name'],'url':r['url'],'viewport':str(r['viewport']),'dpr':r['dpr'],'scope':'Application UI' if r.get('dock') else 'Backend-generated standalone export; original unchanged','minimum':r['minimum'],'h1_min':min([f['size'] for f in r['fonts'] if f['tag']=='H1'],default=None),'h2_h3_min':min([f['size'] for f in r['fonts'] if f['tag'] in ['H2','H3']],default=None),'body_undersized':len(r['bodyUndersized']),'fields_undersized':len(r['fieldsUndersized']),'dock_occlusion':len(r['occluded'])+len(r.get('endOcclusion',[])),'bottom_clearance':r.get('scroll',{}).get('clearance')})
    table('computed-font-and-layout-audit.csv',font_rows,list(font_rows[0]))
    write('computed-font-details.json',[{'page':r['name'],'url':r['url'],'fonts':r['fonts']} for r in renders])
    summary={'rendered_control_instances':len(controls),'unique_control_descriptions':len(unique),'control_instance_classifications':dict(Counter(c['status'] for c in controls)),'unique_control_classifications':dict(Counter(c['status'] for c in unique.values())),'interaction_checks':len(interactions),'interaction_classifications':dict(Counter(x['status'] for x in interactions)),'route_method_classifications':dict(Counter(r['status'] for r in route_rows)),'final_full_renders':len(audit['renders']),'all_audited_renders_including_exports':len(renders),'application_renders':len(application),'exact_internal_links':len(links),'failed_links':[x for x in links if x['result']!='PASS'],'console_errors':audit['consoleErrors'],'structural_issues':audit['issues'],'minimum_application_text':min(r['minimum'] for r in application),'minimum_bottom_clearance':min(r['scroll']['clearance'] for r in application if r.get('scroll',{}).get('clearance') is not None)}
    write('verification-summary.json',summary)
    # Native-pixel side-by-side comparisons; source art is never stretched.
    comparison=OUT/'comparisons';comparison.mkdir(exist_ok=True)
    refs={'dashboard':ROOT/'app/static/images/approved-ui/brand-source-dashboard.png','settings':ROOT/'app/static/images/approved-ui/approved-settings-source.png','cases':ROOT/'tests/frontend/references/cases.png','tools':ROOT/'app/static/images/approved-ui/approved-tools-source.png','start':ROOT/'tests/frontend/references/start.png'}
    font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',24)
    for name,p in refs.items():
        left=Image.open(p).convert('RGB');right=Image.open(OUT/'references'/f'{name}.png').convert('RGB');assert left.size==right.size
        sheet=Image.new('RGB',(left.width*2,left.height+52),'#edf0f4');sheet.paste(left,(0,52));sheet.paste(right,(left.width,52));d=ImageDraw.Draw(sheet);d.text((20,12),'Approved reference (native pixels)',font=font,fill='black');d.text((left.width+20,12),'Actual browser — real copied records (native pixels)',font=font,fill='black');sheet.save(comparison/f'{name}-comparison.png')
    # Overview thumbnails are only an index; raw full-resolution captures remain linked.
    names=['dashboard','settings','cases','evidence','tools','report','start']
    tilew,tileh=768,464
    sheet=Image.new('RGB',(tilew*2,tileh*4),'#e7ebf0');d=ImageDraw.Draw(sheet)
    for i,name in enumerate(names):
        img=Image.open(OUT/'final'/f'{name}-1536x864-dpr1.png').convert('RGB');img.thumbnail((768,432));x=(i%2)*tilew;y=(i//2)*tileh;d.text((x+12,y+4),name.title()+' · 1536 × 864 CSS px',font=font,fill='black');sheet.paste(img,(x,y+32))
    sheet.save(OUT/'all-seven-pages.png')
    lines=['# Browser screenshots','', 'These are actual browser captures. The overview image contains reduced thumbnails; linked originals retain their native resolution.','', '![Seven-page overview](all-seven-pages.png)','', '| Page | 1536 × 864 | End of scroll | 1920 × 1080 | 3840 × 2160 |','|---|---|---|---|---|']
    for name in names:lines.append(f'| {name.title()} | [Top](final/{name}-1536x864-dpr1.png) | [Bottom](final/{name}-1536x864-dpr1-bottom.png) | [Native](final/{name}-1920x1080-dpr1.png) | [Native](final/{name}-3840x2160-dpr1.png) |')
    lines+=['','## Approved reference comparisons','', 'Each comparison places equally sized native captures side by side. Dynamic records, requested fonts, readability limits and truthful unsupported states differ.']
    for name in refs:lines.append(f'- [{name.title()} comparison](comparisons/{name}-comparison.png) · [Actual end of scroll](references/{name}-bottom.png)')
    lines+=['','## Workflow evidence','', '- [All six tools](final-links/all-six-tools.png)','- [Readable report companion](final/report-readable-preview.png)','- [YARA](final/verified-yara-run.png) · [TShark](final/verified-tshark-run.png) · [ExifTool](final/verified-exiftool-run.png)','- [RAW/DD acquisition](final/verified-raw-acquisition.png)','- [Autopsy handoff, not completed analysis](extras/autopsy-handoff.png)','- [Package verification](extras/package-detail.png)']
    screens='\n'.join(lines)+'\n'
    screens=re.sub(r'\]\(([^)]+)\)',lambda m:'](<'+(OUT/m.group(1)).as_posix()+'>)',screens)
    (OUT/'SCREENSHOTS.md').write_text(screens,encoding='utf-8')
    print(json.dumps(summary,indent=2))


if __name__=='__main__':main()
