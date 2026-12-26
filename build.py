from pathlib import Path

base = Path(__file__).parent
src = base / 'src'
html = (src / 'index.tpl').read_text(encoding='utf-8')
for marker, file in [('<!--PROJECTVIEW-->', 'projects.tpl'), ('/*PROJECTSTYLE*/', 'projects.css')]:
    assert html.count(marker) == 1
    html = html.replace(marker, (src / file).read_text(encoding='utf-8'))
for name in ['engine', 'app', 'projects', 'project-ui']:
    marker = '/*' + name.upper() + '*/'
    assert html.count(marker) == 1
    html = html.replace(marker, (src / (name + '.js')).read_text(encoding='utf-8'))
(base / 'ThreadDelta.html').write_text(html, encoding='utf-8')
