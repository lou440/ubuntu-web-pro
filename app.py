import os
import time
import platform
import shutil
import subprocess
import secrets
from pathlib import Path
from functools import wraps

import psutil
from flask import Flask, request, session, redirect, jsonify, render_template_string

app = Flask(__name__)
app.secret_key = os.environ.get("UBUNTU_WEB_SECRET") or secrets.token_hex(32)
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE", "0") == "1",
)
PASSWORD = os.environ.get("UBUNTU_WEB_PRO_PASSWORD")
ROOT = Path(__file__).resolve().parent
WORKSPACE = (ROOT / "workspace").resolve()
WORKSPACE.mkdir(exist_ok=True)

PAGE = r"""
<!doctype html><html lang="zh-Hant"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Ubuntu Web PRO</title>
<style>
:root{color-scheme:dark}*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at 15% 0%,#1d3760 0,transparent 45%),#080e19;color:#edf4ff;font:15px system-ui,-apple-system,sans-serif}
header{padding:20px 26px;background:#101c30cc;border-bottom:1px solid #ffffff18;font-size:22px;font-weight:750;position:sticky;top:0;z-index:2}
.layout{display:flex;min-height:calc(100vh - 68px)}nav{width:225px;padding:18px;background:#0d1728cc;border-right:1px solid #ffffff12}
nav button{display:block;width:100%;text-align:left;margin:5px 0;padding:13px 14px;border:1px solid transparent;border-radius:11px;background:transparent;color:#cbd8ec;cursor:pointer}
nav button:hover,nav button.selected{background:#24466d88;border-color:#6baeff55;color:white}
main{padding:26px;flex:1;min-width:0;max-width:1300px;margin:auto;width:100%}h1{margin:4px 0 20px;font-size:28px}h3{margin-top:0}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(185px,1fr));gap:15px}
.panel{background:linear-gradient(145deg,#172943df,#111d30e8);border:1px solid #ffffff19;border-radius:17px;padding:20px;margin-bottom:16px;box-shadow:0 12px 35px #0003;backdrop-filter:blur(16px)}
.metric{font-size:32px;font-weight:750;color:#7bc7ff;margin-top:9px}.muted,small{color:#93a8c5}.good{color:#62e6ad}
input,textarea{width:100%;background:#091321;color:#edf4ff;border:1px solid #344b69;border-radius:9px;padding:11px;margin:7px 0;font:inherit}
textarea{resize:vertical}.action{background:#2878d0;border:0;border-radius:9px;color:white;padding:10px 15px;margin:5px 5px 5px 0;cursor:pointer}.danger{background:#9c3946}
pre{white-space:pre-wrap;overflow:auto;background:#07101c;border:1px solid #ffffff14;border-radius:10px;padding:14px;min-height:70px}
table{width:100%;border-collapse:collapse}td{padding:12px;border-bottom:1px solid #ffffff13}.page{display:none}.page.active{display:block}
.file{display:flex;gap:8px;align-items:center;flex-wrap:wrap;border-bottom:1px solid #ffffff12;padding:8px 0}.file span{flex:1;overflow-wrap:anywhere}
@media(max-width:700px){.layout{display:block}nav{width:100%;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:5px;border-right:0;border-bottom:1px solid #ffffff12}nav button{margin:0;padding:11px}main{padding:15px}header{padding:17px}}
</style></head><body>
<header>🐧 Ubuntu Web PRO <small>2.0 · PRO MAX</small></header>
<div class="layout"><nav>
<button class="selected" data-page="dashboard">📊 Dashboard</button>
<button data-page="files">📁 File Manager</button>
<button data-page="terminal">⌨ Web Terminal</button>
<button data-page="websites">🌐 Website Manager</button>
<button data-page="system">⚙ System Monitor</button>
<a href="/logout" style="text-decoration:none"><button>↪ 登出</button></a>
</nav><main>
<section id="dashboard" class="page active"><h1>Dashboard</h1>
<div class="cards">
<div class="panel">CPU 使用率<div class="metric" id="cpu">--</div><small>系統處理器負載</small></div>
<div class="panel">RAM 使用率<div class="metric" id="ram">--</div><small id="ramdetail">記憶體</small></div>
<div class="panel">磁碟使用率<div class="metric" id="disk">--</div><small id="diskdetail">磁碟</small></div>
<div class="panel">系統運行時間<div class="metric" id="uptime">--</div><small>主機啟動時間</small></div>
</div><div class="panel"><h3>服務狀態</h3><p class="good">● Ubuntu Web PRO Web 服務正在回應</p><p class="muted">監控數據每 3 秒更新；數值反映目前執行環境（Codespaces 容器）。</p></div></section>
<section id="files" class="page"><h1>File Manager</h1><div class="panel"><p class="muted">僅能管理專案內 workspace/ 目錄中的檔案。</p>
<input id="filename" placeholder="檔案名稱，例如 notes.txt"><textarea id="content" rows="6" placeholder="檔案內容"></textarea>
<button class="action" id="savefile">儲存檔案</button><button class="action" id="refreshfiles">重新整理</button><div id="filelist"></div></div></section>
<section id="terminal" class="page"><h1>Web Terminal</h1><div class="panel"><p class="muted">安全指令白名單；不支援任意 Shell 指令。</p>
<input id="command" placeholder="輸入 pwd、ls、df -h、free -h、uptime 或 whoami">
<button class="action" id="runcommand">執行指令</button><pre id="output">等待指令…</pre></div></section>
<section id="websites" class="page"><h1>Website Manager</h1><div class="panel"><h3>Ubuntu Web PRO</h3><p class="good">● 主面板服務已啟動</p><p>連接埠：5000</p><p>專案工作目錄：workspace/</p><p class="muted">目前提供本服務狀態檢視。其他網站的啟動、停止與重啟尚未設定，避免誤停目前管理面板。</p></div></section>
<section id="system" class="page"><h1>System Monitor</h1><div class="panel"><table>
<tr><td>作業系統</td><td id="os">--</td></tr><tr><td>CPU 核心</td><td id="cores">--</td></tr><tr><td>記憶體總量</td><td id="memory">--</td></tr><tr><td>Python</td><td id="python">--</td></tr><tr><td>磁碟總量</td><td id="totaldisk">--</td></tr><tr><td>主機名稱</td><td id="hostname">--</td></tr>
</table></div></section>
</main></div>
<script>
const $=id=>document.getElementById(id);
async function api(url,options){const r=await fetch(url,options);const d=await r.json().catch(()=>({error:"伺服器回應格式錯誤"}));if(!r.ok)throw Error(d.error||"請求失敗");return d}
document.querySelectorAll('nav [data-page]').forEach(b=>b.addEventListener('click',()=>{document.querySelectorAll('.page').forEach(p=>p.classList.remove('active'));document.querySelectorAll('nav [data-page]').forEach(x=>x.classList.remove('selected'));$(b.dataset.page).classList.add('active');b.classList.add('selected');if(b.dataset.page==='files')loadFiles();if(b.dataset.page==='system')loadSystem()}));
async function stats(){try{const d=await api('/api/stats');$('cpu').textContent=d.cpu+'%';$('ram').textContent=d.ram+'%';$('disk').textContent=d.disk+'%';$('uptime').textContent=d.uptime;$('ramdetail').textContent=d.ram_used+' / '+d.ram_total;$('diskdetail').textContent=d.disk_used+' / '+d.disk_total}catch(e){}}
async function loadFiles(){try{const d=await api('/api/files');$('filelist').innerHTML='';d.files.forEach(name=>{const row=document.createElement('div');row.className='file';const label=document.createElement('span');label.textContent='📄 '+name;const read=document.createElement('button');read.className='action';read.textContent='讀取';read.onclick=()=>readFile(name);const del=document.createElement('button');del.className='action danger';del.textContent='刪除';del.onclick=()=>deleteFile(name);row.append(label,read,del);$('filelist').append(row)});if(!d.files.length)$('filelist').textContent='目前沒有檔案'}catch(e){alert(e.message)}}
$('savefile').onclick=async()=>{try{const d=await api('/api/files',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name:$('filename').value,content:$('content').value})});alert(d.message);loadFiles()}catch(e){alert(e.message)}};
$('refreshfiles').onclick=loadFiles;
async function readFile(name){try{const d=await api('/api/files/'+encodeURIComponent(name));$('filename').value=d.name;$('content').value=d.content}catch(e){alert(e.message)}}
async function deleteFile(name){if(!confirm('確定刪除 '+name+'？'))return;try{const d=await api('/api/files/'+encodeURIComponent(name),{method:'DELETE'});alert(d.message);loadFiles()}catch(e){alert(e.message)}}
$('runcommand').onclick=async()=>{try{const d=await api('/api/terminal',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({command:$('command').value})});$('output').textContent=d.output||'(沒有輸出)'}catch(e){$('output').textContent=e.message}};
async function loadSystem(){try{const d=await api('/api/system');$('os').textContent=d.os;$('cores').textContent=d.cores;$('memory').textContent=d.memory;$('python').textContent=d.python;$('totaldisk').textContent=d.disk;$('hostname').textContent=d.hostname}catch(e){}}
let statsTimer=null;
function startStats(){if(statsTimer===null){stats();statsTimer=setInterval(()=>{if(!document.hidden)stats()},10000)}}
startStats();
document.addEventListener('visibilitychange',()=>{if(document.hidden){if(statsTimer!==null){clearInterval(statsTimer);statsTimer=null}}else{startStats()}});
</script></body></html>
"""

def require_login(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("logged_in"):
            if request.path.startswith("/api/"):
                return jsonify(error="登入已失效，請重新登入"), 401
            return redirect("/login")
        return fn(*args, **kwargs)
    return wrapper

@app.route("/login", methods=["GET", "POST"])
def login():
    if not PASSWORD:
        return "尚未設定 UBUNTU_WEB_PRO_PASSWORD。請在啟動前設定環境變數。", 503
    if request.method == "POST":
        if secrets.compare_digest(request.form.get("password", ""), PASSWORD):
            session.clear()
            session["logged_in"] = True
            return redirect("/")
        return render_template_string(LOGIN, error="密碼錯誤"), 401
    return render_template_string(LOGIN, error="")

LOGIN = """<!doctype html><html lang="zh-Hant"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>登入</title><body style="background:#0a1220;color:white;font:16px system-ui;padding:8vh 8vw"><h1>Ubuntu Web PRO</h1><form method="post"><p>{{error}}</p><input type="password" name="password" placeholder="管理密碼" required style="padding:13px;width:min(340px,90%);background:#17263b;color:white;border:1px solid #456;border-radius:8px"><p><button style="padding:12px 22px">登入</button></p></form></body></html>"""

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")

@app.route("/")
@require_login
def home():
    return render_template_string(PAGE)

@app.route("/api/stats")
@require_login
def get_stats():
    mem = psutil.virtual_memory()
    disk = shutil.disk_usage(WORKSPACE)
    uptime = max(0, int(time.time() - psutil.boot_time()))
    return jsonify(cpu=psutil.cpu_percent(interval=None), ram=mem.percent,
                   ram_used=f"{mem.used/1024**3:.2f} GB", ram_total=f"{mem.total/1024**3:.2f} GB",
                   disk=round(disk.used/disk.total*100, 1),
                   disk_used=f"{disk.used/1024**3:.2f} GB", disk_total=f"{disk.total/1024**3:.2f} GB",
                   uptime=f"{uptime//3600} 小時 {(uptime%3600)//60} 分")

def safe_file(name):
    if not name or name in {".", ".."} or "/" in name or "\\" in name or "\x00" in name:
        raise ValueError("檔名不正確")
    path = (WORKSPACE / name).resolve()
    if path.parent != WORKSPACE or not path.is_relative_to(WORKSPACE):
        raise ValueError("不允許存取工作目錄以外的路徑")
    return path

@app.route("/api/files", methods=["GET", "POST"])
@require_login
def files_api():
    if request.method == "GET":
        return jsonify(files=sorted(p.name for p in WORKSPACE.iterdir() if p.is_file()))
    data = request.get_json(silent=True) or {}
    try:
        name = data.get("name", "")
        if len(name) > 180:
            raise ValueError("檔名太長")
        content = data.get("content", "")
        if not isinstance(content, str) or len(content.encode("utf-8")) > 1_000_000:
            raise ValueError("檔案內容最多 1 MB")
        path = safe_file(name)
        path.write_text(content, encoding="utf-8")
        return jsonify(message="檔案儲存成功")
    except (ValueError, OSError) as e:
        return jsonify(error=str(e)), 400

@app.route("/api/files/<path:name>", methods=["GET", "DELETE"])
@require_login
def file_api(name):
    try:
        path = safe_file(name)
        if not path.is_file() or path.is_symlink():
            return jsonify(error="檔案不存在"), 404
        if request.method == "GET":
            return jsonify(name=path.name, content=path.read_text(encoding="utf-8"))
        path.unlink()
        return jsonify(message="檔案已刪除")
    except (ValueError, OSError, UnicodeError) as e:
        return jsonify(error=str(e)), 400

@app.route("/api/terminal", methods=["POST"])
@require_login
def terminal_api():
    command = ((request.get_json(silent=True) or {}).get("command") or "").strip()
    allowed = {"pwd":["pwd"], "ls":["ls","-la"], "whoami":["whoami"],
               "df -h":["df","-h"], "free -h":["free","-h"], "uptime":["uptime"],
               "python3 --version":["python3","--version"]}
    if command not in allowed:
        return jsonify(error="不允許此指令。可用指令："+", ".join(allowed)), 400
    try:
        result = subprocess.run(allowed[command], cwd=WORKSPACE, capture_output=True,
                                text=True, timeout=5, shell=False, check=False)
        return jsonify(output=(result.stdout + result.stderr)[:12000])
    except (OSError, subprocess.TimeoutExpired) as e:
        return jsonify(error=str(e)), 400

@app.route("/api/system")
@require_login
def system_api():
    return jsonify(os=platform.platform(), cores=psutil.cpu_count(),
                   memory=f"{psutil.virtual_memory().total/1024**3:.2f} GB",
                   python=platform.python_version(),
                   disk=f"{shutil.disk_usage(WORKSPACE).total/1024**3:.2f} GB",
                   hostname=platform.node())

if __name__ == "__main__":
    if not PASSWORD:
        raise SystemExit("請先設定 UBUNTU_WEB_PRO_PASSWORD 環境變數，再啟動服務。")
    app.run(host="0.0.0.0", port=5000, debug=False)
