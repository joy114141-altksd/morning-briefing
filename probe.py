import socket,subprocess
W="/skku/campus/support/welfare_11_m.do?mode=info&srDt=2026-12-30&srCategory=L&conspaceCd=20201251&srResId=12&srShowTime=W"
D="/_custom/skku/_common/board/schedule_menu/food_menu_page.jsp?date=2026-12-30&board_no=61&lng=ko"
hosts="www.skku.edu skku.edu m.skku.edu www.skku.ac.kr skku.ac.kr mobile.skku.edu app.skku.edu dorm.skku.edu dormitory.skku.edu dorm.skku.ac.kr eee.skku.edu ice.skku.edu cse.skku.edu coe.skku.edu biz.skku.edu student.skku.edu lib.skku.edu icampus.skku.edu canvas.skku.edu admission.skku.edu kingoinfo.skku.edu portal.skku.edu www1.skku.edu sw.skku.edu".split()
for h in hosts:
    try: ips=sorted({a[4][0] for a in socket.getaddrinfo(h,443)})
    except Exception as e: print("RESULT",h,"no-dns"); continue
    out=[]
    for s,p in (("https","/"),("http","/"),("https",W),("https",D)):
        if p in (W,D) and out and all(o.startswith("000") for o in out): break
        r=subprocess.run(["curl","-ksS","-o","/tmp/o","-A","Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0","--connect-timeout","10","-m","25","-w","%{http_code}/%{size_download}",s+"://"+h+p],capture_output=True,text=True)
        out.append(r.stdout)
    print("RESULT",h,",".join(ips),"root/http/menu/dorm:",out)
