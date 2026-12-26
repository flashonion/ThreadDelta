"""Integration smoke test. Needs Python Playwright and Chromium."""
import os, pathlib, tempfile, json, shutil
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
    assert not direct['fromManifest'] and direct['counts']==dict(missing=1,extended=1,empty=1,changed=1,duplicate=1,smaller=1,match=99,new=0,unreadable=0)
    click('reset')
    page.set_input_files('#fa',a)
    page.set_input_files('#fb',a)
    click('go')
    page.locator('#warn').filter(has_text='完整路径').wait_for()
    assert not errors and not external,(errors,external)
    browser.close()
    print('Browser tests passed. No external requests.')
