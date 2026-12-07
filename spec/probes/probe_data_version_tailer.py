import sqlite3, threading, time, os, statistics
p=os.path.abspath("t.db")
for f in (p,p+"-wal",p+"-shm"):
    if os.path.exists(f): os.remove(f)
w=sqlite3.connect(p,isolation_level=None); w.execute("PRAGMA journal_mode=WAL"); w.execute("PRAGMA synchronous=FULL")
w.execute("CREATE TABLE e(seq INTEGER PRIMARY KEY, x TEXT)")
commit_ns={}; lat=[]; stop=threading.Event(); missed=[]
def tail():
    r=sqlite3.connect(f"file:{p}?mode=ro",uri=True,isolation_level=None)
    cur=0; dv=r.execute("PRAGMA data_version").fetchone()[0]
    while not stop.is_set():
        v=r.execute("PRAGMA data_version").fetchone()[0]
        if v!=dv:
            dv=v
            for (s,) in r.execute("SELECT seq FROM e WHERE seq>? ORDER BY seq",(cur,)).fetchall():
                now=time.clock_gettime_ns(time.CLOCK_MONOTONIC)
                if s!=cur+1: missed.append(s)
                if s in commit_ns: lat.append((now-commit_ns[s])/1e6)
                cur=s
        else: time.sleep(0.001)
th=threading.Thread(target=tail); th.start(); time.sleep(0.05)
for i in range(1,501):
    w.execute("BEGIN IMMEDIATE"); w.execute("INSERT INTO e VALUES(?,?)",(i,"x"*200)); w.execute("COMMIT")
    commit_ns[i]=time.clock_gettime_ns(time.CLOCK_MONOTONIC)
    time.sleep(0.005)
time.sleep(0.2); stop.set(); th.join()
lat.sort()
print("sqlite",sqlite3.sqlite_version,"n",len(lat),"gaps",len(missed),"p50_ms",round(lat[len(lat)//2],3),"p99_ms",round(lat[int(len(lat)*0.99)-1],3),"max_ms",round(lat[-1],3))
