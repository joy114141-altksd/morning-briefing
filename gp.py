import json,time,urllib.request,urllib.error
A="https://api.globalping.io/v1/measurements"
def call(u,d=None):
    r=urllib.request.Request(u,data=json.dumps(d).encode() if d else None,headers={"Content-Type":"application/json","User-Agent":"access-check"})
    try: return json.load(urllib.request.urlopen(r,timeout=30))
    except urllib.error.HTTPError as e: return {"err":f"{e.code} {e.read()[:300]}"}
L=[("KR",["eyeball-network"]),("KR",["datacenter-network"]),("JP",["eyeball-network"]),("JP",["datacenter-network"]),("US",["eyeball-network"]),("US",["datacenter-network"]),("DE",["eyeball-network"]),("DE",["datacenter-network"])]
ids=[]
for host in ("www.skku.edu","dorm.skku.edu","www.snu.ac.kr"):
    for c,t in L:
        m=call(A,{"type":"http","target":host,"locations":[{"country":c,"tags":t,"limit":4}],"measurementOptions":{"protocol":"HTTPS","request":{"method":"HEAD","path":"/"}}})
        ids.append((host,c,t[0],m))
time.sleep(35)
for host,c,t,m in ids:
    if "id" not in m: print("RESULT",host,c,t,m); continue
    for r in call(A+"/"+m["id"]).get("results",[]):
        p,x=r["probe"],r["result"]
        print("RESULT",host,c,t,"|",p["city"],p["network"][:32],"|",x.get("status"),x.get("statusCode"),(x.get("rawOutput") or "")[:70].replace("\n"," "))
