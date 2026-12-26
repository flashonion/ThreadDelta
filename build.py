from pathlib import Path
base = Path(__file__).parent
src = base/'src'
html = (src/'index.tpl').read_text(encoding='utf-8')
for name in ['engine','app']:
    html = html.replace('/*'+name.upper()+'*/', (src/(name+'.js')).read_text(encoding='utf-8'))
(base/'ThreadDelta.html').write_text(html, encoding='utf-8')
