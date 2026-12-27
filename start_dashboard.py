"""Launch this checkout's Streamlit UI. No DNS services are started."""
from pathlib import Path
import argparse
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import venv
import webbrowser
from urllib.request import ProxyHandler, build_opener

ROOT = Path(__file__).resolve().parent
ENV = ROOT / ".tmp" / ("dashboard-%s-%d%d" % (sys.platform,*sys.version_info[:2]))
PY = ENV / ("Scripts/python.exe" if os.name=="nt" else "bin/python")
EXTRAS = ["dnspython[doh,doq]>=2.9.2,<2.10", "httpx2[http2]>=2.13,<3", "streamlit>=1.50,<2"]
IMPORTS = "import streamlit, plotly, gui.app, dns.query, httpx2, aioquic"

def prepare():
    stamp = ENV / "dashboard-install.txt"
    signature = str(ROOT) + "\n" + repr(EXTRAS) + "\n" + (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    if stamp.is_file() and PY.is_file() and stamp.read_text(encoding="utf-8")==signature:
        if subprocess.run([str(PY),"-c",IMPORTS],cwd=ROOT).returncode==0:
            return
    if not PY.is_file():
        print("Creating a private Python environment...",flush=True)
        venv.EnvBuilder(with_pip=True).create(ENV)
    print("Installing dashboard packages. The initial setup needs internet access.", flush=True)
    subprocess.run([str(PY),"-m","pip","install","--disable-pip-version-check","-e",".[dashboard]",*EXTRAS],cwd=ROOT,check=True)
    subprocess.run([str(PY),"-c",IMPORTS],cwd=ROOT,check=True)
    stamp.write_text(signature,encoding="utf-8")

def samples():
    dest = ROOT/"results"
    source = ROOT/"sample_results"
    if not source.is_dir():
        print("No sample_results folder found. Open Open_DNS_Analyzer.html for the recorded study.")
        return
    dest.mkdir(exist_ok=True)
    copied=0
    for run in sorted(source.iterdir()):
        if run.is_symlink() or not run.is_dir() or not run.name.startswith(("network_","servers_","concurrency_")):
            continue
        target=dest/run.name
        names=("raw.csv","summary.csv","metadata.json")
        if target.exists() or target.is_symlink() or not all((run/n).is_file() and not (run/n).is_symlink() for n in names):
            continue
        with tempfile.TemporaryDirectory(dir=dest,prefix=".sample-") as temp:
            stage=Path(temp)/"batch"
            stage.mkdir()
            for name in names:
                shutil.copyfile(run/name,stage/name)
            if not target.exists():
                stage.rename(target)
                copied+=1
    print("New sample runs copied:",copied,"(existing folders left unchanged)",flush=True)

def available_port():
    for port in range(8501,8521):
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1",port))
                return port
            except OSError:
                pass
    raise RuntimeError("Local ports 8501 to 8520 are occupied. Close an old dashboard first.")

def open_dashboard(url):
    """Use the Windows URL handler in WSL without depending on a Linux desktop."""
    in_wsl = sys.platform == "linux" and (
        os.environ.get("WSL_DISTRO_NAME")
        or os.environ.get("WSL_INTEROP")
        or "microsoft" in os.uname().release.lower()
    )
    try:
        if in_wsl:
            # The URL is constructed locally from an available loopback port.
            for name, args in (("rundll32.exe", ["url.dll,FileProtocolHandler", url]),
                               ("wslview", [url])):
                program = shutil.which(name)
                if not program:
                    continue
                try:
                    subprocess.run([program, *args], check=True, timeout=8)
                    return
                except (OSError, subprocess.SubprocessError):
                    continue
        elif webbrowser.open(url):
            return
    except (OSError, webbrowser.Error):
        pass
    print("Automatic opening unavailable. Open this address manually:", url, flush=True)


def launch(python,auto_open):
    port = available_port()
    url = "http://127.0.0.1:%s" % port
    print("Open",url,"in your browser. Keep this terminal open. Stop with Ctrl+C.",flush=True)
    cmd=[str(python),"-m","streamlit","run","dashboard.py","--server.address=127.0.0.1",
         "--server.port="+str(port),"--server.headless=true","--browser.gatherUsageStats=false"]
    proc=subprocess.Popen(cmd,cwd=ROOT)
    try:
        if auto_open:
            opener=build_opener(ProxyHandler({}))
            for _ in range(100):
                if proc.poll() is not None:break
                try:
                    with opener.open(url+"/_stcore/health",timeout=.35) as res:
                        if res.status==200:
                            open_dashboard(url)
                            break
                except OSError:
                    pass
                time.sleep(.2)
        return proc.wait()
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:proc.wait(timeout=6)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--current-env",action="store_true",help="Use the active Python without installing anything.")
    p.add_argument("--no-browser", action="store_true")
    p.add_argument("--no-samples", action="store_true")
    args=p.parse_args()
    if sys.version_info < (3,11):
        raise RuntimeError("Install Python 3.12 or open Open_DNS_Analyzer.html.")
    if not (ROOT/"dashboard.py").is_file():
        raise RuntimeError("The dashboard is missing. Extract the complete repository ZIP first.")
    if args.current_env:
        interpreter=sys.executable
        subprocess.run([interpreter,"-c",IMPORTS],cwd=ROOT,check=True)
    else:
        prepare()
        interpreter=PY
    if not args.no_samples:samples()
    return launch(interpreter,not args.no_browser)

if __name__=="__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        pass
    except (RuntimeError,OSError,subprocess.CalledProcessError) as exc:
        print("Startup failed.",exc,file=sys.stderr)
        print("For offline results open Open_DNS_Analyzer.html. See EASY_START.md for setup.",file=sys.stderr)
        sys.exit(1)
