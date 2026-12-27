"""Integration smoke test. Needs Python Playwright and Chromium."""
import subprocess, sys, os, pathlib, tempfile, json, shutil
from playwright.sync_api import sync_playwright
root=pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as folder, sync_playwright() as p:
    work=pathlib.Path(folder)
    a=work/'old';b=work/'new'
    a.mkdir();b.mkdir()
    for i in range(105):
        name=f'rollout-2026-01-01T01-01-01-12345678-0000-4000-8000-{i:012d}.jsonl'
        (a/name).write_bytes(b'original transcript\n')
        if i: (b/name).write_bytes(b'original transcript\n'+(b'more' if i==1 else b''))
    (a/'unknown.jsonl').write_bytes(b'ignored')
    (a/'settings.json').write_bytes(b'ignored')
    browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or shutil.which('chromium') or None)
    errors=[];external=[]
    page=browser.new_page(locale='zh-CN',viewport={'width':1150,'height':910})
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('request',lambda r:external.append(r.url) if not r.url.startswith('file:') else None)
    page.set_default_timeout(4500)
    def click(i):page.locator('#'+i).click()
    def data(i):return page.locator('#'+i).inner_text()
    page.goto((root/'ThreadDelta.html').as_uri())
    click('demo');page.wait_for_selector('.row')
    assert page.locator('.row').count()==8 and 'B 中未找到' in data('list')
    # All inputs are synthetic.
    for w in [360,390,760,1024]:
        page.set_viewport_size({'width':w,'height':890})
        for _ in range(2):
            click('lang')
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    click('reset');page.set_input_files('#fa',a)
    with page.expect_download() as dm:click('save')
    m=work/'manifest.json';dm.value.save_as(m)
    assert 'original transcript' not in m.read_text() and 'rollout' not in m.read_text()
    click('reset');page.set_input_files('#fm',m);page.set_input_files('#fb',b)
    click('go');page.wait_for_selector('.row')
    assert data('page')=='1 / 4' and '1 个可能相关' in data('warn')
    click('next');assert data('page')=='2 / 4'
    page.select_option('#filter','missing');assert page.locator('.row').count()==1
    page.locator('.row summary').first.click()
    assert '来自清单' in data('list')
    page.fill('#search','nomatch');assert '没有匹配' in data('list')
    with page.expect_download() as dm:click('feedback')
    counts=dm.value.path().read_text()
    assert '12345678' not in counts and 'old/' not in counts and 'original transcript' not in counts
    report=json.loads(counts)
    assert not report['demo'] and report['counts']['extended']==1 and report['counts']['match']==103 and report['counts']['missing']==1
    print(report)
    m.write_text('{}');page.set_input_files('#fm',m)
    page.locator('#notice').filter(has_text='有效的 ThreadDelta 清单').wait_for()
    assert page.locator('#go').is_disabled() and page.locator('#results').is_hidden()
    click('reset')
    # Compare actual directories selected in both pickers, with duplicate IDs and an empty copy.
    (b/'nested').mkdir()
    files=sorted(b.glob('*.jsonl'))
    (b/'nested'/files[2].name).write_bytes(b'duplicate')
    files[3].write_bytes(b'')
    files[4].write_bytes(b'short')
    files[5].write_bytes(b'changed transcript!\n')
    page.set_input_files('#fa',a)
    page.set_input_files('#fb',b)
    click('go')
    page.wait_for_selector('.row')
    with page.expect_download() as dm:click('feedback')
    direct=json.loads(dm.value.path().read_text())
    print(direct)
    assert not direct['fromManifest'] and direct['counts']==dict(missing=1,extended=1,empty=1,changed=1,duplicate=1,smaller=1,match=99,new=0,unreadable=0,encoding=0,longer=0,relocated=0)
    click('reset')
    page.set_input_files('#fa',a)
    page.set_input_files('#fb',a)
    click('go')
    page.locator('#warn').filter(has_text='完整路径').wait_for()
    # Repeatable, public migration example. Read actual downloaded files.
    sample=work/'fixtures'
    subprocess.run([sys.executable,str(root/'examples'/'make_sample.py'),str(sample)],check=True)
    def export(button,name):
        with page.expect_download() as dm:click(button)
        dest=work/name
        dm.value.save_as(dest)
        return json.loads(dest.read_text())
    click('reset')
    page.set_input_files('#fa',sample/'A'/'sessions')
    page.set_input_files('#fb',sample/'B'/'sessions')
    click('go')
    page.wait_for_selector('.row')
    raw=export('feedback','sample-counts.json')
    print('Equal totals run',raw)
    assert all(x['files']==105 and x['bytes']==18480 for x in raw['inventory'])
    assert raw['counts']['match']==103 and raw['counts']['missing']==raw['counts']['new']==raw['counts']['changed']==1
    assert sum(raw['counts'].values())==106
    assert all(x['possible']==1 for x in raw['excluded'])
    page.set_input_files('#moreA',sample/'A'/'archived_sessions')
    page.set_input_files('#moreB',sample/'B'/'archived_sessions')
    left=export('save','before.json')
    right=export('saveB','after.json')
    assert left['format']==right['format']=='ThreadDelta/2'
    assert len(left['entries'])==len(right['entries'])==107
    click('reset')
    page.set_input_files('#fm',work/'before.json')
    page.wait_for_selector('#save:disabled')
    page.set_input_files('#fmB',work/'after.json')
    click('go')
    page.wait_for_selector('.row')
    two=export('feedback','two.json')
    print('Two manifests',two)
    assert two['fromManifest'] and two['toManifest'] and two['counts']['longer']==two['counts']['smaller']==1
    assert two['inventory'][1]['archive']==2
    assert 'de170000' not in json.dumps(two)
    page.select_option('#order','loss')
    page.select_option('#filter','longer')
    assert page.locator('.row').count()==1
    page.set_input_files('#fb',sample/'B')
    click('go')
    page.wait_for_selector('.row')
    full=export('private','detail.json')
    assert full['summary']['counts']['extended']==1 and full['summary']['counts']['longer']==0
    assert 'de170000' in json.dumps(full) and 'bravo' not in json.dumps(full)
    page.fill('#search','archived_sessions/')
    assert page.locator('.row').count()==2
    page.fill('#search','')
    for w in [320,375,768,1024,1280]:
        page.set_viewport_size({'width':w,'height':1000})
        for _ in range(2):
            click('lang')
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),w
    click('reset')
    page.set_input_files('#fa',sample/'A')
    page.set_input_files('#fb',sample/'B')
    click('go')
    page.wait_for_selector('.row')
    page.select_option('#filter','review')
    assert page.locator('.row').count()==3
    # Remove one synthetic file after selecting it. The second copy still has both IDs.
    click('reset')
    source=work/'transient-input'
    source.mkdir()
    copy=work/'intact-copy'
    for f in sorted((sample/'A'/'sessions').glob('rollout-*.jsonl'))[:2]:
        shutil.copyfile(f,source/f.name)
    shutil.copytree(source,copy)
    page.set_input_files('#fa',source)
    page.locator("#statsA li").nth(1).wait_for(state="attached")
    missing=sorted(source.iterdir())[0]
    missing.unlink()
    partial=export('save','partial.json')
    assert len(partial['entries'])==2 and sum(bool(x.get('failed')) for x in partial['entries'])==1
    assert '部分文件' in data('notice') and missing.name in page.locator('#statsA details[open]').inner_text()
    assert 'transient-input' not in json.dumps(partial)
    # The live comparison should point at A just as an imported partial manifest does.
    page.set_input_files('#fb',copy)
    click('go')
    page.wait_for_selector('.row')
    live=export('private','transient-live.json')
    failed=[row for row in live['files'] if row['status']=='unreadable']
    assert len(failed)==1 and failed[0]['a'][0]['readFailed'] and not failed[0]['b'][0]['readFailed']
    assert [item['failed'] for item in live['summary']['inventory']]==[1,0]
    page.dispatch_event('#fb','cancel')
    assert '原来的选择保持不变' in data('notice') and page.locator('#results').is_visible()

    click('reset')
    page.set_input_files('#fm',work/'partial.json')
    page.set_input_files('#fb',copy)
    click('go')
    page.wait_for_selector('.row')
    stats=export('feedback','failure-counts.json')
    print('Interrupted read',stats)
    assert stats['counts']['unreadable']==stats['counts']['match']==1
    assert stats['counts']['missing']==stats['counts']['new']==0
    for token in ['de170000','transient-input','intact-copy','alpha','rollout-',next(x['sum'] for x in partial['entries'] if x.get('sum'))]:
        assert token not in json.dumps(stats)
    # A retained Claude file can still be under the old project in B.
    original=work/'before'/'old-project'
    projects=work/'after'/'projects'
    destination=projects/'renamed-project'
    original.mkdir(parents=True)
    destination.mkdir(parents=True)
    session='f0000000-0000-4000-8000-000000000001'
    (original/(session+'.jsonl')).write_bytes(b'{"type":"user"}\n')
    shutil.copytree(original,projects/'old-project')
    (destination/'f0000000-0000-4000-8000-000000000002.jsonl').write_bytes(b'{}\n')
    click('reset')
    page.set_input_files('#fa',original)
    page.set_input_files('#fb',projects)
    click('go')
    page.wait_for_selector('.row')
    broad=export('feedback','whole-tree.json')
    assert broad['counts']['match']==1 and broad['counts']['missing']==0
    assert 'old-project' not in json.dumps(broad)
    page.select_option('#filter','review')
    assert page.locator('.row').count()==0
    page.select_option('#filter','all')
    page.fill('#search',session)
    page.locator('.row summary').first.click()
    assert 'projects/old-project/' in data('list')
    print('Whole tree',broad['counts'],data('summary'),repr(data('warn')))
    assert '旧项目目录' in data('warn')
    click('lang')
    assert 'old project folder' in data('warn')
    click('lang')
    manifest=export('saveB','whole-manifest.json')
    assert 'old-project' not in json.dumps(manifest)
    page.set_input_files('#fmB',work/'whole-manifest.json')
    click('go')
    page.wait_for_selector('.row')
    assert 'B 清单不含路径' in data('warn')
    page.set_input_files('#fb',destination)
    click('go')
    page.wait_for_selector('.row')
    scoped=export('feedback','destination.json')
    assert scoped['counts']['missing']==1 and scoped['counts']['match']==0
    print('Destination only',scoped['counts'])
    page.set_input_files('#moreB',projects/'old-project')
    click('go')
    page.wait_for_selector('.row')
    assert '旧项目目录' in data('warn')
    # A subagent directory inside a single project is not a second project.
    child=original/session/'subagents'/'agent-ab12.jsonl'
    child.parent.mkdir(parents=True)
    child.write_bytes(b'{}\n')
    shutil.copytree(original,destination,dirs_exist_ok=True)
    page.set_input_files('#fa',original)
    page.set_input_files('#fb',destination)
    click('go')
    page.wait_for_selector('.row')
    assert export('feedback','copied.json')['counts']['match']==2
    assert '旧项目目录' not in data('warn')
    assert not errors and not external,(errors,external)
    browser.close()
    print('Browser tests passed. No external requests.')
