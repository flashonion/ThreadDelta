<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline' 'wasm-unsafe-eval'; worker-src blob:; style-src 'unsafe-inline'; connect-src 'none'; base-uri 'none'; form-action 'none'">
<title>ThreadDelta · 0.13</title>
<style>
*{box-sizing:border-box}body{margin:0;color:#182f32;background:#f5f6f3;font:15px/1.6 -apple-system,BlinkMacSystemFont,'Segoe UI','Microsoft YaHei',sans-serif}
main{max-width:1080px;margin:auto;padding:0 28px 40px}header,.bar,.meta,.actions,.brand,.flex{display:flex;align-items:center;gap:12px;flex-wrap:wrap}header,.bar,.meta{justify-content:space-between}header{padding:22px 0;border-bottom:1px solid #d9dfda}.brand{font-size:21px;letter-spacing:-.8px;font-weight:750}.brand svg{width:36px}small,.sub,.meta,footer{font-size:13px;color:#516461}.tag,b.step,.num,code,.ver{font-family:ui-monospace,Consolas,monospace}.tag,.ver{font-size:12px;font-weight:600;letter-spacing:.5px}.tag{color:#126953}.ver{color:#647a73}
h1,h2,p{margin:0}h1{font-size:clamp(28px,4vw,43px);letter-spacing:-1.5px;line-height:1.2;margin:7px 0 12px}h2{font-size:20px;letter-spacing:-.3px}p{color:#48605c}button,input,select{font:inherit;color:inherit}button,select,input[type=search]{background:white;border:1px solid #c9d4d0;padding:8px 14px;border-radius:8px;font-size:14px}button{cursor:pointer;font-weight:600;transition:.15s}button:hover{background:#ecf6f1;border-color:#68a692}button:focus-visible,summary:focus-visible{outline:3px solid #ecac59}button:disabled{opacity:.52;cursor:default}.primary{background:#086655;color:white;border-color:#086655}.primary:hover{background:#095748}.link{border:none;background:transparent;color:#076451;padding:8px}.intro{margin:34px 0 24px;display:flex;align-items:center;justify-content:space-between;gap:15px}.intro p{max-width:720px}.cards{display:grid;grid-template-columns:1fr 1fr;gap:16px}.card,#results{background:white;border:1px solid #d7dfda;border-radius:14px;padding:22px}.card{display:flex;flex-direction:column;gap:14px}.card .actions{margin-top:auto}.step{display:inline-grid;place-items:center;background:#dff1e9;color:#08634e;border-radius:8px;font-size:16px;width:32px;height:32px}.card p{min-height:25px;font-size:14px;overflow-wrap:anywhere}.strip{background:#e8efeb;border-radius:12px;padding:14px 17px;margin:14px 0}.strip button.primary{padding:10px 23px}.brief{font-size:14px;max-width:680px}#notice{color:#974924;font-weight:600;overflow-wrap:anywhere}#results{margin-top:22px}.nums{display:grid;grid-template-columns:repeat(4,1fr);margin:20px 0;gap:12px}.nums button{text-align:left;background:#f2f5f3;border:1px solid transparent}.nums button.on{border-color:#10715c}.nums button:nth-child(2){background:#fff2de;color:#965112}.nums button:nth-child(3){background:#e7f5ed;color:#12644e}.num{display:block;font-size:28px;line-height:1.35}.row{border-bottom:1px solid #e4e9e4;padding:11px 0}.row summary{display:grid;grid-template-columns:145px 1fr 92px 92px 18px;align-items:center;gap:8px;list-style:none;font-size:14px}.row summary:after{content:'＋';font-size:16px}.row[open] summary:after{content:'−'}.row span:nth-child(n+3){text-align:right;font-variant-numeric:tabular-nums}.row p{font-size:14px;margin-top:10px}.row code{font-size:13px;overflow-wrap:anywhere}.pill{padding:3px 8px;border-radius:5px;font-weight:600;font-size:13px;background:#fff2de;color:#95521d;width:max-content}.match,.extended{color:#12644e;background:#e7f5ed}.new{color:#435c82;background:#eaf0fa}
details{margin:10px 0}summary{cursor:pointer;font-weight:600}#help{margin:20px 0;padding:0 3px}#help p{margin:8px 0;font-size:14px;overflow-wrap:anywhere}.note{padding:10px 12px;background:#fff5e6;color:#8a4517;border-radius:8px;margin:10px 0;font-size:14px}#coverage{margin-top:10px}.foot{margin-top:16px}footer{border-top:1px solid #d1dcd4;margin-top:24px;padding-top:16px}.figure{width:160px;flex-shrink:0}input[type=search]{width:180px}.muted{color:#657570}#notice:empty{display:none}progress{width:100%;accent-color:#086655}#mode{color:#925415;font-size:13px}#demo{white-space:nowrap}#list{margin-top:12px}.pages{margin-top:12px}.pages button{padding:4px 13px}.tip{font-size:13px;margin:6px 0}.brand .ver{font-size:11px}
@media(max-width:700px){main{padding:0 16px 24px}header{padding:14px 0}header .tag,.figure{display:none}.cards{grid-template-columns:1fr;gap:10px}.card,#results{padding:15px}.intro{margin:24px 0 20px}.nums{grid-template-columns:repeat(2,1fr);gap:8px}.row summary{grid-template-columns:1fr 1fr 17px;gap:4px}.row span:nth-child(2){grid-column:2/4;text-align:right}.row span:nth-child(3),.row span:nth-child(4){text-align:left;font-size:12px}.bar{gap:8px}.actions{gap:6px}input[type=search]{width:145px}.brand{gap:7px}.strip{padding:12px}body{font-size:14px}.num{font-size:23px}}

[hidden]{display:none!important}
main{max-width:1112px}
.card,.cards>*{min-width:0}
.card{gap:10px;padding:20px}
.card .actions{margin-top:2px}
.card .bar{align-items:center}
.card .bar .link{font-size:13px;padding:6px}
.card .actions button{padding:8px 12px}
.card .actions .choose{background:#fcfffd;border-color:#8cb9aa;color:#145746}
.card .actions .choose:hover{background:#e9f6ee}
.card .actions .extra{padding:7px 5px;font-size:13px}
#onboard{padding-top:14px}
#onboard .tag{font:inherit;font-size:13px}
#demo{padding:6px 8px}
.card .totals{font-size:13px;overflow-wrap:anywhere;color:#48605c}
.totals:empty{display:none}
.totals .bad{color:#9d521a}
.totals .stat{padding-right:8px;display:inline-block}
.totals .folder{font-size:12px;color:#52746d;padding-top:5px}
.totals details{font-size:12px;margin:6px 0 0}
.totals ol{margin:0;padding:0 0 0 24px;max-height:170px;overflow:auto}
.totals li{margin:5px 0}
#notice{font-weight:500}
#results .meta{line-height:1.45}
#scope{padding-top:10px}
#reportActions button{font-size:13px}
#reportActions{gap:7px}
#list .row summary{grid-template-columns:170px minmax(0,1fr) 100px 100px 20px}
#list .row span:nth-child(2){overflow-wrap:anywhere}
.pill{max-width:100%}
select,input[type=search]{max-width:100%;min-width:0}
#order{max-width:170px}
#coverage{overflow-wrap:anywhere}
#results .nums{margin:14px 0}
#results .nums button:hover{border-color:#6ea892}
#results .nums button.on{box-shadow:0 0 0 1px #0b7358}
#progressLabel{color:#086655}
#screenMsg{min-height:1em}
@media(max-width:780px){#list .row summary{grid-template-columns:1fr 1fr 17px}
.row span:nth-child(2){grid-column:2/4;text-align:right}.row span:nth-child(3),.row span:nth-child(4){text-align:left;font-size:12px}
.cards{grid-template-columns:1fr}.card{padding:15px}.card .actions button{padding:8px}.card .bar{gap:3px}
#filters{gap:6px;width:100%;display:grid;grid-template-columns:repeat(2,minmax(0,1fr))}#filters>*{width:100%;max-width:100%}#search{grid-column:span 2}
#reportActions{width:100%}#reportActions button{flex:1;padding:6px 5px}
#onboard{padding-top:4px}.brief{width:100%}#onboard .tag{font-size:12px}
}
/*PROJECTSTYLE*/
</style><body><main>
<header><div class="brand"><svg viewBox="0 0 40 40" fill="none"><rect width="40" height="40" rx="11" fill="#075e50"/><path d="M10 11h6c8 0 7 18 14 18M10 29h6c8 0 7-18 14-18" stroke="#bcf6d4" stroke-width="3" stroke-linecap="round"/><circle cx="30" cy="11" r="3.5" fill="#fcc66f"/></svg>ThreadDelta <span class="ver">v0.13 beta</span></div><div class="flex"><span class="tag" data-t="privacy"></span><button id="lang">English</button></div></header>
<nav class="modes"><button id="fileTab" aria-pressed="true" data-zh="会话文件" data-en="Session files"></button><button id="projectTab" aria-pressed="false" data-zh="项目归属" data-en="Project membership"></button></nav>
<section id="filesView">
<section class="intro"><div><div class="tag">CODEX &nbsp; / &nbsp; CLAUDE CODE</div><h1 data-t="title"></h1><p data-t="intro"></p><div class="flex" id="onboard"><button id="demo" class="link" data-t="demo"></button><span class="tag" data-t="offline"></span></div></div>
<svg class="figure" viewBox="0 0 160 95" fill="none" aria-hidden="true"><g stroke-width="2"><path stroke="#88b3a3" d="M23 15H137M23 55H137M23 75H137"/><path d="M23 35h54" stroke="#c68b46" stroke-dasharray="5 4"/><path stroke="#297e69" d="M77 55c30 0 24-20 60-20"/></g><g fill="#16725d"><circle cx="23" cy="15" r="5"/><circle cx="23" cy="55" r="5"/><circle cx="23" cy="75" r="5"/><circle cx="137" cy="15" r="5"/><circle cx="137" cy="35" r="5"/><circle cx="137" cy="55" r="5"/><circle cx="137" cy="75" r="5"/></g><g fill="#e4a557"><circle cx="23" cy="35" r="5"/><circle cx="77" cy="35" r="4"/></g></svg></section>
<div class="cards"><section class="card">
   <div class="bar"><div class="flex"><b class="step">A</b><h2 data-t="src"></h2></div>
   <button class="link" id="save" data-t="save"></button></div>
   <p id="an"></p>
   <div class="totals" id="statsA"></div>
   <div class="actions"><button id="pickA" class="choose" data-t="choose"></button>
   <button id="load" data-t="load"></button>
   <button id="extraA" class="link extra" data-t="extra" hidden></button></div>
   <input type="file" webkitdirectory multiple id="fa" hidden>
   <input type="file" webkitdirectory multiple id="moreA" hidden>
   <input type="file" accept=".json" id="fm" hidden>
 </section><section class="card">
   <div class="bar"><div class="flex"><b class="step">B</b><h2 data-t="dst"></h2></div>
   <button class="link" id="saveB" data-t="save"></button></div>
   <p id="bn"></p>
   <div class="totals" id="statsB"></div>
   <div class="actions"><button id="pickB" class="choose" data-t="choose"></button>
   <button id="loadB" data-t="load"></button>
   <button id="extraB" class="link extra" data-t="extra" hidden></button></div>
   <input type="file" webkitdirectory multiple id="fb" hidden>
   <input type="file" webkitdirectory multiple id="moreB" hidden>
   <input type="file" accept=".json" id="fmB" hidden>
 </section></div>
<div class="bar strip"><div class="brief" id="guide"></div><div class="actions"><button class="link" id="cancel" data-t="cancel" hidden></button><button class="link" id="reset" data-t="reset"></button><button id="go" class="primary" data-t="go"></button></div></div>
<progress hidden id="prog"></progress><p role="status" id="notice"></p>
<details id="help"><summary data-t="help"></summary><p data-t="help1"></p><p data-t="help2"></p><p data-t="help3"></p></details>
<section id="results" hidden><div class="bar"><div class="flex"><h2 data-t="report"></h2><b id="mode"></b></div><div class="actions" id="reportActions"><button id="feedback" data-t="feedback"></button><button id="private" data-t="private"></button></div></div>
<p class="sub" id="scope" data-t="scope"></p><div id="coverage" class="sub"></div><div class="nums" id="nums"></div><p id="summary"></p><div id="warn" class="note" hidden></div>
<div class="bar foot"><div class="flex" id="filters"><select id="filter" aria-label="Status"></select><select id="order" aria-label="Sort"><option value="priority" data-t="priority"></option><option value="loss" data-t="loss"></option><option value="size" data-t="size"></option></select><input type="search" id="search" aria-label="ID"></div><div class="meta" id="count"></div></div>
<div id="list"></div><div class="meta pages"><button id="prev">←</button><span id="page"></span><button id="next">→</button></div>
</section><footer data-t="limit"></footer></section>
<!--PROJECTVIEW-->
</main>
<script>/*ENGINE*/</script><script>/*APP*/</script><script>/*PROJECTS*/</script><script>/*PROJECT-BATCH*/</script>
<!--SQLNOTICE-->
<script id="sqlWorker" type="text/plain">/*SQLWORKER*/</script>
<script id="sqlWasm" type="application/octet-stream">/*SQLWASM*/</script>
<script>/*COPY*/</script><script>/*BATCH-UI*/</script><script>/*CURRENT*/</script><script>/*CURRENT-UI*/</script><script>/*PROJECT-UI*/</script></body></html>
