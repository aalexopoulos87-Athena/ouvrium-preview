#!/usr/bin/env python3
"""Card image fallback: blocks every third-party request and checks shop, collection and reveal.
Usage: python3 tools/test_card_image_fallback.py [--root DIR] [--label after] [--shots DIR]
"""
import functools, http.server, threading, os, sys, json
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright

import argparse
ap=argparse.ArgumentParser()
ap.add_argument("--root",default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ap.add_argument("--label",default="after")
ap.add_argument("--shots")
ap.add_argument("--report")
args=ap.parse_args()
ROOT=os.path.abspath(args.root); LABEL=args.label
OUT=args.shots
class Q(http.server.SimpleHTTPRequestHandler):
 def log_message(self,*a):pass
 def handle(self):
  try: super().handle()
  except (ConnectionResetError,BrokenPipeError): pass
srv=http.server.ThreadingHTTPServer(("127.0.0.1",0),functools.partial(Q,directory=ROOT))
threading.Thread(target=srv.serve_forever,daemon=True).start()
BASE="http://127.0.0.1:%d/"%srv.server_address[1]
AGE="""localStorage.setItem('ouv_age','{"ok":true}'); localStorage.setItem('ouv_cookies','{}')"""

INSPECT="""() => {
 const imgs=[...document.querySelectorAll('img')];
 const out={total:imgs.length,broken:[],fallback:[],cardTiles:[]};
 for(const i of imgs){
   const src=i.currentSrc||i.getAttribute('src')||'';
   const r=i.getBoundingClientRect();
   const d={src:src.slice(0,180),alt:i.alt,cls:i.className,complete:i.complete,nw:i.naturalWidth,w:Math.round(r.width),h:Math.round(r.height),parent:i.parentElement?i.parentElement.className:''};
   if(i.complete && i.naturalWidth===0 && (i.getAttribute('src')||i.getAttribute('srcset'))) out.broken.push(d);
   if(src.includes('cardback-ouvrium')||src.includes('card-fallback')) out.fallback.push(d);
 }
 out.overflow=document.documentElement.scrollWidth>innerWidth;
 return out;
}"""

results=[]
failures=[]

def check(cond,msg):
 if not cond: failures.append(msg)

with sync_playwright() as p:
 b=p.chromium.launch(executable_path="/usr/bin/google-chrome" if os.path.exists("/usr/bin/google-chrome") else None)
 for size,vp in (("1440",{"width":1440,"height":900}),("390",{"width":390,"height":844})):
  for name,path in (("shop","shop/index.html?game=anime"),("collection","collection.html")):
   ctx=b.new_context(viewport=vp,reduced_motion="reduce")
   ctx.add_init_script(AGE)
   pg=ctx.new_page()
   blocked=[];console=[];errors=[]
   def route(rt):
    u=rt.request.url
    if urlparse(u).hostname in ("127.0.0.1","localhost"):
      rt.continue_()
    else:
      blocked.append(u)
      rt.abort("blockedbyclient")
   pg.route("**/*",route)
   pg.on("console",lambda m: console.append({"text":m.text,"url":m.location.get("url","")}) if m.type=="error" else None)
   pg.on("pageerror",lambda e:errors.append(str(e)))
   pg.goto(BASE+path,wait_until="load")
   pg.wait_for_timeout(800)
   pg.evaluate("""()=>document.querySelectorAll('img[loading=lazy]').forEach(i=>i.loading='eager')""")
   pg.wait_for_timeout(1500)
   info=pg.evaluate(INSPECT)

   # Record page counts before the synthetic probe below adds its own blocked request.
   page_blocked=len(blocked); page_console=list(console); page_errors=list(errors)

   # Probe a dynamically inserted card image with srcset, inside the same kind of container.
   probe=pg.evaluate("""async()=>{
    const host=document.createElement('div');
    host.className='si-art';host.style.cssText='position:absolute;left:-10000px;width:100px';
    const img=document.createElement('img');
    img.alt='Probe card name';
    img.srcset='https://images.example.invalid/probe-2x.png 1x';
    img.src='https://images.example.invalid/probe.png';
    const start=document.body.appendChild(host);
    host.appendChild(img);
    await new Promise(r=>setTimeout(r,500));
    const out={src:img.currentSrc||img.src,alt:img.alt,nw:img.naturalWidth,shared:img.classList.contains('card-img-fallback')};
    // A repeated error must not request or swap anything again.
    let changes=0;const obs=new MutationObserver(ms=>changes+=ms.length);
    obs.observe(img,{attributes:true,attributeFilter:['src','srcset']});
    img.dispatchEvent(new Event('error'));
    await new Promise(r=>setTimeout(r,100));
    obs.disconnect();out.loopChanges=changes;
    host.remove();return out;
   }""")

   # Snapshot: put the first available shop/collection card tile in view, consistently before and after.
   pg.evaluate("""()=>{
     const t=document.querySelector('.sitem, .coll-card');
     if(t){t.scrollIntoView({block:'start'});scrollBy(0,-120);}
   }""")
   pg.wait_for_timeout(300)
   if OUT:
    pg.screenshot(path=os.path.join(OUT,f"{name}-{LABEL}-{size}.png"))

   net=[c for c in page_console if c["url"] and urlparse(c["url"]).hostname not in (None,"127.0.0.1","localhost")]
   other=[c for c in page_console if c not in net]
   shared=pg.evaluate("""()=>[...document.querySelectorAll('img.card-img-fallback')].map(i=>({ok:i.complete&&i.naturalWidth>0,alt:i.alt}))""")
   tiles=pg.evaluate("""()=>[...document.querySelectorAll('.sitem .si-art, .coll-card .coll-art')].map(t=>{
      const r=t.getBoundingClientRect();const i=t.querySelector('img');
      return {w:Math.round(r.width),h:Math.round(r.height),broken:!!i&&i.complete&&i.naturalWidth===0};
   })""")
   res={"label":LABEL,"page":name,"size":size,"blocked_requests":page_blocked,
        "console_network":len(net),"console_other":len(other),"other_details":other,"page_errors":page_errors,
        "images":info["total"],"broken":len(info["broken"]),"broken_details":info["broken"][:12],
        "fallback":len(info["fallback"]),"shared_fallback":len(shared),
        "zero_size_tiles":sum(1 for t in tiles if not t["w"] or not t["h"]),
        "probe":probe,"horizontal_overflow":info["overflow"]}
   results.append(res)
   print(f"{LABEL} {name} {size}: blocked requests={len(blocked)}, blocked-network console errors={len(net)}, "
         f"other console errors={len(other)}, page errors={len(page_errors)}, broken images={len(info['broken'])}, "
         f"card-back images={len(info['fallback'])}, shared fallback={len(shared)}",flush=True)
   key=f"{name} {size}"
   check(not info["broken"],key+": broken images")
   check(len(shared)>0 and all(x["ok"] and x["alt"] for x in shared),key+": shared fallback missing or alt lost")
   check(not other and not errors,key+": unexpected console or page errors")
   check(probe["shared"] and probe["nw"]>0 and probe["alt"]=="Probe card name" and probe["loopChanges"]==0,key+": dynamic probe "+json.dumps(probe))
   check(res["zero_size_tiles"]==0,key+": collapsed tiles")
   ctx.close()

 # Reveal a card on a pack page.
 ctx=b.new_context(viewport={"width":1440,"height":900},reduced_motion="reduce")
 ctx.add_init_script(AGE)
 pg=ctx.new_page()
 pg.route("**/*",lambda rt: rt.continue_() if urlparse(rt.request.url).hostname in ("127.0.0.1","localhost") else rt.abort("blockedbyclient"))
 pg.goto(BASE+"pack-pokemon-5.html")
 pg.wait_for_selector("#tearBtn",state="attached");pg.wait_for_timeout(400)
 pg.locator("#skip").evaluate("e=>e.click()")
 pg.wait_for_timeout(1500)
 pg.evaluate("""()=>document.querySelectorAll('#demoReveal img, #reveal img, .face img').forEach(i=>i.loading='eager')""")
 pg.wait_for_timeout(800)
 rev=pg.evaluate("""()=>[...document.querySelectorAll('.face img')].map(i=>({src:i.currentSrc||i.src,alt:i.alt,nw:i.naturalWidth,complete:i.complete,shared:i.classList.contains('card-img-fallback')}))""")
 print(f"{LABEL} reveal 1440: card images={len(rev)}, broken={sum(1 for x in rev if x['complete'] and not x['nw'])}, "
       f"shared fallback={sum(1 for x in rev if x['shared'])}",flush=True)
 check(len(rev)>0 and all(x["nw"]>0 for x in rev),"reveal: missing or broken card images "+json.dumps(rev))
 ctx.close()
 b.close()
srv.shutdown()
if args.report:
 with open(args.report,"w") as f: json.dump({"results":results,"reveal":rev,"failures":failures},f,indent=2,ensure_ascii=False)
for f in failures: print("FAIL",f)
print("card image fallback test: "+("FAIL" if failures else "PASS"))
sys.exit(1 if failures else 0)
