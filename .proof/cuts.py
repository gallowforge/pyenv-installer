#!/usr/bin/env python3
"""Every prefix of the installer, piped into bash as 'curl | bash' does. Runs only inside the sandbox.

  cuts.py direct  <installer> <out.json> [KEY=VAL ...]   each prefix of the installer piped into bash
  cuts.py inner   <installer> <out.json> [KEY=VAL ...]   the whole pyenv.run script piped into bash; its curl
                                                         hands out each prefix of the installer and exits 18
  cuts.py outer   <installer> <out.json> [KEY=VAL ...]   each prefix of the pyenv.run script piped into bash;
                                                         its curl hands out the whole installer
"""
import sys,os,subprocess,tempfile,shutil,json,collections,concurrent.futures as f
assert os.environ.get("INBOX")=="1"
B=os.environ.get("BASH_BIN","/usr/bin/bash"); W=os.environ.get("WORK","/w"); M=os.environ.get("MOCK","/mock"); S=os.environ.get("SRC","/s")
mode,path,out=sys.argv[1:4]; extra=dict(a.split("=",1) for a in sys.argv[4:])
inst=open(path,"rb").read(); wrap=open(S+"/in/pyenv.run","rb").read()
src=wrap if mode=="outer" else inst
PL=("pyenv-doctor","pyenv-update","pyenv-virtualenv")
def one(n):
    h=tempfile.mkdtemp(dir=W); os.mkdir(h+"/bin")
    env={"HOME":h,"PATH":h+"/bin:"+M+"/"+("full" if mode=="direct" else "wrap"),"TERM":"dumb","MOCK_LOG":h+"/log",**extra}
    if mode=="direct": data=inst[:n]
    elif mode=="outer": data=wrap[:n]; env["MOCK_CURL_FILE"]=path
    else:
        data=wrap; env.update(MOCK_CURL_FILE=path,MOCK_CURL_BYTES=str(n),MOCK_CURL_EXIT="0" if n==len(inst) else "18")
    try:
        r=subprocess.run([B],input=data,capture_output=True,timeout=20,env=env)
        root=h+"/.pyenv"; have=os.path.isdir(root); k=sum(os.path.isdir(root+"/plugins/"+p) for p in PL)
        st="nothing installed" if not have else "installed" if k==3 else f"pyenv cloned, {k} of 3 plugins"
        return n,r.returncode,st,(r.stdout+r.stderr)[-300:].decode("utf-8","replace")
    finally: shutil.rmtree(h,ignore_errors=True)
with f.ThreadPoolExecutor(6) as x: R=list(x.map(one,range(1,len(src)+1)))
json.dump(R,open(out,"w"))
c=collections.Counter((("exit 0" if r[1]==0 else "error"),r[2]) for r in R[:-1])
print(mode,os.path.basename(path)," ".join(sys.argv[4:]))
print(" ",len(src),"bytes;",len(R)-1,"cuts")
[print(f"  {v:5} {k[0]:7} {k[1]}") for k,v in sorted(c.items())]
codes=collections.Counter(r[1] for r in R[:-1]); print("  exit codes of the cuts:",dict(sorted(codes.items())))
print("  whole script: exit",R[-1][1],R[-1][2])
