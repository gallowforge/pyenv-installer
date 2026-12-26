#!/usr/bin/env python3
"""Same scenarios, old script against new script, piped into bash and run as a file. Sandbox only.
Compared for each run: exit code, output (stdout and stderr), every file under the install root, and the list of git/ssh calls."""
import sys,os,subprocess,tempfile,shutil,re,pty,select
assert os.environ.get("INBOX")=="1"
B=os.environ.get("BASH_BIN","/usr/bin/bash"); W=os.environ.get("WORK","/w"); M=os.environ.get("MOCK","/mock"); S=os.environ.get("SRC","/s")
OLD,NEW=S+"/in/installer.sh",S+"/in/installer-fix.sh"
def tree(d):
    t=[]
    for r,ds,fs in os.walk(d):
        for x in sorted(ds): t.append(os.path.join(r,x)+"/")
        for x in sorted(fs): p=os.path.join(r,x); t.append(p+" = "+open(p).read())
    return sorted(t)
def run(path,sc,mode):
    name,extra,opt=sc
    h=tempfile.mkdtemp(dir=W); os.mkdir(h+"/bin")
    env={"HOME":h,"PATH":h+"/bin:"+M+"/"+opt.get("mock","full"),"TERM":"dumb","MOCK_LOG":h+"/log"}
    for k,v in extra.items():
        if v is None: env.pop(k,None)
        else: env[k]=v.replace("@H",h)
    if opt.get("pyenv_on_path"): open(h+"/bin/pyenv","w").write("#!/bin/sh\nexit 0\n"); os.chmod(h+"/bin/pyenv",0o755)
    if opt.get("root_exists"): os.makedirs(h+"/.pyenv")
    cmd=[B] if mode=="pipe" else [B,path]
    data=open(path,"rb").read() if mode=="pipe" else b""
    if opt.get("tty"):
        m,s=pty.openpty(); p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=s,stderr=s,env=env); os.close(s)
        p.stdin.write(data); p.stdin.close(); out=b""
        while True:
            try: b=os.read(m,65536)
            except OSError: break
            if not b: break
            out+=b
        code=p.wait(); os.close(m)
    else:
        r=subprocess.run(cmd,input=data,capture_output=True,env=env,timeout=30); code=r.returncode; out=b"STDOUT:\n"+r.stdout+b"STDERR:\n"+r.stderr
    def norm(s): return re.sub(r"line \d+","line N",s.replace(path,"SCRIPT").replace(h,"H").replace(os.path.realpath(h),"H"))
    out=norm(out.decode()); log=norm(open(h+"/log").read()) if os.path.exists(h+"/log") else ""
    files=[norm(x) for x in tree(h) if not x.startswith(h+"/log") and not x.startswith(h+"/bin")]
    shutil.rmtree(h)
    return code,out,files,log
S=[("default",{},{}),
   ("PYENV_ROOT set",{"PYENV_ROOT":"@H/elsewhere/pyenv"},{}),
   ("PYENV_ROOT with a space",{"PYENV_ROOT":"@H/my tools/pyenv"},{}),
   ("PYENV_GIT_TAG=v2.2.5",{"PYENV_GIT_TAG":"v2.2.5"},{}),
   ("PYENV_DEBUG=1",{"PYENV_DEBUG":"1"},{}),
   ("USE_SSH, key accepted",{"USE_SSH":"1"},{}),
   ("USE_SSH, key refused",{"USE_SSH":"1","MOCK_SSH_EXIT":"255"},{}),
   ("USE_SSH, no ssh",{"USE_SSH":"1"},{"mock":"nossh"}),
   ("no git",{},{"mock":"nogit"}),
   ("root exists already",{},{"root_exists":1}),
   ("HOME empty",{"HOME":""},{}),
   ("HOME unset",{"HOME":None},{}),
   ("pyenv clone fails",{"MOCK_GIT_FAIL":"pyenv/pyenv.git"},{}),
   ("pyenv-doctor clone fails",{"MOCK_GIT_FAIL":"pyenv-doctor.git"},{}),
   ("pyenv-update clone fails",{"MOCK_GIT_FAIL":"pyenv-update.git"},{}),
   ("pyenv-virtualenv clone fails",{"MOCK_GIT_FAIL":"pyenv-virtualenv.git"},{}),
   ("pyenv already on PATH",{},{"pyenv_on_path":1}),
   ("output to a terminal",{},{"tty":1}),
   ("terminal, root exists",{},{"tty":1,"root_exists":1})]
X=[("USE_SSH, ssh reads its stdin",{"USE_SSH":"1","MOCK_SSH_READS_STDIN":"1"},{})]
def go(title,scs):
    bad=0; print(title)
    for sc in scs:
        for mode in ("pipe","file"):
            a=run(OLD,sc,mode); b=run(NEW,sc,mode); same=a==b; bad+=not same
            dirs=[x for x in a[2] if x.endswith("/") and ("plugins/" in x or x.endswith("pyenv/"))]
            print(f"  {sc[0]:30} {mode:4} exit {a[0]:3}  git/ssh calls {len(a[3].splitlines()):2}  files {len(a[2]):2}  {'same' if same else 'DIFFERENT'}")
            if not same:
                for lab,v in (("old",a),("new",b)): print(f"    {lab}: exit {v[0]}; calls {len(v[3].splitlines())}; files {len(v[2])}; output {v[1]!r}")
            if "-v" in sys.argv: print("    output:",repr(a[1])); print("    calls:",a[3].splitlines()); print("    files:",a[2])
    print("  differences:",bad); return bad
go("Scenarios that must behave the same:",S)
go("Scenario where a difference is expected (see README of the proof):",X)
