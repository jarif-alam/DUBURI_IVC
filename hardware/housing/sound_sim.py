"""How the finished mug sounds under water with a 25 W, 4 ohm exciter in it.

amp volts -> exciter -> housing shaking in water -> echoes of a 25 x 25 x 8 m pool
-> CCTV microphone -> the firmware's own receiver code. A simulation, not a
measurement: put your own exciter's numbers in RE ... MMAG and run it again.

    pip install scikit-fem scipy matplotlib        # also needs cc and ffmpeg
    python3 sound_sim.py                           # all steps, about 4 min on 4 cores
    python3 sound_sim.py check                     # or one of: check sweep vary listen range draw

Writes to sound/: mp3 files to listen to, sound_level.png, waves.gif, results.txt
"""
import os; os.environ.setdefault('OMP_NUM_THREADS','1'); os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
import ctypes as ct, subprocess, sys, tempfile, time
from multiprocessing import Pool
import numpy as np, scipy.signal as sg, scipy.sparse as sp, scipy.sparse.linalg as sl
from skfem import *
from skfem.helpers import grad, dot
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,os.path.join(HERE,'../../sim')); sys.dont_write_bytecode=True
import pool_sim as ps, arena_sim as A
TMP=os.path.join(tempfile.gettempdir(),'duburi_sound'); OUT=os.path.join(HERE,'sound'); os.makedirs(TMP,exist_ok=True); os.makedirs(OUT,exist_ok=True)

# ---------------------------------------------------------------- housing in water
RHO,C=998.,1480.
NOM=dict(E=2.0e9,eta=.03,rho=1270.,thread=1.0,foot_g=1.61,foot_E=2.5e9,rub_E=8e6,rub_eta=.3,scale=1.,dom=None)
RL=[0,.0115,.0135,.017,.029,.033,.0345,.0384,.0396,.0435,.045,.0455,.0535]
ZB=[-.00676,-.00176,-.00076,0,.0012,.004,.006,.010,.012,.016,.0555,.0592,.0612,.0672]
def seg(pts,h):
    out=[pts[0]]
    for a,b,hh in zip(pts[:-1],pts[1:],h):
        n=max(1,int(np.ceil((b-a)/hh-1e-9))); out+=list(a+(b-a)*np.arange(1,n+1)/n)
    return np.array(out)
def model(f,P):
    s=P['scale']; D=P['dom'] or (.75 if f<2600 else .40)
    far=min(.02,C/f/7)*s
    r=seg(RL+[.075,D],[.004*s]*12+[.006*s,far])
    z=seg([-D+.03,-.03]+ZB+[.09,D+.03],[far,.006*s,.0026*s]+[.002*s]*8+[.005*s,.0019*s,.0011*s,.002*s,.006*s,far])
    m=MeshQuad.init_tensor(r,z); R,Z=m.p[:,m.t].mean(axis=1)
    box=lambda a,b,c,d:(R>a)&(R<b)&(Z>c)&(Z<d)
    T=dict(wall=box(.033,.045,.0012,.0612),face=box(0,.045,.0612,.0672),foot=box(0,.017,.0592,.0612),bead=box(.0384,.0396,0,.0012),
           rub=box(.0345,.0435,-.00176,0),lid=box(0,.0535,-.00676,-.00076)&~box(.0345,.0435,-.00176,0)|box(.0455,.0535,-.00076,.016),
           thr=box(.045,.0455,.004,.006)|box(.045,.0455,.010,.012))
    sol=np.any(list(T.values()),axis=0)
    air=(box(0,.033,-.00076,.0612)|box(.033,.0384,-.00076,.0012))&~sol
    return m,sol,~(sol|air),T,D
def solve(f,field=False,**kw):
    """Push the coil ring with 1 N at frequency f; returns its speed and the sound in all directions."""
    P=dict(NOM,**kw); w=2*np.pi*f; k=w/C
    m,sol,wat,T,D=model(f,P); si,wi=np.where(sol)[0],np.where(wat)[0]
    E=np.full(m.nelements,P['E']*(1+1j*P['eta'])); rh=np.full(m.nelements,P['rho']); nu=np.full(m.nelements,.38)
    E[T['foot']]=P['foot_E']*(1+.03j); rh[T['foot']]=P['foot_g']*1e-3/(np.pi*.017**2*.002)
    E[T['rub']]=P['rub_E']*(1+1j*P['rub_eta']); rh[T['rub']]=1150; nu[T['rub']]=.48
    E[T['thr']]*=P['thread']
    bu=Basis(m,ElementVector(ElementQuad2()),elements=si); bp=Basis(m,ElementQuad2(),elements=wi)
    q=bu.dx.shape[1]; el=lambda a:np.repeat(a[si][:,None],q,1)
    @BilinearForm(dtype=complex)
    def K(u,v,w_):
        r=w_.x[0]+1e-12; G,H=grad(u),grad(v); la=w_.E*w_.nu/((1+w_.nu)*(1-2*w_.nu)); mu=w_.E/(2*(1+w_.nu))
        a=[G[0,0],G[1,1],u[0]/r]; b=[H[0,0],H[1,1],v[0]/r]
        return (la*sum(a)*sum(b)+2*mu*sum(x*y for x,y in zip(a,b))+mu*(G[0,1]+G[1,0])*(H[0,1]+H[1,0])-w**2*w_.rho*dot(u,v))*r*2*np.pi
    A=K.assemble(bu,E=el(E),rho=el(rh),nu=el(nu))
    @BilinearForm(dtype=complex)
    def Kp(p,s,w_): return (dot(grad(p),grad(s))-k*k*p*s)*w_.x[0]*2*np.pi
    X=m.p[:,m.facets].mean(axis=1); e=1e-9
    out=np.where((abs(X[0]-D)<e)|(abs(X[1]+D-.03)<e)|(abs(X[1]-D-.03)<e))[0]; fo=FacetBasis(m,ElementQuad2(),facets=out)
    @BilinearForm(dtype=complex)
    def Ab(p,s,w_):
        d=np.sqrt(w_.x[0]**2+(w_.x[1]-.03)**2); return (1j*k+1/d)*(w_.x[0]*w_.n[0]+(w_.x[1]-.03)*w_.n[1])/d*p*s*w_.x[0]*2*np.pi
    B=Kp.assemble(bp)+Ab.assemble(fo)
    f2t=m.f2t; ok=f2t[1]>=0; a0,a1=f2t
    wet=np.where(ok&((sol[a0]&wat[a1])|(wat[a0]&sol[a1])))[0]
    fu=FacetBasis(m,ElementVector(ElementQuad2()),facets=wet); fp=FacetBasis(m,ElementQuad2(),facets=wet,quadrature=fu.quadrature)
    sg=np.repeat(np.where(sol[a0[wet]],1.,-1.)[:,None],fu.dx.shape[1],1)
    @BilinearForm
    def Cc(p,v,w_): return p*(v[0]*w_.n[0]+v[1]*w_.n[1])*w_.s*w_.x[0]*2*np.pi
    CC=Cc.assemble(fp,fu,s=sg)
    ring=np.where((abs(X[1]-.0592)<e)&(X[0]>.0115)&(X[0]<.0135))[0]; fb=FacetBasis(m,ElementVector(ElementQuad2()),facets=ring)
    @LinearForm
    def L(v,w_): return v[1]*w_.x[0]*2*np.pi/(np.pi*(.0135**2-.0115**2))
    b=L.assemble(fb); nU,nP=A.shape[0],B.shape[0]
    M=sp.bmat([[A,CC],[RHO*w*w*CC.T,B]]).tocsc(); rhs=np.r_[b,np.zeros(nP)].astype(complex)
    comp=np.zeros(nU,bool); comp[np.unique(np.r_[bu.nodal_dofs[1],bu.facet_dofs[1],bu.interior_dofs[1]])]=1
    fix=np.where((abs(bu.doflocs[0])<1e-12)&~comp)[0]
    act=np.setdiff1d(np.r_[np.unique(bu.element_dofs),nU+np.unique(bp.element_dofs)],fix)
    x=np.zeros(nU+nP,complex); x[act]=sl.spsolve(M[act][:,act],rhs[act]); U,Q=x[:nU],x[nU:]
    vco=1j*w*(b@U)                                     # mean velocity of the coil ring, per N
    ui,pi=np.asarray(fu.interpolate(U)),np.asarray(fp.interpolate(Q)); n=np.asarray(fu.normals)*sg; g=np.asarray(fu.global_coordinates())
    un=ui[0]*n[0]+ui[1]*n[1]; dS=g[0]*2*np.pi*fu.dx
    W=.5*np.real(pi*np.conj(1j*w*un)*dS)
    # far field from the wet surface (Helmholtz integral), as pressure x distance at angle th from the face axis
    th=np.radians(np.arange(0,181,5)); ph=(np.arange(48)+.5)*2*np.pi/48
    far=np.zeros(len(th),complex)
    for i,t in enumerate(th):
        st,ct=np.sin(t),np.cos(t)
        ex=np.exp(1j*k*(g[0][...,None]*np.cos(ph)*st+(g[1]-.0672)[...,None]*ct))
        ndot=n[0][...,None]*np.cos(ph)*st+n[1][...,None]*ct
        far[i]=((pi[...,None]*1j*k*ndot-RHO*w*w*un[...,None])*ex).mean(-1).__mul__(dS).sum()/(4*np.pi)
    res=dict(f=f,Y=vco,far=far,W=W.sum(),Wo=None,th=np.degrees(th))
    po=np.asarray(fo.interpolate(Q)); og=np.asarray(fo.global_coordinates()); on=np.asarray(fo.normals); d=np.hypot(og[0],og[1]-.03)
    Wf=(np.abs(far)**2/(2*RHO*C)*2*np.pi*np.sin(th))
    res['Wo']=np.trapezoid(Wf,th)
    vol=lambda s:(np.pi*(m.p[0,m.t[2]]**2-m.p[0,m.t[0]]**2)*(m.p[1,m.t[2]]-m.p[1,m.t[0]]))[s]
    res['mass'],res['pushed']=(vol(sol)*rh[sol]).sum(),RHO*vol(~wat).sum()          # kg of housing, kg of water it pushes away
    face=(abs(g[1]-.0672)<e).all(1); side=(abs(g[0]-.045)<e).all(1)&(g[1]>.017).all(1); lidf=(abs(g[1]+.00676)<e).all(1)
    rms=lambda s:np.sqrt((abs(w*un[s])**2*dS[s]).sum()/dS[s].sum())
    res['v']=(rms(face),rms(side),rms(lidf))
    if field: res.update(m=m,U=U,Q=Q,sol=sol,wat=wat,T=T,bu=bu,bp=bp,wi=wi,si=si)
    return res

# ---------------------------------------------------------------- exciter
# Dayton DAEX25FHE-4, the closest exciter with a published data sheet (25 W, 4 ohm, 25 mm coil)
RE,LE,BL,FS,MMS,MMAG=4.3,1.0e-4,3.63,224.,1.61e-3,.105
def force(f,Y,bl=BL):
    """Force on the foot (N) and current (A) per volt."""
    w=2*np.pi*np.asarray(f); Zs=(MMS*(2*np.pi*FS)**2)/(1j*w)+.5; Yr=Y+1/(1j*w*MMAG)
    I=1/(RE+1j*w*LE+bl**2*Yr/(1+Zs*Yr)); return bl*I/(1+Zs*Yr),I

# ---------------------------------------------------------------- modem, pool and microphone
FA=ps.FA
SO=os.path.join(TMP,'libam.so'); FW=os.path.join(HERE,'../../firmware/DuburiModem/')
if not os.path.exists(SO): subprocess.run(['cc','-O2','-std=c99','-DAM_SIM','-shared','-fPIC','-o',SO,FW+'am_core.c',FW+'am_text.c','-lm'],check=True)
L=ct.CDLL(SO); L.am_mode_tone_hz.restype=ct.c_float; L.am_mode_tone_hz.argtypes=[ct.c_int,ct.c_int]
L.am_rx_init.argtypes=[ct.c_void_p,ct.c_float]; L.am_rx_set_mode.argtypes=[ct.c_void_p,ct.c_int]
L.am_rx_process.argtypes=[ct.c_void_p,ct.POINTER(ct.c_uint16),ct.c_int]; L.am_rx_pop.argtypes=[ct.c_void_p,ct.POINTER(ps.Result)]
MODE={'WATER':(0,.020),'LOW':(2,.040)}
VMAX,VRMS=11.0,np.sqrt(15*4.)                     # 12 V supply; volume set for 15 W into 4 ohm
def packets(msg,seq0=3):
    b=msg.encode(); arr=(ct.c_uint8*len(b))(*b); out=[]
    for i in range(L.am_text_npackets(len(b))):
        p=ps.Packet(); L.am_text_packet(arr,len(b),i,2,1,seq0,ct.byref(p)); out.append(p)
    return out
def volts(pk,mode,gap=.4,lead=1.0,tail=.8):
    m,slot=MODE[mode]; n=int(slot*FA); f=[np.zeros(int(lead*FA))]
    for p in pk:
        t=(ct.c_uint8*64)(); L.am_tx_build(ct.byref(p),t)
        f+=[np.full(n,ps.ledc_real_freq(L.am_mode_tone_hz(m,x))) for x in t]+[np.zeros(int(gap*FA))]
    f=np.concatenate(f+[np.zeros(int(tail*FA))]); s=np.where(f>0,(np.sin(np.cumsum(2*np.pi*f/FA))>=0)*1.,0.)
    b,a=sg.bilinear([1.],[1/(2*np.pi*15e3),1.],FA); s=sg.lfilter(b,a,s)          # R1/C1
    b,a=sg.bilinear([1/(2*np.pi*50),0],[1/(2*np.pi*50),1],FA); s=sg.lfilter(b,a,s) # C2
    return np.clip(s*VRMS*np.sqrt(2)/(2/np.pi),-VMAX,VMAX)
def housing(i=None):
    """Pa at 1 m per volt, for angles th from the face: function of frequency (complex, delay removed)."""
    if i is None: d=np.load(TMP+'/sweep.npz'); f,Y,far=d['f'],d['Y'],d['far']; F,_=force(f,Y)
    else: d=np.load(TMP+'/varied.npz'); f,Y,far=d['f'],d['Y'][i],d['far'][i]; F,_=force(f,Y,d['BL'][i])
    G=far*F[:,None]
    def H(fq,k): 
        a=np.interp(fq,f,G[:,k].real)+1j*np.interp(fq,f,G[:,k].imag)
        return a*np.clip(np.minimum((fq-100)/200,(24000-fq)/4000),0,1) if i is None else a*np.where(fq<f[0],np.clip((fq-700)/800,0,1),np.where(fq>f[-1],np.clip(1-(fq-f[-1])/4000,0,1),1))
    return H
KTH=np.arange(1,37,4)                              # 9 directions: 5, 25, ... 165 degrees
def pool_dir(src,rcv,axis,dims=A.DIMS,rw=A.R_WALL,rb=A.R_FLOOR,rs=A.R_SURF,tmax=.35):
    """Image-method echoes, sorted by the direction in which each one left the mug."""
    Lx,W,D=dims; rm=tmax*ps.C_SOUND; n=[int(rm/(2*q))+2 for q in dims]; ir=np.zeros((len(KTH),int(tmax*FA)+2))
    mx=np.arange(-n[0],n[0]+1)[:,None,None]; my=np.arange(-n[1],n[1]+1)[None,:,None]; mz=np.arange(-n[2],n[2]+1)[None,None,:]
    for px in(0,1):
        for py in(0,1):
            for pz in(0,1):
                dx=rcv[0]-((1-2*px)*src[0]+2*mx*Lx); dy=rcv[1]-((1-2*py)*src[1]+2*my*W); dz=rcv[2]-((1-2*pz)*src[2]+2*mz*D)
                d=np.sqrt(dx**2+dy**2+dz**2); c=((1-2*px)*axis[0]*dx+(1-2*py)*axis[1]*dy+(1-2*pz)*axis[2]*dz)/d
                a=rw**(abs(mx-px)+abs(mx)+abs(my-py)+abs(my))*rs**abs(mz)*rb**abs(mz-pz)/np.maximum(d,.5)
                a=np.broadcast_to(a,d.shape); ok=d<rm; k=np.clip((np.degrees(np.arccos(np.clip(c[ok],-1,1)))//20).astype(int),0,8)
                np.add.at(ir,(k,np.round(d[ok]/ps.C_SOUND*FA).astype(int)),a[ok])
    return ir
def through(v,H,ir):
    n=len(v); N=int(2**np.ceil(np.log2(n+ir.shape[1]))); fq=np.fft.rfftfreq(N,1/FA); V=np.fft.rfft(v,N)
    T=sum(np.fft.rfft(ir[j],N)*H(fq,k) for j,k in enumerate(KTH) if ir[j].any()); return np.fft.irfft(V*T,N)[:n]*1e6   # uPa
def free(v,H,k=0): N=2**21 if len(v)<2**21 else 2**22; fq=np.fft.rfftfreq(N,1/FA); return np.fft.irfft(np.fft.rfft(v,N)*H(fq,k),N)[:len(v)]*1e6
def hp1(x,fc): b,a=sg.bilinear([1/(2*np.pi*fc),0],[1/(2*np.pi*fc),1],FA); return sg.lfilter(b,a,x)
def lp1(x,fc): b,a=sg.bilinear([1.],[1/(2*np.pi*fc),1.],FA); return sg.lfilter(b,a,x)
def mic(p,rng,fc,act,gain=200,self_db=90.):
    """VB-SP06 (unknown roll-off fc, own noise, AGC) -> 22 nF -> LM386 -> ESP32 ADC, as in sim/low_band_sim.py."""
    v=p*1e-10; v=sg.sosfilt(sg.butter(2,fc,'low',fs=FA,output='sos'),v)
    w=rng.standard_normal(len(v)); v=v+w*10**(self_db/20)*1e-10/np.sqrt(ps.band_power(w)); v=hp1(v,80)
    v=np.clip(v*min(1000.,.3/max(np.sqrt(np.mean(v[act]**2)),1e-12)),-3,3); v=hp1(v,720)
    v=np.clip(v*min(1.,1.7/max(np.percentile(abs(v[act]),99.9)*gain,1e-9))*gain,-1.9,1.9); v=lp1(hp1(v,20),10300)/4.67
    return ps.adc(v/.00075,50600.,rng,offset=1.32/.00075)
def receive(x,mode):
    """The firmware's own receiver: text, link quality per packet, raw packets."""
    b=(ct.c_uint8*L.am_rx_sizeof())(); L.am_rx_init(b,ct.c_float(50600*1.0002)); m=MODE[mode][0]
    if m: L.am_rx_set_mode(b,m)
    r=ps.Result(); t=''; q=[]; raw=[]
    for i in range(0,len(x),5060):
        c=x[i:i+5060]; L.am_rx_process(b,(ct.c_uint16*len(c))(*c.tolist()),len(c))
        while L.am_rx_pop(b,ct.byref(r)): t+=chr(r.pkt.cmd)+(chr(r.pkt.arg) if r.pkt.arg else ''); q.append(round(r.q_db,1)); raw.append(r.pkt.tup())
    return t,q,raw
def noise(n,nl,thr,rng): z=ps.pool_noise(n,rng,thrusters=thr,whine_hz=None,clicks=True,pinger_hz=None); return z*10**(nl/20)/np.sqrt(ps.band_power(z))
def unit(rng): a=rng.standard_normal(3); return a/np.linalg.norm(a)

# ---------------------------------------------------------------- steps
def say(*a):
    print(*a,flush=True); open(os.path.join(OUT,'results.txt'),'a').write(' '.join(map(str,a))+'\n')
def pmap(fn,jobs,c=1):
    with Pool(4) as p: return p.map(fn,jobs,chunksize=c)
def _k(a): return solve(a[0],**a[1])

def check():
    """Known answers: energy in = energy out, a stiff body against theory, a finer mesh, more water."""
    st=dict(E=2e14,foot_E=2e14,rub_E=2e14,eta=0,rub_eta=0,dom=1.5); F=(1500.,3000.,5000.,8750.)
    R=pmap(_k,[(300.,st)]+[(f,k) for f in F for k in (dict(scale=.6),dict(scale=.4),dict(scale=.6,dom=1.0))]); r=R[0]
    k=2*np.pi*300/C; whole=1/(2*np.pi*300*abs(r['Y'])); water=whole-r['mass']; th=k/(4*np.pi)*(r['pushed']+water)/whole
    say(f"stiff body at 300 Hz: {abs(r['far'][0]):.4f} Pa m per N, theory {th:.4f}"); assert abs(abs(r['far'][0])/th-1)<.05
    dB=lambda a,b:20*np.log10(abs(a['far'][0]/b['far'][0]))
    for i,f in enumerate(F):
        a,b,c=R[1+3*i:4+3*i]; say(f"{f:6.0f} Hz: power into the water / power far away {a['W']/a['Wo']:.3f}, finer mesh {dB(b,a):+.1f} dB, more water {dB(c,a):+.1f} dB"); assert abs(a['W']/a['Wo']-1)<.03

def sweep():
    F=np.r_[np.arange(200,1000,50.),np.arange(1000,10000,100.),np.arange(10000,20001,250.)]; R=pmap(_k,[(f,dict(scale=.6)) for f in F])
    np.savez(TMP+'/sweep.npz',f=F,Y=[r['Y'] for r in R],far=[r['far'] for r in R])

def vary(N=16):
    """What is not known (plastic stiffness and damping, foot mass, thread grip, rubber, motor strength), varied at random."""
    F=np.unique(np.r_[1500+125*np.arange(24),3000+250*np.arange(24)]).astype(float); rng=np.random.default_rng(5)
    u=[(rng.permutation(N)+rng.random(N))/N for _ in range(6)]; geo=lambda x,a,b:a*(b/a)**x
    V=[dict(E=1.6e9+.9e9*u[0][i],eta=geo(u[1][i],.015,.05),foot_g=geo(u[2][i],1.6,8),thread=geo(u[3][i],.02,1),rub_E=geo(u[4][i],4e6,2e7)) for i in range(N)]
    R=pmap(_k,[(f,v) for v in V for f in F],2)
    np.savez(TMP+'/varied.npz',f=F,BL=2.9+1.4*u[5],Y=np.array([r['Y'] for r in R]).reshape(N,-1),far=np.array([r['far'] for r in R]).reshape(N,len(F),-1))

def _listen(mode):
    rng=np.random.default_rng(1); H=housing(); pk=packets('HELLO'); v=volts(pk,mode); n0=int(FA); out=[]
    act=slice(n0,n0+int((len(pk)*(64*MODE[mode][1]+.4)-.4)*FA)); lev=lambda p:20*np.log10(np.sqrt(np.mean(p[act]**2)))
    def save(n,x):
        y=sg.resample_poly(x,6,25); y=y/np.percentile(abs(y),99.95)*.8; w=(np.clip(y,-1,1)*32767).astype('<i2').tobytes()
        subprocess.run(['ffmpeg','-y','-loglevel','error','-f','s16le','-ar','48000','-ac','1','-i','-','-b:a','128k',os.path.join(OUT,f'{mode}_{n}.mp3')],input=w,check=True)
        q=subprocess.run(['ffmpeg','-loglevel','error','-i',os.path.join(OUT,f'{mode}_{n}.mp3'),'-f','s16le','-ar','50610','-ac','1','-'],capture_output=True,check=True).stdout
        out.append(f"  {mode}_{n}.mp3, played straight into the receiver code: {receive((np.frombuffer(q,'<i2')/32768*1500+1800).astype(int),mode)[0]!r}")
    p1=free(v,H); src,rcv=np.array([7.,12,2.5]),np.array([17.,13.,2.5]); p=through(v,H,pool_dir(src,rcv,(rcv-src)/np.linalg.norm(rcv-src)))
    out.append(f'{mode}: {lev(p1):.0f} dB re 1 uPa at 1 m in front, {lev(p):.0f} dB at 10 m in the pool, echoes and gaps included')
    save('1_from_amp',v); save('2_water_1m',p1)
    for nm,nl,thr in(('3_pool_10m',90,False),('4_pool_10m_thrusters',118,True)):
        x=p+noise(len(p),nl,thr,rng); save(nm,x); out+=[f"  {nm}, CCTV mic that fades above {fc} Hz: {receive(mic(x,rng,fc,act),mode)[0]!r}" for fc in(1500,2500,4000)]
    return '\n'.join(out)
def listen(): [say(s) for s in pmap(_listen,['WATER','LOW'])]

DBS=(0,-10,-20,-30)
def _range(a):
    mode,d,i=a; rng=np.random.default_rng(1000*d+i+(7 if mode=='LOW' else 0)); pos=A.positions(rng,d)
    pk=ps.Packet(2,1,int(rng.integers(16)),2,int(rng.integers(32,127)),int(rng.integers(32,127))); v=volts([pk],mode)
    p=through(v,housing(i),pool_dir(*pos,unit(rng))); act=slice(FA,int((1+64*MODE[mode][1])*FA)); r={}
    for nm,nl,thr,fc in(('quiet pool',90,False,1500),('thrusters on',118,True,2500)):
        n=noise(len(p),nl,thr,rng)
        for db in DBS: r[nm,db]=pk.tup() in receive(mic(p*10**(db/20)+n,rng,fc,act),mode)[2]
    return r
def range_():
    """One packet, sent once, 16 different housings at random places pointing anywhere."""
    J=[(m,d,i) for d in(5,15,30) for m in('WATER','LOW') for i in range(16)]; R=pmap(_range,J)
    say('packets read out of 16, at 15 W / 1.5 W / 0.15 W / 0.015 W')
    for m in('WATER','LOW'):
        for d in(5,15,30):
            q=[r for j,r in zip(J,R) if j[:2]==(m,d)]; say(f'  {m:5s} {d:2d} m  '+'   '.join(f"{nm}: "+' / '.join(str(sum(x[nm,db] for x in q)) for db in DBS) for nm in('quiet pool','thrusters on')))

# ---------------------------------------------------------------- pictures
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt; from matplotlib.collections import PolyCollection; from matplotlib.colors import LinearSegmentedColormap; from matplotlib.patches import Rectangle
INK,INK2,GRID='#191919','#666666','#e6e6e6'; plt.rcParams.update({'font.family':'DejaVu Sans','font.size':12,'text.color':INK,'axes.labelcolor':INK2,'xtick.color':INK2,'ytick.color':INK2})
def chart():
    V=np.sqrt(60.); d=np.load(TMP+'/sweep.npz'); f=d['f']; F,_=force(f,d['Y']); L=lambda k:20*np.log10(abs(d['far'][:,k]*F)*V*1e6)
    q=np.load(TMP+'/varied.npz'); G=np.array([20*np.log10(abs(q['far'][i][:,0]*force(q['f'],q['Y'][i],q['BL'][i])[0])*V*1e6) for i in range(len(q['BL']))])
    fig,ax=plt.subplots(figsize=(11,6),dpi=150); s=(f>=1000)&(f<=10000)
    ax.fill_between(q['f']/1e3,G.min(0),G.max(0),color='#257de0',alpha=.16,lw=0,label='Front, 16 varied housings (lowest to highest)')
    ax.plot(f[s]/1e3,L(0)[s],color='#257de0',lw=2,label='Front'); ax.plot(f[s]/1e3,L(18)[s],color='#f47230',lw=2,label='Side')
    ax.set(xlim=(1,10),ylim=(114,176),xlabel='Tone (kHz)',ylabel='Sound level at 1 m in water (dB re 1 µPa)'); ax.grid(color=GRID,lw=.8); ax.set_axisbelow(True)
    for z in('top','right','left','bottom'): ax.spines[z].set_visible(False)
    ax.tick_params(length=0); ax.set_xticks(range(1,11))
    for a,b,y,n in((1.5,4.375,171,'LOW mode'),(3,8.75,167,'WATER mode')): ax.plot([a,b],[y,y],color=INK2,lw=5,solid_capstyle='butt',alpha=.55); ax.text(b+.08,y,n,va='center',color=INK,fontsize=11)
    ax.legend(loc='lower left',frameon=False,ncol=3,fontsize=10.5,bbox_to_anchor=(-.01,1.0)); fig.suptitle('Simulated sound of the PETG mug under water, exciter at 15 W',x=.066,ha='left',fontsize=15,fontweight='bold',y=.985)
    fig.text(.066,.012,'Simulation, not a measurement. Exciter values: Dayton DAEX25FHE-4 (25 W, 4 ohm).',color=INK2,fontsize=9.5); fig.tight_layout(rect=(0,.03,1,1.0)); fig.savefig(os.path.join(OUT,'sound_level.png')); plt.close(fig)
    for n,m in(('LOW',q['f']<=4375),('WATER',q['f']>=3000)): g=10*np.log10((10**(G[:,m]/10)).mean(1)); say(f'{n} tones, in front at 1 m, 15 W: average {g.min():.0f} to {g.max():.0f} dB re 1 uPa over the 16 housings, weakest single tone {G[:,m].min():.0f}')
def _field(f):
    r=solve(f,field=True,scale=.42,dom=.62); F,_=force(f,r['Y']); s=F*np.sqrt(15*4.)*np.sqrt(2); m=r['m']
    nv=m.p.shape[1]; P=np.zeros(nv,complex); wv=np.unique(m.t[:,r['wi']]); P[wv]=r['Q'][r['bp'].nodal_dofs[0,wv]]*s
    U=np.zeros((2,nv),complex); sv=np.unique(m.t[:,r['si']]); U[:,sv]=r['U'][r['bu'].nodal_dofs[:,sv]]*s
    return f,m.p,m.t,r['wi'],r['si'],P,U,{k:np.where(v)[0] for k,v in r['T'].items()}
def frames(n=24):
    CM=LinearSegmentedColormap.from_list('d',['#0c4a96','#257de0','#a9cdf5','#f3f3f3','#f7b3a8','#ec4647','#981f22']); D=pmap(_field,[2000.,5000.]); fr=tempfile.mkdtemp(dir=TMP)
    for k in range(n):
        e=np.exp(2j*np.pi*k/n); fig,A=plt.subplots(1,2,figsize=(12,6.6),dpi=78)
        for ax,(f,p,t,wi,si,P,U,T),nm in zip(A,D,('LOW mode, 2 kHz','WATER mode, 5 kHz')):
            r,z=p*100; w=t[:,wi]; tri=np.vstack([w[[0,1,2]].T,w[[0,2,3]].T]); v=(P*e).real; ex=.7/abs(U).max()
            for s in(1,-1): h=ax.tripcolor(z,s*r,tri,v,cmap=CM,vmin=-220,vmax=220,shading='gouraud',rasterized=True)
            R,Z=r+(U[0]*e).real*ex,z+(U[1]*e).real*ex
            for nme,c in(('wall','#3b4a5a'),('face','#3b4a5a'),('bead','#3b4a5a'),('lid','#6b7a89'),('thr','#6b7a89'),('rub','#111'),('foot','#c9a227')):
                for s in(1,-1): ax.add_collection(PolyCollection(np.stack([Z[t[:,T[nme]]].T,s*R[t[:,T[nme]]].T],-1),facecolor=c,edgecolor=c,lw=.3))
            ax.add_patch(Rectangle((2.6,-2.5),3.1,5,fc='#b9bec4',ec='#8b9199',lw=.8)); ax.text(4.15,0,'exciter',rotation=90,ha='center',va='center',fontsize=8,color=INK)
            ax.set(xlim=(-42,50),ylim=(-46,46),aspect='equal',title=nm); ax.set_xticks([]); ax.set_yticks([]); [x.set_visible(False) for x in ax.spines.values()]
            ax.plot([28,48],[-43,-43],color=INK,lw=2); ax.text(38,-41.8,'20 cm',ha='center',fontsize=10); ax.annotate('front',(48,0),(37,0),va='center',fontsize=11,arrowprops=dict(arrowstyle='->',color=INK))
        fig.subplots_adjust(.01,.09,.99,.93,.03); fig.text(.5,.03,'Red: water pushed (higher pressure). Blue: water pulled (lower). Housing movement drawn thousands of times larger. Simulation.',ha='center',color=INK2,fontsize=10.5)
        fig.savefig(f'{fr}/{k:02d}.png'); plt.close(fig)
    subprocess.run(['ffmpeg','-y','-loglevel','error','-framerate','12','-i',fr+'/%02d.png','-filter_complex','[0]split[a][b];[a]palettegen=max_colors=96[p];[b][p]paletteuse=dither=none',os.path.join(OUT,'waves.gif')],check=True)
def draw(): chart(); frames()

if __name__=='__main__':
    S=dict(check=check,sweep=sweep,vary=vary,listen=listen,range=range_,draw=draw); todo=sys.argv[1:] or list(S)
    if not sys.argv[1:] and os.path.exists(os.path.join(OUT,'results.txt')): os.remove(os.path.join(OUT,'results.txt'))
    for s in todo: t=time.time(); S[s](); print(f'[{s}: {time.time()-t:.0f} s]',flush=True)
