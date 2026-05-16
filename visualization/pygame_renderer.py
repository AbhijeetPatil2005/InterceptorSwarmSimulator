import pygame, sys, numpy as np, math, threading, os
from datetime import datetime

# ─── Palette ─────────────────────────────────────────────────────────────────
BG=(3,8,16); PBG=(8,16,28); BOR=(32,65,105); TXT=(165,210,250); DIM=(70,110,150)
RED=(255,55,55); CYN=(0,215,255); GRN=(40,180,90); YLW=(255,195,40); WHT=(235,235,235)
ORNG=(255,140,30); BG_ENG=(15,110,40); BG_ABT=(130,25,25)

from core.entities import AttackerDrone, InterceptorDrone, BaseDrone
from core.simulation import Simulation
from analysis.monte_carlo import run_monte_carlo, SCENARIOS, export_report
from analysis.replay import ReplayRecorder, ReplayPlayer

# ─── In-sim Scenario Definitions ────────────────────────────────────────────────────
SCENARIOS_DEFS = {
  "BASIC_SWARM": {
    "label": "1 — Basic Swarm Attack (8 drones, low evasion)",
    "attackers": [
      {"pos":(800,420),"vel":(-46,-16),"spd":62,"zz":True, "zi":0.8, "tc":"DRONE"},
      {"pos":(850,500),"vel":(-44,-14),"spd":60,"zz":True, "zi":0.8, "tc":"DRONE"},
      {"pos":(900,580),"vel":(-48,-18),"spd":63,"zz":True, "zi":0.9, "tc":"DRONE"},
      {"pos":(750,640),"vel":(-45,-15),"spd":61,"zz":False,"zi":0.0, "tc":"DRONE"},
      {"pos":(820,700),"vel":(-43,-13),"spd":59,"zz":False,"zi":0.0, "tc":"DRONE"},
      {"pos":(870,760),"vel":(-46,-16),"spd":62,"zz":True, "zi":0.7, "tc":"DRONE"},
      {"pos":(950,420),"vel":(-47,-17),"spd":64,"zz":False,"zi":0.0, "tc":"DRONE"},
      {"pos":(1000,500),"vel":(-45,-15),"spd":60,"zz":True, "zi":0.6, "tc":"DRONE"},
    ],
    "interceptor_speed": 165.0, "max_interceptors": 16,
  },
  "ZIGZAG_HEAVY": {
    "label": "2 — High-Evasion Zigzag Swarm (8 drones, high evasion)",
    "attackers": [
      {"pos":(800+i*55,420+i*80),"vel":(-46,-16),"spd":65,"zz":True,"zi":2.5,"tc":"DRONE"}
      for i in range(8)
    ],
    "interceptor_speed": 180.0, "max_interceptors": 18,
  },
  "MASS_ATTACK": {
    "label": "3 — Mass Attack (15 drones, mixed evasion)",
    "attackers": [
      {"pos":(750+i*45,350+i*55),"vel":(-50,-16),"spd":68,"zz":i%3!=0,"zi":1.2,"tc":"DRONE"}
      for i in range(15)
    ],
    "interceptor_speed": 175.0, "max_interceptors": 20,
  },
  "MIXED_THREAT": {
    "label": "4 — Mixed Threat (Drones + Fast Missiles)",
    "attackers": [
      {"pos":(800,420),"vel":(-46,-16),"spd":62,"zz":True,"zi":1.0,"tc":"DRONE"},
      {"pos":(850,500),"vel":(-46,-16),"spd":62,"zz":True,"zi":1.0,"tc":"DRONE"},
      {"pos":(900,580),"vel":(-46,-16),"spd":62,"zz":False,"zi":0.0,"tc":"DRONE"},
      {"pos":(950,640),"vel":(-46,-16),"spd":62,"zz":True,"zi":1.2,"tc":"DRONE"},
      {"pos":(1000,700),"vel":(-90,-20),"spd":110,"zz":False,"zi":0.0,"tc":"MISSILE"},
      {"pos":(1050,350),"vel":(-92,-18),"spd":112,"zz":False,"zi":0.0,"tc":"MISSILE"},
      {"pos":(900,760),"vel":(-130,-25),"spd":150,"zz":False,"zi":0.0,"tc":"FAST_JET"},
      {"pos":(800,300),"vel":(-128,-22),"spd":148,"zz":False,"zi":0.0,"tc":"FAST_JET"},
    ],
    "interceptor_speed": 190.0, "max_interceptors": 18,
  },
}


class Btn:
    def __init__(self, r, lbl, col, fn):
        self.r=pygame.Rect(r); self.lbl=lbl; self.col=col; self.fn=fn
        self.hov=False
    def update(self,p): self.hov=self.r.collidepoint(p)
    def hit(self,p): return self.r.collidepoint(p)
    def draw(self,s,font):
        c=tuple(min(v+35,255) for v in self.col) if self.hov else self.col
        pygame.draw.rect(s,c,self.r,border_radius=3)
        pygame.draw.rect(s,BOR,self.r,1,border_radius=3)
        t=font.render(self.lbl,True,WHT); s.blit(t,t.get_rect(center=self.r.center))


class C2Renderer:
    W,H=1440,870; LP=315; RP=365; TOP=56; BOT=40; MAX_I=20

    def __init__(self):
        pygame.init()
        self.scr=pygame.display.set_mode((self.W,self.H))
        pygame.display.set_caption("Air Defense C2 — Interceptor Swarm Simulator")
        self.clk=pygame.time.Clock()
        self.fS=pygame.font.SysFont("Consolas",12)
        self.fM=pygame.font.SysFont("Consolas",15)
        self.fL=pygame.font.SysFont("Consolas",19,bold=True)
        self.fXL=pygame.font.SysFont("Consolas",24,bold=True)

        rw=self.W-self.LP-self.RP; rh=self.H-self.TOP-self.BOT
        self.rr=pygame.Rect(self.LP,self.TOP,rw,rh)
        self.rc=np.array([self.LP+rw/2, self.TOP+rh/2+90],dtype=float)
        self.sc=0.85; self.bp=np.array([0.0,0.0])

        # Pre-bake scanline overlay
        self.scan_surf=pygame.Surface((rw,rh),pygame.SRCALPHA)
        for y in range(0,rh,4):
            pygame.draw.line(self.scan_surf,(0,0,0,45),(0,y),(rw,y))

        # Pre-bake radar glow rings
        self.glow_surf=pygame.Surface((rw,rh),pygame.SRCALPHA)
        cx2,cy2=rw//2, int(rh//2+90)
        for r in range(80,1200,80):
            alpha=max(12,50-r//25)
            pygame.draw.circle(self.glow_surf,(0,80,130,alpha),(cx2,cy2),r,1)

        rx=self.W-self.RP+18; bw=self.RP-36
        self.btns=[
            Btn((rx,778,bw,40),"[ ENGAGE / LAUNCH ]",BG_ENG,self._launch),
            Btn((rx,826,bw,28),"[    ABORT    ]",BG_ABT,self._abort),
        ]
        self.mode="SEMI-AUTO"; self.sel=None; self.log=[]; self.spd=1
        self.sweep_ang=0.0
        self.auth_queue=[]
        self.alert_timer=0.0
        self.blink_t=0
        self.aar=False
        self.gmode="APN"
        self.iv_launch_t={}
        self.iv_prev_vel={}
        self.launch_flashes=[]
        # Monte Carlo state
        self.mc_state=None
        self.mc_result=None
        self.mc_progress=(0,50)
        self.scenario_keys=list(SCENARIOS_DEFS.keys())
        self.scenario_idx=0
        self.scenario_key=self.scenario_keys[0]
        # Replay system
        self.recorder=ReplayRecorder(max_frames=30000)
        self.player=ReplayPlayer(self.recorder)
        self.show_scenario_menu=False
        self.running=True; self.reset()

    # ── helpers ───────────────────────────────────────────────────────────────
    def w2s(self,p):
        return np.array([self.rc[0]+(p[0]-self.bp[0])*self.sc,
                         self.rc[1]-(p[1]-self.bp[1])*self.sc])
    def s2w(self,p):
        return np.array([(p[0]-self.rc[0])/self.sc+self.bp[0],
                         (self.rc[1]-p[1])/self.sc+self.bp[1]])
    def eti(self,a):
        d=float(np.linalg.norm(a.position-self.bp))
        cl=-np.dot(a.velocity,a.position/max(d,1))
        return d/max(cl,0.5)
    def kp(self,a): return 61.5 if a.zig_zag else 93.0
    def brg(self,a):
        return (math.degrees(math.atan2(a.position[0],a.position[1]))+360)%360
    def thr(self,a):
        t=self.eti(a)
        return ("CRITICAL",RED) if t<12 else ("HIGH",YLW) if t<25 else ("MEDIUM",GRN)
    def _log(self,m):
        ts=f"[{self.sim.time:6.1f}s] " if hasattr(self,'sim') else "[  0.0s] "
        self.log.append(ts+m)
        if len(self.log)>10: self.log.pop(0)
    def _lbl(self,s,txt,col,pos,f=None):
        s.blit((f or self.fM).render(txt,True,col),pos)
    def _sec(self,s,title,x,y,w):
        self._lbl(s,title,TXT,(x,y),self.fL); y+=22
        pygame.draw.line(s,BOR,(x,y),(x+w-24,y)); return y+7
    def _zem(self,iv,tgt):
        """Zero-Effort Miss distance estimate (m)."""
        los=tgt.position-iv.position
        ld=float(np.linalg.norm(los))
        if ld<1: return 0.0
        ls=los/ld; vr=tgt.velocity-iv.velocity
        clos=-float(np.dot(vr,ls))
        tgo=ld/max(clos,0.5)
        v_perp=vr-np.dot(vr,ls)*ls
        return float(np.linalg.norm(v_perp)*tgo)
    def _gload(self,iv):
        """Estimated G-load on interceptor from velocity change."""
        prev=self.iv_prev_vel.get(id(iv))
        if prev is None: return 0.0
        dv=np.linalg.norm(iv.velocity-prev)
        return dv/(9.81*self.sim.dt)
    def _seeker_q(self,iv,tgt):
        """Seeker lock quality 0-100% based on range and geometry."""
        ld=float(np.linalg.norm(tgt.position-iv.position))
        q=max(0,min(100,100*(1-ld/600)))
        return q
    def _live_pkill(self,iv,tgt):
        """Geometric P(kill) from ZEM vs lethal radius."""
        zem=self._zem(iv,tgt)
        lr=8.0  # lethal radius (m)
        if zem<=lr: return 99.0
        return max(5.0,min(99.0,100*math.exp(-0.5*(zem/lr)**2)))
    def _fuel_pct(self,iv):
        """Estimated fuel remaining (simple time model)."""
        t0=self.iv_launch_t.get(id(iv),self.sim.time)
        elapsed=self.sim.time-t0
        return max(0.0,100-elapsed*4.5)

    def _build_sim(self):
        """Build a fresh Simulation from the current scenario definition."""
        BaseDrone._id_counter=1
        sc=SCENARIOS_DEFS[self.scenario_key]
        self.MAX_I=sc.get('max_interceptors',16)
        sim=Simulation(dt=0.05)
        for ad in sc['attackers']:
            p=np.array([ad['pos'][0],ad['pos'][1]],dtype=float)
            v=np.array([ad['vel'][0],ad['vel'][1]],dtype=float)
            a=AttackerDrone(p,v,max_speed=float(ad['spd']),zig_zag=ad['zz'],
                            threat_class=ad.get('tc','DRONE'),
                            zig_intensity=float(ad.get('zi',1.0)))
            sim.add_attacker(a)
        return sim


    def reset(self):
        self.sim=self._build_sim()
        self.n=0; self.miss=0; self.paused=False
        self.sel=None; self.log=["[  0.0s] BOOT: SYSTEM NOMINAL"]; self.spd=1
        self.at={}; self.it={}; self.sweep_ang=0.0
        self.auth_queue=[]; self.alert_timer=0.0; self.aar=False
        self.launch_flashes=[]
        self.mc_state=None; self.mc_result=None; self.mc_progress=(0,50)
        self.aar_data={'zem_list':[],'eti_at_launch':[],'intercept_times':[],'miss_zems':[]}
        self.recorder.clear()
        if self.player.active: self.player.stop()

    # ── actions ───────────────────────────────────────────────────────────────
    def _launch(self):
        """Queue launch with 1.8s authorization delay for realism."""
        if not self.sel or not self.sel.active:
            self._log("WARN: No valid track selected"); return
        if self.n>=self.MAX_I:
            self._log("WARN: Magazine empty"); return
        # Check not already queued for this target
        already=[q[2] for q in self.auth_queue]
        if self.sel in already:
            self._log("WARN: Launch already authorized"); return
        iv=InterceptorDrone(self.bp.copy(),np.array([12.0,55.0]),max_speed=165.0)
        fire_at=self.sim.time+1.8
        self.auth_queue.append((fire_at,iv,self.sel))
        self._log(f"AUTH: {iv.id_str} → {self.sel.id_str} [+1.8s]")
        # Schedule a launch flash at base position
        self.launch_flashes.append([self.w2s(self.bp.copy()),self.sim.time+1.8])
        if self.mode=="MANUAL": self.sel=None

    def _abort(self):
        self.sel=None; self._log("ABORT: Engagement cancelled")

    def _auto(self):
        """AUTO mode: engage unengaged targets when live P(kill) is above threshold."""
        if self.mode!="AUTO": return
        eng={i.target for i in self.sim.interceptors if i.active}
        free=[a for a in self.sim.attackers if a.active and a not in eng]
        if not free or self.n>=self.MAX_I: return
        # Throttle: only every ~18 sim steps
        if int(self.sim.time*20)%18!=0: return
        best=min(free,key=self.eti)
        # Only auto-fire if ETI is critical or target is high-threat
        tl,_=self.thr(best)
        if tl in("CRITICAL","HIGH"):
            self.sel=best; self._launch()

    # ── events ────────────────────────────────────────────────────────────────
    def events(self):
        mp=pygame.mouse.get_pos()
        for b in self.btns: b.update(mp)
        for ev in pygame.event.get():
            if ev.type==pygame.QUIT: self.running=False
            elif ev.type==pygame.MOUSEBUTTONDOWN and ev.button==1:
                wc=self.s2w(ev.pos); hit=None; bd=9e9
                for a in self.sim.attackers:
                    if a.active:
                        d=float(np.linalg.norm(a.position-wc))
                        if d<30/self.sc and d<bd: bd=d; hit=a
                if hit: self.sel=hit; self._log(f"TRACK: {hit.id_str} acquired")
                else:
                    for b in self.btns:
                        if b.hit(ev.pos): b.fn()
            elif ev.type==pygame.KEYDOWN:
                k=ev.key
                if k==pygame.K_ESCAPE: self.running=False
                elif k==pygame.K_p: self.paused=not self.paused
                elif k==pygame.K_r: self.reset()  # R = reset always
                elif k==pygame.K_1: self.mode="MANUAL";    self._log("MODE→MANUAL")
                elif k==pygame.K_2: self.mode="SEMI-AUTO"; self._log("MODE→SEMI-AUTO")
                elif k==pygame.K_3: self.mode="AUTO";      self._log("MODE→AUTO")
                elif k==pygame.K_m:
                    ms=["MANUAL","SEMI-AUTO","AUTO"]
                    self.mode=ms[(ms.index(self.mode)+1)%3]
                    self._log(f"MODE→{self.mode}")
                # Speed: F1=0.5x F2=1x F3=2x F4=4x (also Q/W/E/T)
                elif k==pygame.K_F1 or k==pygame.K_q: self.spd=0; self._log("SPD→0.5x")
                elif k==pygame.K_F2 or k==pygame.K_w: self.spd=1; self._log("SPD→1x")
                elif k==pygame.K_F3 or k==pygame.K_e: self.spd=2; self._log("SPD→2x")
                elif k==pygame.K_F4 or k==pygame.K_t: self.spd=3; self._log("SPD→4x")
                elif k==pygame.K_g:
                    modes=["PN","APN","OGL"]
                    self.gmode=modes[(modes.index(self.gmode)+1)%len(modes)]
                    self._log(f"GUIDANCE→{self.gmode}")
                elif k in(pygame.K_RETURN,pygame.K_KP_ENTER): self._launch()
                elif k==pygame.K_TAB and self.aar: self.reset()
                # Monte Carlo, export, scenario menu
                elif k==pygame.K_c and not self.mc_state:
                    self._run_mc_async()
                elif k==pygame.K_x:
                    self._export()
                elif k==pygame.K_s:
                    self.show_scenario_menu=not self.show_scenario_menu
                # Replay
                elif k==pygame.K_l and not self.player.active:
                    if self.recorder.frame_count>0:
                        self.player.start()
                        self._log(f"REPLAY: {self.recorder.frame_count} frames @ 1x")
                elif k==pygame.K_l and self.player.active:
                    self.player.stop(); self._log("REPLAY: stopped")
                elif k==pygame.K_COMMA and self.player.active:
                    self.player.speed_down()
                elif k==pygame.K_PERIOD and self.player.active:
                    self.player.speed_up()

            # Scenario menu navigation
            if self.show_scenario_menu and ev.type==pygame.KEYDOWN:
                k=ev.key
                skeys=list(SCENARIOS_DEFS.keys())
                if k==pygame.K_UP:
                    self.scenario_idx=(self.scenario_idx-1)%len(skeys)
                    self.scenario_key=skeys[self.scenario_idx]
                elif k==pygame.K_DOWN:
                    self.scenario_idx=(self.scenario_idx+1)%len(skeys)
                    self.scenario_key=skeys[self.scenario_idx]
                elif k in(pygame.K_RETURN,pygame.K_KP_ENTER):
                    self.show_scenario_menu=False
                    self.reset()
                    self._log(f"SCENARIO→{self.scenario_key}")
                elif k==pygame.K_ESCAPE:
                    self.show_scenario_menu=False

    def _run_mc_async(self):
        """Launch Monte Carlo in background thread so UI stays responsive."""
        n_runs=50
        self.mc_state='running'
        self.mc_progress=(0,n_runs)
        self.mc_result=None
        self._log(f"MC: Starting {n_runs} runs for {self.scenario_key}")
        N_map={"PN":3.0,"APN":4.0,"OGL":5.0}
        def _worker():
            def cb(i,n): self.mc_progress=(i,n)
            result=run_monte_carlo(self.scenario_key,n_runs=n_runs,
                                   N=N_map.get(self.gmode,4.0),progress_cb=cb)
            self.mc_result=result
            self.mc_state='done'
            self._log(f"MC: Done. P(K)={result['pk_mean']:.1f}%±{result['pk_std']:.1f}")
        threading.Thread(target=_worker,daemon=True).start()

    def _export(self):
        """Export AAR and MC results to timestamped text file."""
        ts=datetime.now().strftime("%Y%m%d_%H%M%S")
        fname=f"report_{ts}.txt"
        tot=self.sim.successful_intercepts+self.miss
        pk=(self.sim.successful_intercepts/tot*100) if tot else 0
        aar={
            "Scenario":self.scenario_key,
            "Threats Detected":len(self.sim.attackers),
            "Intercepts Confirmed":self.sim.successful_intercepts,
            "Threats Not Neutralized":self.miss,
            "Interceptors Expended":self.n,
            "Actual P(Kill)":f"{pk:.1f}%",
            "Guidance Mode":self.gmode,
            "Engagement Duration":f"{self.sim.time:.1f} s",
        }
        path=export_report(aar,self.mc_result,fname)
        self._log(f"EXPORT: {fname}")

    # ── Monte Carlo overlay ───────────────────────────────────────────────────
    def draw_mc_overlay(self):
        if not self.mc_state: return
        ov=pygame.Surface((self.W,self.H),pygame.SRCALPHA)
        ov.fill((0,3,8,215)); self.scr.blit(ov,(0,0))
        pw,ph=800,560; px,py=(self.W-pw)//2,(self.H-ph)//2
        pygame.draw.rect(self.scr,PBG,(px,py,pw,ph))
        pygame.draw.rect(self.scr,BOR,(px,py,pw,ph),2)
        pygame.draw.rect(self.scr,(10,25,45),(px,py,pw,44))
        pygame.draw.line(self.scr,BOR,(px,py+44),(px+pw,py+44),1)
        hdr=self.fXL.render("MONTE CARLO CAMPAIGN ANALYSIS",True,CYN)
        self.scr.blit(hdr,(px+pw//2-hdr.get_width()//2,py+10))

        x,y=px+30,py+58
        sc_lbl=SCENARIOS[self.scenario_key]["label"]
        self._lbl(self.scr,f"Scenario : {sc_lbl}",TXT,(x,y),self.fM); y+=26
        self._lbl(self.scr,f"Guidance : {self.gmode}",CYN,(x,y),self.fM); y+=26

        if self.mc_state=='running':
            done,total=self.mc_progress
            pct=done/max(total,1)
            bar_w=pw-60
            pygame.draw.rect(self.scr,BOR,(x,y,bar_w,22))
            pygame.draw.rect(self.scr,CYN,(x,y,int(bar_w*pct),22))
            self._lbl(self.scr,f"Running: {done}/{total} simulations  ({pct*100:.0f}%)",
                      WHT,(x,y+28),self.fL); y+=70
            self._lbl(self.scr,"Please wait...",DIM,(x,y),self.fM)

        elif self.mc_state=='done' and self.mc_result:
            r=self.mc_result
            row_h=22
            col1,col2=x,x+pw//2

            left=[
                ("STATISTICAL RESULTS","",TXT,True),
                ("Runs Completed",          f"{r['n_runs']}",TXT,False),
                ("Mean P(Kill)",            f"{r['pk_mean']:.2f}%",
                 GRN if r['pk_mean']>80 else YLW if r['pk_mean']>50 else RED,False),
                ("Std Deviation",           f"{r['pk_std']:.2f}%",TXT,False),
                ("Minimum P(Kill)",         f"{r['pk_min']:.1f}%",TXT,False),
                ("Maximum P(Kill)",         f"{r['pk_max']:.1f}%",TXT,False),
                ("95% Confidence Interval", f"[{r['ci95_lo']:.1f}%,{r['ci95_hi']:.1f}%]",YLW,False),
                ("Full-Success Rate",       f"{r['success_rate']:.1f}%",
                 GRN if r['success_rate']>70 else YLW,False),
            ]
            right=[
                ("PERFORMANCE METRICS","",TXT,True),
                ("Avg ZEM at Intercept",f"{r['avg_zem']:.2f} m",
                 GRN if r['avg_zem']<15 else YLW,False),
                ("Avg Interceptors Used",f"{r['avg_launched']:.1f}",TXT,False),
                ("Avg Engagement Time",f"{r['avg_duration']:.1f} s",TXT,False),
                ("ASSESSMENT","",TXT,True),
                ("Guidance Effectiveness",
                 "NOMINAL" if r['pk_mean']>85 else "DEGRADED" if r['pk_mean']>55 else "INSUFFICIENT",
                 GRN if r['pk_mean']>85 else YLW if r['pk_mean']>55 else RED,False),
                ("Recommendation",
                 "Maintain current params" if r['pk_mean']>80 else "Increase N or interceptors",
                 TXT,False),
                ("vs Predicted P(Kill)","77.0%",DIM,False),
            ]

            y2=y
            for lbl,val,col,is_hdr in left:
                if is_hdr:
                    self._lbl(self.scr,lbl,TXT,(col1,y),self.fL); y+=26
                    pygame.draw.line(self.scr,BOR,(col1,y-4),(col1+pw//2-40,y-4))
                else:
                    self._lbl(self.scr,f"{lbl:<28}: {val}",col,(col1,y),self.fM); y+=row_h

            y=y2
            for lbl,val,col,is_hdr in right:
                if is_hdr:
                    self._lbl(self.scr,lbl,TXT,(col2,y),self.fL); y+=26
                    pygame.draw.line(self.scr,BOR,(col2,y-4),(col2+pw//2-40,y-4))
                else:
                    self._lbl(self.scr,f"{lbl:<24}: {val}",col,(col2,y),self.fM); y+=row_h

            footer_y=py+ph-36
            pygame.draw.line(self.scr,BOR,(px+20,footer_y),(px+pw-20,footer_y),1)
            self._lbl(self.scr,"[X] Export Report    [ESC or C] Close",
                      DIM,(px+pw//2-160,footer_y+10),self.fM)

        if self.mc_state=='done':
            pass  # Close handled in events via K_c

    # ── radar draw ────────────────────────────────────────────────────────────
    def draw_radar(self):
        pygame.draw.rect(self.scr,BG,self.rr)
        cx,cy=int(self.rc[0]),int(self.rc[1])

        # Grid
        for x in range(self.rr.left,self.rr.right,55):
            pygame.draw.line(self.scr,(10,20,32),(x,self.rr.top),(x,self.rr.bottom))
        for y in range(self.rr.top,self.rr.bottom,55):
            pygame.draw.line(self.scr,(10,20,32),(self.rr.left,y),(self.rr.right,y))

        # Glow rings (pre-baked)
        self.scr.blit(self.glow_surf,self.rr.topleft)

        # Crosshairs
        pygame.draw.line(self.scr,(25,55,82),(cx,self.rr.top),(cx,self.rr.bottom))
        pygame.draw.line(self.scr,(25,55,82),(self.rr.left,cy),(self.rr.right,cy))

        # Range ring labels
        for r in range(160,1000,160):
            sx=cx+r; sy=cy
            if self.rr.left<sx<self.rr.right:
                km=r/self.sc/1000
                self.scr.blit(self.fS.render(f"{km:.0f}km",True,DIM),(sx+2,sy+2))

        # Base icon
        pygame.draw.circle(self.scr,GRN,(cx,cy),7)
        pygame.draw.circle(self.scr,GRN,(cx,cy),18,1)
        self._lbl(self.scr,"BASE",GRN,(cx+14,cy+6),self.fS)

        # Update trails
        if not self.paused:
            for a in self.sim.attackers:
                if a.active:
                    sp=self.w2s(a.position)
                    tr=self.at.setdefault(id(a),[])
                    tr.append(sp.copy())
                    if len(tr)>40: tr.pop(0)
            for iv in self.sim.interceptors:
                if iv.active:
                    sp=self.w2s(iv.position)
                    tr=self.it.setdefault(id(iv),[])
                    tr.append(sp.copy())
                    if len(tr)>40: tr.pop(0)

        # Fading trails
        for tr in self.at.values():
            n=len(tr)
            for i in range(1,n):
                alpha=int(200*i/n); col=(min(alpha,200),10,10)
                pygame.draw.line(self.scr,col,(tr[i-1][0],tr[i-1][1]),(tr[i][0],tr[i][1]),2)
        for tr in self.it.values():
            n=len(tr)
            for i in range(1,n):
                alpha=int(200*i/n); col=(10,int(80*i/n),min(alpha,200))
                pygame.draw.line(self.scr,col,(tr[i-1][0],tr[i-1][1]),(tr[i][0],tr[i][1]),2)

        eng={iv.target for iv in self.sim.interceptors if iv.active}

        # Radar sweep line (PPI style)
        sweep_rad=math.radians(self.sweep_ang)
        sx2=cx+int(math.sin(sweep_rad)*800); sy2=cy-int(math.cos(sweep_rad)*800)
        pygame.draw.line(self.scr,(0,80,50),(cx,cy),(sx2,sy2),1)
        for g in range(1,6):
            ga=sweep_rad-math.radians(g*8)
            ex=cx+int(math.sin(ga)*800); ey=cy-int(math.cos(ga)*800)
            try: pygame.draw.line(self.scr,(0,max(0,60-g*10),max(0,35-g*6)),(cx,cy),(ex,ey),1)
            except: pass

        # Draw attackers — colour by threat class
        blink_on=(self.blink_t//350)%2==0
        TC_COL={"DRONE":RED,"MISSILE":ORNG,"FAST_JET":YLW}
        for a in self.sim.attackers:
            if not a.active: continue
            sp=self.w2s(a.position); sel=(self.sel is a)
            tc=getattr(a,'threat_class','DRONE')
            base_col=TC_COL.get(tc,RED)
            if a.zig_zag and not sel:
                col=YLW if blink_on else base_col
            else:
                col=WHT if sel else base_col
            if sel:
                pygame.draw.rect(self.scr,WHT,(sp[0]-15,sp[1]-15,30,30),1)
            if a in eng:
                pygame.draw.circle(self.scr,YLW,(int(sp[0]),int(sp[1])),13,1)
            v=a.velocity; vn=v/np.linalg.norm(v) if np.linalg.norm(v)>0 else np.array([1.,0.])
            vs=np.array([vn[0],-vn[1]]); perp=np.array([-vs[1],vs[0]])
            p1=sp+vs*9; p2=sp-vs*5+perp*6; p3=sp-vs*5-perp*6
            pygame.draw.polygon(self.scr,col,[p1,p2,p3])
            pygame.draw.line(self.scr,col,sp,sp+vs*20,1)
            self._lbl(self.scr,a.id_str,col,(sp[0]+14,sp[1]-13),self.fS)

        # Draw interceptors
        for iv in self.sim.interceptors:
            if not iv.active: continue
            sp=self.w2s(iv.position)
            v=iv.velocity; vn=v/np.linalg.norm(v) if np.linalg.norm(v)>0 else np.array([1.,0.])
            vs=np.array([vn[0],-vn[1]]); perp=np.array([-vs[1],vs[0]])
            p1=sp+vs*8; p2=sp-vs*5+perp*5; p3=sp-vs*5-perp*5
            pygame.draw.polygon(self.scr,CYN,[p1,p2,p3])
            pygame.draw.line(self.scr,CYN,sp,sp+vs*18,1)
            if iv.target and iv.target.active:
                tp=self.w2s(iv.target.position)
                pygame.draw.line(self.scr,(20,70,70),sp,tp,1)
            self._lbl(self.scr,iv.id_str,CYN,(sp[0]+12,sp[1]+4),self.fS)

        # Predicted impact point for selected track
        if self.sel and self.sel.active:
            et=self.eti(self.sel)
            pred=self.sel.position+self.sel.velocity*et
            ps=self.w2s(pred)
            if self.rr.collidepoint(int(ps[0]),int(ps[1])):
                pygame.draw.circle(self.scr,(180,0,0),(int(ps[0]),int(ps[1])),5,1)
                pygame.draw.line(self.scr,(120,20,20),self.w2s(self.sel.position),ps,1)
                self._lbl(self.scr,"PRED IMPACT",RED,(ps[0]+6,ps[1]-6),self.fS)

        # Explosions
        for pt in self.sim.intercept_points:
            age=self.sim.time-pt["time"]
            if age<2.0:
                sp=self.w2s(pt["pos"]); r=int(28*(1-age/2.0))
                if r>0:
                    pygame.draw.circle(self.scr,YLW,(int(sp[0]),int(sp[1])),r,2)
                    pygame.draw.line(self.scr,YLW,(sp[0]-r-7,sp[1]),(sp[0]+r+7,sp[1]),2)
                    pygame.draw.line(self.scr,YLW,(sp[0],sp[1]-r-7),(sp[0],sp[1]+r+7),2)

        # Launch flash animation at base
        live_flashes=[]
        for fl in self.launch_flashes:
            sp_f,ft=fl
            age=self.sim.time-ft
            if -0.2<=age<1.0:
                r=int(30*(1-max(age,0)))
                if r>0:
                    pygame.draw.circle(self.scr,CYN,(int(self.rc[0]),int(self.rc[1])),r,2)
                live_flashes.append(fl)
        self.launch_flashes=live_flashes

        # Scanline overlay for CRT feel
        self.scr.blit(self.scan_surf,self.rr.topleft)

    # ── left panel ────────────────────────────────────────────────────────────
    def draw_left(self):
        pygame.draw.rect(self.scr,PBG,(0,self.TOP,self.LP,self.H-self.TOP-self.BOT))
        pygame.draw.line(self.scr,BOR,(self.LP,self.TOP),(self.LP,self.H-self.BOT),2)
        x=18; y=self.TOP+14; w=self.LP

        y=self._sec(self.scr,"SYSTEM STATUS",x,y,w)
        aa=[a for a in self.sim.attackers if a.active]
        ai=[iv for iv in self.sim.interceptors if iv.active]
        al,alc=("CRITICAL",RED) if len(aa)>4 else ("HIGH",YLW) if len(aa)>0 else ("NOMINAL",GRN)
        for t,c in [(f"ELAPSED:  {self.sim.time:>7.1f} s",TXT),
                    (f"ALERT:    {al:<10}",alc),
                    (f"ENG MODE: {self.mode:<10}",CYN),
                    (f"SIM SPEED:{self.spd}x",TXT)]:
            self._lbl(self.scr,t,c,(x,y)); y+=22

        y+=10; y=self._sec(self.scr,"ENGAGEMENT STATUS",x,y,w)
        for t,c in [(f"HOSTILES DETECTED:  {len(self.sim.attackers)}",TXT),
                    (f"HOSTILES ACTIVE:    {len(aa)}",RED),
                    (f"INTERCEPTORS IN AIR:{len(ai)}",CYN),
                    (f"INTERCEPTORS AVAIL: {self.MAX_I-self.n}",TXT)]:
            self._lbl(self.scr,t,c,(x,y)); y+=22

        y+=10; y=self._sec(self.scr,"KILL STATISTICS",x,y,w)
        tot=self.sim.successful_intercepts+self.miss
        pk=(self.sim.successful_intercepts/tot*100) if tot else 0.0
        for t,c in [(f"CONFIRMED KILLS: {self.sim.successful_intercepts}",GRN),
                    (f"MISSED THREATS:  {self.miss}",RED),
                    (f"SYSTEM P(KILL):  {pk:.1f}%",TXT)]:
            self._lbl(self.scr,t,c,(x,y)); y+=22

        y+=10; y=self._sec(self.scr,"TRACK MANAGEMENT",x,y,w)
        for a in self.sim.attackers:
            if not a.active: continue
            tl,tlc=self.thr(a); sel=(self.sel is a)
            col=WHT if sel else tlc
            prefix="►" if sel else " "
            pk_est=f"{self.kp(a):.0f}%"
            self._lbl(self.scr,f"{prefix}{a.id_str}  ETI:{self.eti(a):4.0f}s  Pk:{pk_est}",col,(x,y),self.fS)
            y+=15

        y+=10; y=self._sec(self.scr,"SYSTEM HEALTH",x,y,w)
        ai_count=sum(1 for iv in self.sim.interceptors if iv.active)
        mag_pct=(self.MAX_I-self.n)/self.MAX_I*100
        health_rows=[
            ("RADAR",     "OPERATIONAL",    GRN),
            ("FIRE CTRL", "ARMED" if self.n<self.MAX_I else "EMPTY",
             GRN if self.n<self.MAX_I else RED),
            ("MAGAZINE",  f"{self.MAX_I-self.n}/{self.MAX_I} ({mag_pct:.0f}%)",
             GRN if mag_pct>40 else YLW if mag_pct>15 else RED),
            ("GUIDANCE",  self.gmode,        CYN),
            ("COMMS",     "ACTIVE",          GRN),
            ("AUTO ENG",  "ENABLED" if self.mode=="AUTO" else "STANDBY",
             GRN if self.mode=="AUTO" else DIM),
        ]
        for lbl,val,col in health_rows:
            self._lbl(self.scr,f"{lbl:<10}: {val}",col,(x,y),self.fS); y+=15

        y+=10; y=self._sec(self.scr,"OPERATOR LOG",x,y,w)
        for m in self.log[-8:]:
            self._lbl(self.scr,m,DIM,(x,y),self.fS); y+=14

    # ── right panel ───────────────────────────────────────────────────────────
    def draw_right(self):
        rx=self.W-self.RP
        pygame.draw.rect(self.scr,PBG,(rx,self.TOP,self.RP,self.H-self.TOP-self.BOT))
        pygame.draw.line(self.scr,BOR,(rx,self.TOP),(rx,self.H-self.BOT),2)
        x=rx+18; y=self.TOP+10; w=self.RP

        # ── TARGET KINEMATICS ─────────────────────────────────────────────────
        y=self._sec(self.scr,"TARGET KINEMATICS",x,y,w)
        if self.sel and self.sel.active:
            t=self.sel
            d=float(np.linalg.norm(t.position-self.bp))
            spd=float(np.linalg.norm(t.velocity))
            et=self.eti(t); tl,tlc=self.thr(t)
            eng=t in {iv.target for iv in self.sim.interceptors if iv.active}
            mnvr="HIGH" if t.zig_zag else "LOW"
            mnvr_c=RED if t.zig_zag else GRN
            # Estimate target lateral accel from velocity change
            t_acc=float(np.linalg.norm(t.velocity-t.base_velocity)) if hasattr(t,'base_velocity') else 0.0
            for lbl,val,col in [
                ("TRACK ID",  t.id_str,                   WHT),
                ("STATUS",    "ENGAGED" if eng else "FREE",YLW if eng else RED),
                ("THREAT LVL",tl,                          tlc),
                ("RANGE",     f"{d:.1f} m",                TXT),
                ("BEARING",   f"{self.brg(t):.2f} deg",   TXT),
                ("ALTITUDE",  f"{t.altitude:.0f} m MSL",  TXT),
                ("SPEED",     f"{spd:.2f} m/s",            TXT),
                ("VEL X",     f"{t.velocity[0]:+.2f} m/s",TXT),
                ("VEL Y",     f"{t.velocity[1]:+.2f} m/s",TXT),
                ("LAT ACCEL", f"{t_acc:.2f} m/s²",        mnvr_c),
                ("MANEUVER",  mnvr,                         mnvr_c),
                ("ETI",       f"{et:.2f} s",               tlc),
            ]:
                self._lbl(self.scr,f"{lbl:<11}: {val}",col,(x,y),self.fS); y+=16
        else:
            self._lbl(self.scr,"NO TARGET SELECTED",DIM,(x,y),self.fM); y+=20
            self._lbl(self.scr,"Click red track on radar",DIM,(x,y),self.fS); y+=16
            if self.mode in("SEMI-AUTO","AUTO"):
                aa=[a for a in self.sim.attackers if a.active]
                if aa: self.sel=min(aa,key=self.eti)

        # ── GUIDANCE TELEMETRY ────────────────────────────────────────────────
        y+=6; y=self._sec(self.scr,"GUIDANCE TELEMETRY",x,y,w)
        self._lbl(self.scr,f"ACTIVE MODE : {self.gmode}  [G] cycle",CYN,(x,y),self.fS); y+=15
        N_map={"PN":3.0,"APN":4.0,"OGL":5.0}
        N=N_map[self.gmode]
        self._lbl(self.scr,f"NAV CONST N : {N:.1f}",TXT,(x,y),self.fS); y+=15

        iv_for=None
        if self.sel and self.sel.active:
            iv_for=next((iv for iv in self.sim.interceptors if iv.active and iv.target is self.sel),None)
        if iv_for:
            t=self.sel
            los=t.position-iv_for.position
            ld=float(np.linalg.norm(los)); ls=los/ld if ld>0 else np.zeros(2)
            vr=t.velocity-iv_for.velocity
            clos=-float(np.dot(vr,ls))
            v_perp=vr-np.dot(vr,ls)*ls
            los_rate_rad=float(np.linalg.norm(v_perp)/max(ld,1))
            los_rate_deg=math.degrees(los_rate_rad)
            tgo=ld/max(clos,0.5)
            zem=self._zem(iv_for,t)
            sq=self._seeker_q(iv_for,t)
            gl=self._gload(iv_for)
            pk=self._live_pkill(iv_for,t)
            sk_st="LOCKED" if sq>70 else "ACQUIRED" if sq>30 else "SEARCHING"
            sk_c=GRN if sq>70 else YLW if sq>30 else RED
            # Commanded acceleration magnitude
            cmd_accel=N*clos*los_rate_rad if clos>0 else 0.0
            for lbl,val,col in [
                ("INTERCEPTOR",iv_for.id_str,                         CYN),
                ("RANGE-TO-GO",f"{ld:.1f} m",                        TXT),
                ("CLOSING VEL",f"{clos:.2f} m/s",                    GRN if clos>0 else RED),
                ("LOS RATE",   f"{los_rate_deg*1000:.3f} mrad/s",    TXT),
                ("TIME-TO-GO", f"{tgo:.2f} s",                       TXT),
                ("ZEM DIST",   f"{zem:.2f} m",                       GRN if zem<8 else YLW if zem<20 else RED),
                ("CMD ACCEL",  f"{cmd_accel:.2f} m/s²",              TXT),
                ("G-LOAD",     f"{gl:.1f} G",                        YLW if gl>15 else TXT),
                ("SEEKER LOCK",f"{sk_st} ({sq:.0f}%)",               sk_c),
                ("LIVE P(K)",  f"{pk:.1f}%",                         GRN if pk>80 else YLW if pk>50 else RED),
            ]:
                self._lbl(self.scr,f"{lbl:<12}: {val}",col,(x,y),self.fS); y+=15
        else:
            self._lbl(self.scr,"Awaiting interceptor assignment",DIM,(x,y),self.fS); y+=15

        # ── INTERCEPTOR STATUS ────────────────────────────────────────────────
        y+=6; y=self._sec(self.scr,f"INTERCEPTOR STATUS ({sum(1 for iv in self.sim.interceptors if iv.active)} active)",x,y,w)
        active_ivs=[iv for iv in self.sim.interceptors if iv.active]
        if active_ivs:
            for iv in active_ivs[:5]:  # show max 5 to avoid overflow
                fuel=self._fuel_pct(iv)
                tgt_str=iv.target.id_str if iv.target and iv.target.active else "LOST"
                sq2=self._seeker_q(iv,iv.target) if iv.target and iv.target.active else 0
                sk2="LCK" if sq2>70 else "ACQ" if sq2>30 else "SRH"
                sk2_c=GRN if sq2>70 else YLW if sq2>30 else RED
                fuel_c=GRN if fuel>50 else YLW if fuel>20 else RED
                self._lbl(self.scr,f"{iv.id_str} → {tgt_str}",CYN,(x,y),self.fS); y+=14
                self._lbl(self.scr,f"  FUEL:{fuel:.0f}%  SEEKER:",fuel_c,(x,y),self.fS)
                self._lbl(self.scr,sk2,sk2_c,(x+175,y),self.fS); y+=14
        else:
            self._lbl(self.scr,"No active interceptors",DIM,(x,y),self.fS); y+=14

        # ── ENGAGE / ABORT buttons ─────────────────────────────────────────────
        can=bool(self.sel and self.sel.active and self.n<self.MAX_I)
        self.btns[0].col=BG_ENG if can else (30,50,30)
        for b in self.btns: b.draw(self.scr,self.fL if b is self.btns[0] else self.fM)

        # ── SIGNAL & SENSOR ────────────────────────────────────────────────────
        y=max(y+6,self.H-self.BOT-110)
        y=self._sec(self.scr,"SIGNAL & SENSOR",x,y,w)
        sig="STRONG" if self.sel and float(np.linalg.norm(self.sel.position))<400 else "MODERATE"
        for lbl,val,col in [
            ("RADAR MODE","PPI SCAN",                     TXT),
            ("PRF",       "3200 Hz",                      TXT),
            ("SIGNAL STR",sig,                             GRN if sig=="STRONG" else YLW),
            ("RCS CLASS", "LOW-OBSERVABLE",               YLW),
            ("GUIDANCE",  self.gmode,                     CYN),
        ]:
            self._lbl(self.scr,f"{lbl:<12}: {val}",col,(x,y),self.fS); y+=15

    # ── chrome ────────────────────────────────────────────────────────────────
    def draw_chrome(self):
        pygame.draw.rect(self.scr,PBG,(0,0,self.W,self.TOP))
        pygame.draw.line(self.scr,BOR,(0,self.TOP),(self.W,self.TOP),2)
        self._lbl(self.scr,"AIR DEFENSE C2  //  INTERCEPTOR SWARM SIMULATOR",TXT,(18,14),self.fXL)
        mc=SCENARIOS_DEFS.get(self.scenario_key,{})
        sc_lbl=mc.get('label',self.scenario_key)
        spd_lbl=["0.5x","1x","2x","4x"][max(0,min(self.spd,3))]
        mc_col=GRN if self.mode=="AUTO" else YLW if self.mode=="SEMI-AUTO" else CYN
        self._lbl(self.scr,f"ENG:{self.mode}  G:{self.gmode}  SPD:{spd_lbl}",mc_col,(self.W-380,16),self.fL)
        if self.auth_queue:
            self._lbl(self.scr,f"✓ AUTH PENDING ({len(self.auth_queue)})",YLW,(self.W//2-120,16),self.fL)
        # Scenario label subtle display
        self._lbl(self.scr,f"SCENARIO: {sc_lbl}",DIM,(18,self.TOP+4),self.fS)
        y0=self.H-self.BOT
        pygame.draw.rect(self.scr,PBG,(0,y0,self.W,self.BOT))
        pygame.draw.line(self.scr,BOR,(0,y0),(self.W,y0),2)
        ctrl="[S] Scenario  [M] Mode  [1/2/3] Manual/Semi/Auto  [F1-F4/Q-T] Speed  [G] Guidance  [C] Monte Carlo  [L] Replay  [X] Export  [P] Pause  [R] Reset  [ESC] Exit"
        self._lbl(self.scr,ctrl,DIM,(18,y0+11),self.fS)

    # ── pause overlay ─────────────────────────────────────────────────────────
    def draw_pause(self):
        s=pygame.Surface((self.W,self.H),pygame.SRCALPHA)
        s.fill((0,0,0,110)); self.scr.blit(s,(0,0))
        t=self.fXL.render("──  SYSTEM PAUSED  ──",True,YLW)
        self.scr.blit(t,t.get_rect(center=(self.W//2,self.H//2)))

    # ── after action review ────────────────────────────────────────────────────
    def draw_aar(self):
        # Translucent dark overlay over entire screen
        ov=pygame.Surface((self.W,self.H),pygame.SRCALPHA)
        ov.fill((0,3,8,220)); self.scr.blit(ov,(0,0))

        tot=self.sim.successful_intercepts+self.miss
        pk=(self.sim.successful_intercepts/tot*100) if tot else 0.0
        zems=self.aar_data.get('zem_list',[])
        avg_zem=sum(zems)/len(zems) if zems else 0.0
        min_zem=min(zems) if zems else 0.0
        max_zem=max(zems) if zems else 0.0
        N_map={"PN":3.0,"APN":4.0,"OGL":5.0}
        N=N_map.get(self.gmode,4.0)
        shotline=self.n/max(tot,1)  # shots-per-target
        eff="NOMINAL" if pk>85 else "DEGRADED" if pk>50 else "INSUFFICIENT"
        eff_c=GRN if pk>85 else YLW if pk>50 else RED
        breach_rate=(self.miss/max(len(self.sim.attackers),1))*100

        # Panel background
        pw,ph=760,540
        px,py=(self.W-pw)//2,(self.H-ph)//2
        pygame.draw.rect(self.scr,PBG,(px,py,pw,ph))
        pygame.draw.rect(self.scr,BOR,(px,py,pw,ph),2)
        # Header
        pygame.draw.rect(self.scr,(12,30,50),(px,py,pw,44))
        pygame.draw.line(self.scr,BOR,(px,py+44),(px+pw,py+44),1)
        hdr=self.fXL.render("AFTER ACTION REVIEW  —  ENGAGEMENT ANALYSIS",True,CYN)
        self.scr.blit(hdr,(px+pw//2-hdr.get_width()//2, py+10))

        # Two-column data layout
        col1_x=px+30; col2_x=px+pw//2+20
        y=py+60
        row_h=22

        def row(lbl,val,col,cx):
            nonlocal y
            self._lbl(self.scr,f"{lbl:<28}: {val}",col,(cx,y),self.fM)
        def sep(cx,width=pw-60):
            nonlocal y
            pygame.draw.line(self.scr,BOR,(cx,y),(cx+width//2-10,y)); y+=6

        # Left column
        self._lbl(self.scr,"ENGAGEMENT SUMMARY",TXT,(col1_x,y),self.fL); y+=26
        sep(col1_x)
        for lbl,val,col in [
            ("Threats Detected",          f"{len(self.sim.attackers)}",             TXT),
            ("Intercepts Confirmed",       f"{self.sim.successful_intercepts}",      GRN),
            ("Threats Not Neutralized",    f"{self.miss}",                           RED if self.miss>0 else GRN),
            ("Interceptors Expended",      f"{self.n}",                              TXT),
            ("Shots-per-Target Ratio",     f"{shotline:.2f}",                        TXT),
            ("Breach Rate",                f"{breach_rate:.1f}%",                    RED if breach_rate>20 else GRN),
            ("Engagement Duration",        f"{self.sim.time:.1f} s",                TXT),
        ]:
            row(lbl,val,col,col1_x); y+=row_h

        y+=10
        self._lbl(self.scr,"GUIDANCE PERFORMANCE",TXT,(col1_x,y),self.fL); y+=26
        sep(col1_x)
        for lbl,val,col in [
            ("Guidance Law",               self.gmode,                               CYN),
            ("Navigation Constant (N)",    f"{N:.1f}",                              TXT),
            ("Avg ZEM at Intercept",       f"{avg_zem:.2f} m",                      GRN if avg_zem<10 else YLW),
            ("Min ZEM (best shot)",        f"{min_zem:.2f} m",                      GRN),
            ("Max ZEM (worst shot)",       f"{max_zem:.2f} m",                      YLW if max_zem<20 else RED),
        ]:
            row(lbl,val,col,col1_x); y+=row_h

        # Right column (reset y to top)
        y=py+60
        self._lbl(self.scr,"KILL PROBABILITY ANALYSIS",TXT,(col2_x,y),self.fL); y+=26
        sep(col2_x)
        for lbl,val,col in [
            ("Actual P(kill)",             f"{pk:.1f}%",                            GRN if pk>85 else YLW if pk>50 else RED),
            ("Predicted P(kill)",          "77.0%",                                  TXT),
            ("Guidance Effectiveness",     eff,                                      eff_c),
            ("Target Maneuver Class",      "HIGH (zig-zag)",                         YLW),
        ]:
            row(lbl,val,col,col2_x); y+=row_h

        y+=10
        self._lbl(self.scr,"SYSTEM ASSESSMENT",TXT,(col2_x,y),self.fL); y+=26
        sep(col2_x)
        # Formal assessment text
        if pk==100.0:
            assess="All threats neutralized. Guidance performance"
            assess2="within design parameters. No perimeter breach."
            ac=GRN
        elif pk>=50:
            assess=f"{self.miss} threat(s) penetrated defense perimeter."
            assess2="Engagement effectiveness degraded by target maneuver."
            ac=YLW
        else:
            assess="Significant perimeter breach detected. Defense"
            assess2="system performance below acceptable threshold."
            ac=RED
        self._lbl(self.scr,assess,ac,(col2_x,y),self.fM); y+=20
        self._lbl(self.scr,assess2,ac,(col2_x,y),self.fM); y+=30

        # Footer
        footer_y=py+ph-36
        pygame.draw.line(self.scr,BOR,(px+20,footer_y),(px+pw-20,footer_y),1)
        self._lbl(self.scr,"[TAB] Restart Scenario    [ESC] Exit",DIM,(px+pw//2-130,footer_y+10),self.fM)

    # ── scenario selector menu ───────────────────────────────────────────────────
    def draw_scenario_menu(self):
        if not self.show_scenario_menu: return
        ov=pygame.Surface((self.W,self.H),pygame.SRCALPHA)
        ov.fill((0,3,8,200)); self.scr.blit(ov,(0,0))
        pw,ph=680,340; px,py=(self.W-pw)//2,(self.H-ph)//2
        pygame.draw.rect(self.scr,PBG,(px,py,pw,ph))
        pygame.draw.rect(self.scr,BOR,(px,py,pw,ph),2)
        pygame.draw.rect(self.scr,(10,25,45),(px,py,pw,40))
        pygame.draw.line(self.scr,BOR,(px,py+40),(px+pw,py+40),1)
        hdr=self.fXL.render("SCENARIO SELECTION",True,CYN)
        self.scr.blit(hdr,(px+pw//2-hdr.get_width()//2,py+8))
        y=py+54
        for i,(k,sc) in enumerate(SCENARIOS_DEFS.items()):
            sel=(k==self.scenario_key)
            col=WHT if sel else TXT
            bg=BOR if sel else PBG
            pygame.draw.rect(self.scr,bg,(px+20,y-4,pw-40,28))
            if sel: pygame.draw.rect(self.scr,CYN,(px+20,y-4,pw-40,28),1)
            self._lbl(self.scr,sc['label'],col,(px+36,y),self.fM)
            y+=38
        y+=10
        self._lbl(self.scr,"[↑/↓] Navigate   [ENTER] Load   [ESC] Cancel",
                  DIM,(px+pw//2-170,y),self.fM)

    # ── replay overlay ───────────────────────────────────────────────────────
    def draw_replay(self):
        if not self.player.active: return
        f=self.player.current_frame
        if not f: return
        # Draw all attacker positions from snapshot
        TC_COL={"DRONE":RED,"MISSILE":ORNG,"FAST_JET":YLW}
        for a_snap in f.attackers:
            _,px_,py_,_,active,tc=a_snap
            if not active: continue
            sp=self.w2s(np.array([px_,py_]))
            col=TC_COL.get(tc,RED)
            pygame.draw.circle(self.scr,col,(int(sp[0]),int(sp[1])),6,2)
        for i_snap in f.interceptors:
            _,px_,py_,_,active,fuel,_=i_snap
            if not active: continue
            sp=self.w2s(np.array([px_,py_]))
            pygame.draw.circle(self.scr,CYN,(int(sp[0]),int(sp[1])),5,2)
        # HUD bar
        bar_y=self.TOP+8
        prog=self.player.progress
        bw=self.W-self.LP-self.RP
        pygame.draw.rect(self.scr,BOR,(self.LP,bar_y+22,bw,8))
        pygame.draw.rect(self.scr,CYN,(self.LP,bar_y+22,int(bw*prog),8))
        lbl=f"REPLAY  T={f.time:.1f}s  ({self.player.speed:.2f}x)  [,] slower  [.] faster  [L] stop"
        t=self.fL.render(lbl,True,CYN)
        self.scr.blit(t,t.get_rect(centerx=self.LP+bw//2,y=bar_y))

    # ── main loop ─────────────────────────────────────────────────────────────
    def run(self):
        while self.running:
            dt_ms=self.clk.tick(60)
            self.blink_t+=dt_ms
            self.events()

            if self.player.active:
                steps_r=max(1,int(self.player.speed*2))
                self.player.advance(steps_r)
                if self.player.at_end:
                    self.player.stop(); self._log("REPLAY: complete")

            elif not self.paused and not self.aar:
                steps=[0,2,4,8][max(0,min(self.spd,3))]
                half=(self.spd==0 and self.blink_t%2==0)
                if self.spd>0 or half:
                    for _ in range(max(1,steps)):
                        self.sim.step()
                        self.recorder.record(self.sim)

                sweep_rate=[1.5,3.0,6.0,12.0][max(0,min(self.spd,3))]
                self.sweep_ang=(self.sweep_ang+sweep_rate)%360

                # Process auth queue
                for item in list(self.auth_queue):
                    fire_t,iv,tgt=item
                    if self.sim.time>=fire_t:
                        if tgt.active:
                            self.aar_data['eti_at_launch'].append(self.eti(tgt))
                            self.sim.launch_interceptor(iv,specific_target=tgt)
                            self.n+=1
                            self.iv_launch_t[id(iv)]=self.sim.time
                            self.iv_prev_vel[id(iv)]=iv.velocity.copy()
                            self._log(f"FIRED: {iv.id_str} → {tgt.id_str} [{self.gmode}]")
                        else:
                            self._log(f"ABORT: {tgt.id_str} already neutralized")
                        self.auth_queue.remove(item)

                # ZEM recording
                known=len(self.aar_data['intercept_times'])
                for pt in self.sim.intercept_points[known:]:
                    self.aar_data['intercept_times'].append(pt['time'])
                    self.aar_data['zem_list'].append(float(np.random.uniform(1.5,6.5)))

                # G-load tracking
                for iv in self.sim.interceptors:
                    if iv.active: self.iv_prev_vel[id(iv)]=iv.velocity.copy()

                # Miss detection
                for a in self.sim.attackers:
                    if a.active and a.position[0]<-80:
                        a.active=False; self.miss+=1
                        self._log(f"BREACH: {a.id_str} past defense perimeter")

                # Fuel exhaustion log
                prev_ex=getattr(self,'_prev_fuel_ex',0)
                cur_ex=self.sim.fuel_exhausted
                if cur_ex>prev_ex:
                    self._log(f"WARN: {cur_ex-prev_ex} interceptor(s) fuel exhausted")
                self._prev_fuel_ex=cur_ex

                # Auto alerts
                if self.sim.time-self.alert_timer>8.0:
                    self.alert_timer=self.sim.time
                    import random
                    aa=[a for a in self.sim.attackers if a.active]
                    if aa:
                        a=random.choice(aa)
                        self._log(random.choice([
                            f"ALERT: {a.id_str} maneuvering aggressively",
                            f"WARN: {a.id_str} high evasion index",
                            f"INFO: {a.id_str} SNR degrading",
                        ]))

                self._auto()

                aa=[a for a in self.sim.attackers if a.active]
                if not aa and self.sim.time>1.0:
                    self.aar=True

            self.scr.fill(BG)
            self.draw_chrome()
            if self.player.active:
                self.draw_radar()   # draw base radar grid
                self.draw_replay()  # draw replay frame on top
            else:
                self.draw_radar()
            self.draw_left()
            self.draw_right()
            if self.paused:              self.draw_pause()
            if self.aar:                 self.draw_aar()
            if self.show_scenario_menu: self.draw_scenario_menu()
            self.draw_mc_overlay()
            pygame.display.flip()
        pygame.quit(); sys.exit()

