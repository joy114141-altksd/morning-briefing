import json,time,urllib.request,urllib.error
from collections import Counter
A="https://api.globalping.io/v1/measurements"
def call(u,d=None):
    r=urllib.request.Request(u,data=json.dumps(d).encode() if d else None,headers={"Content-Type":"application/json","User-Agent":"access-check"})
    try: return json.load(urllib.request.urlopen(r,timeout=30))
    except urllib.error.HTTPError as e: return {"err":f"{e.code} {e.read()[:200]}"}
P=[("www.skku.edu","/skku/campus/support/welfare_11_m.do","mode=info&srDt=2026-12-30&srCategory=L&conspaceCd=20201251&srResId=12&srShowTime=W"),
("dorm.skku.edu","/_custom/skku/_common/board/schedule_menu/food_menu_page.jsp","date=2026-12-30&board_no=61&lng=ko"),("eee.skku.edu","/eee/notice.do","")]
L=[("KR-home",{"country":"KR","tags":["eyeball-network"],"limit":3}),("KR-AWS-Seoul",{"magic":"aws-ap-northeast-2","limit":4}),("KR-GCP-Seoul",{"magic":"gcp-asia-northeast3","limit":4}),("KR-Azure",{"magic":"KR+Microsoft","limit":3}),("KR-Oracle",{"magic":"KR+Oracle","limit":4}),("KR-dc",{"country":"KR","tags":["datacenter-network"],"limit":8}),("JP",{"country":"JP","limit":4}),("US",{"country":"US","limit":4}),("DE",{"country":"DE","limit":3})]
for rnd in (1,2):
    ids=[(h,n,call(A,{"type":"http","target":h,"locations":[l],"measurementOptions":{"protocol":"HTTPS","request":{"method":"GET","path":p,"query":q}}})) for h,p,q in P for n,l in L]
    time.sleep(40)
    for h,n,m in ids:
        if "id" not in m: print("RESULT",rnd,h,n,str(m)[:120]); continue
        c=Counter((r["probe"]["city"],r["probe"]["network"][:22],str(r["result"].get("statusCode") or r["result"].get("status"))) for r in call(A+"/"+m["id"]).get("results",[]))
        print("RESULT",rnd,h,n,"; ".join(f"{a}/{b}={s}" for (a,b,s) in c))
