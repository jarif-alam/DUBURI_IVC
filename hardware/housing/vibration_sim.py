"""How the housing shakes in water: axisymmetric elastic solid + water, one tone at a time.

The exciter is a steady 1 N push on its 34 mm foot (foot mass is a guess), the lid
is taken as bonded, the water has no walls. Good for comparing shapes, not for
real sound levels: nothing here has been measured yet.

    pip install scikit-fem
    OMP_NUM_THREADS=1 python3 vibration_sim.py        # about 30 s on 4 cores
"""
import numpy as np, scipy.sparse as sp, scipy.sparse.linalg as sl
from multiprocessing import Pool
from skfem import *
from skfem.helpers import grad, dot
RHO,C=1000.,1480.
def seg(pts,h):
    out=[pts[0]]
    for a,b,hh in zip(pts[:-1],pts[1:],h):
        n=max(1,int(np.ceil((b-a)/hh-1e-9))); out+=list(a+(b-a)*np.arange(1,n+1)/n)
    return np.array(out)
Rr=.30; ZL,ZH=-.30,.375
def model(depth=.070,mouth=False,lidrho=1270.,mfoot=.015,face=.005,E=2e9,rho=1270.,eta=.03,wall=.008,scale=1.):
    ro=.045; ri=ro-wall
    rs=[0,.017,ri-.004,ri,ro,ro+.02,Rr] if not mouth else [0,.017,ri,.038,ro,ro+.02,Rr]; r=seg(rs,[.003*scale]*4+[.004*scale,.012*scale])
    zf=depth
    zs=[ZL,-.03,-.010,.0,.020,zf-.006,zf-.002,zf,zf+face,zf+face+.02,ZH]
    z=seg(zs,[.012*scale,.004*scale,.0025*scale,.004*scale,.004*scale,.002*scale,.001*scale,.0013*scale,.004*scale,.012*scale])
    m=MeshQuad.init_tensor(r,z); c=m.p[:,m.t].mean(axis=1); R,Z=c
    lid=(Z<0)&(Z>-.010)&(R<ro); tube=(Z>0)&(Z<zf)&(R>ri)&(R<ro); fac=(Z>zf)&(Z<zf+face)&(R<ro)
    foot=(Z<zf)&(Z>zf-.002)&(R<.017)
    if mouth: tube&=~((Z<.020)&(R<.038)); lid|=(Z>0)&(Z<.017)&(R<.038)&(R>.028)
    air=(R<ro)&~lid&~tube&~foot&(Z>0)&(Z<zf) if mouth else (R<ri)&(Z>0)&(Z<zf)&~foot
    sol=lid|tube|fac|foot; wat=~(sol|air)
    return m,sol,wat,dict(lid=lid,tube=tube,face=fac,foot=foot),dict(E=E,rho=rho,eta=eta,zf=zf,face=face,ro=ro,ri=ri,lidrho=lidrho,mfoot=mfoot)
def run(a):
    name,f,kw,fixed=a; w=2*np.pi*f; k=w/C
    m,sol,wat,tag,P=model(**kw)
    si=np.where(sol)[0]; wi=np.where(wat)[0]
    eu=ElementVector(ElementQuad2()); ep=ElementQuad2()
    Ee=np.full(m.nelements,P['E'],complex)*(1+1j*P['eta']); rh=np.full(m.nelements,P['rho'])
    # tube and lid are always PETG
    for t in('tube','lid'): Ee[tag[t]]=2e9*(1+.03j); rh[tag[t]]=1270.
    Ee[tag['foot']]=1e10*(1+.02j); rh[tag['lid']]=P['lidrho']; rh[tag['foot']]=P['mfoot']/(np.pi*.017**2*.002)
    bu=Basis(m,eu,elements=si); nu=.38
    q=bu.dx.shape[1]; El=np.repeat(Ee[si][:,None],q,1); rl=np.repeat(rh[si][:,None],q,1)
    @BilinearForm(dtype=complex)
    def K(u,v,w_):
        r=w_.x[0]+1e-12; G,H=grad(u),grad(v)
        la=w_.E*nu/((1+nu)*(1-2*nu)); mu=w_.E/(2*(1+nu))
        eu_=[G[0,0],G[1,1],u[0]/r]; ev=[H[0,0],H[1,1],v[0]/r]
        s=la*sum(eu_)*sum(ev)+2*mu*sum(x*y for x,y in zip(eu_,ev))+mu*(G[0,1]+G[1,0])*(H[0,1]+H[1,0])
        return (s-w**2*w_.rho*dot(u,v))*r*2*np.pi
    A=K.assemble(bu,E=El,rho=rl)
    bp=Basis(m,ep,elements=wi)
    @BilinearForm(dtype=complex)
    def Kp(p,s,w_): return (dot(grad(p),grad(s))-k*k*p*s)*w_.x[0]*2*np.pi
    B=Kp.assemble(bp)
    X=m.p[:,m.facets].mean(axis=1); out=np.where((np.abs(X[0]-Rr)<1e-9)|(np.abs(X[1]-ZL)<1e-9)|(np.abs(X[1]-ZH)<1e-9))[0]
    fo=FacetBasis(m,ep,facets=out); zc=.0375
    @BilinearForm(dtype=complex)
    def Ab(p,s,w_):
        d=np.sqrt(w_.x[0]**2+(w_.x[1]-zc)**2); cs=(w_.x[0]*w_.n[0]+(w_.x[1]-zc)*w_.n[1])/d
        return (1j*k+1/d)*cs*p*s*w_.x[0]*2*np.pi
    B=B+Ab.assemble(fo)
    # wet surface facets: one solid and one water neighbour; use solid side normal
    f2t=m.f2t; ok=f2t[1]>=0
    wet=np.where(ok&(sol[f2t[0]]&wat[f2t[1]]|wat[f2t[0]]&sol[f2t[1]]))[0]
    sgn=np.where(sol[f2t[0,wet]],1.,-1.)     # skfem normal points out of f2t[0]
    fu=FacetBasis(m,eu,facets=wet); fp=FacetBasis(m,ep,facets=wet,quadrature=fu.quadrature)
    sg=np.repeat(sgn[:,None],fu.dx.shape[1],1)
    @BilinearForm
    def Cc(p,v,w_): return p*(v[0]*w_.n[0]+v[1]*w_.n[1])*w_.s*w_.x[0]*2*np.pi
    CC=Cc.assemble(fp,fu,s=sg)               # rows u, cols p
    ft=np.where((np.abs(X[1]-(P['zf']-.002))<1e-9)&(X[0]<.017))[0]
    fb=FacetBasis(m,eu,facets=ft)
    @LinearForm
    def L(v,w_): return v[1]*w_.x[0]*2*np.pi/(np.pi*.017**2)     # 1 N
    b=L.assemble(fb)
    nU=A.shape[0]; nP=B.shape[0]
    M=sp.bmat([[A,CC],[RHO*w*w*CC.T,B]]).tocsc(); rhsv=np.r_[b,np.zeros(nP)].astype(complex)
    act=np.r_[np.unique(bu.element_dofs),nU+np.unique(bp.element_dofs)]
    loc=bu.doflocs; axis=np.where(np.abs(loc[0])<1e-12)[0]
    comp=np.zeros(nU,int); comp[np.unique(np.r_[bu.nodal_dofs[1],bu.facet_dofs[1],bu.interior_dofs[1]])]=1
    fix=[d for d in axis if comp[d]==0]
    if fixed: fix+=list(np.where((loc[1]<P['zf']+1e-9)&(loc[0]>P['ri']-1e-9)|(loc[1]<1e-9))[0])
    act=np.setdiff1d(act,fix)
    x=np.zeros(nU+nP,complex); x[act]=sl.spsolve(M[act][:,act],rhsv[act]); U,Q=x[:nU],x[nU:]
    # intensity through each wet part
    ui,pi=fu.interpolate(U),fp.interpolate(Q); n=fu.normals
    vn=1j*w*(np.asarray(ui)[0]*n[0]+np.asarray(ui)[1]*n[1])*sg; rr=fu.global_coordinates()[0]
    I=.5*np.real(np.asarray(pi)*np.conj(vn))*rr*2*np.pi*fu.dx; W=I.sum(1); xw=X[:,wet]
    isf=np.abs(xw[1]-(P['zf']+P['face']))<1e-9
    dA=(rr*2*np.pi*fu.dx); vrms=lambda s: np.sqrt((np.abs(vn[s])**2*dA[s]).sum()/dA[s].sum())
    side=(np.abs(xw[0]-P['ro'])<1e-9)&~isf; back=xw[1]<-.0099
    po=fo.interpolate(Q); Pw=(np.abs(np.asarray(po))**2/(2*RHO*C)*fo.global_coordinates()[0]*2*np.pi*fo.dx).sum()
    pl=bp.doflocs; 
    def at(r,z): return abs(Q[np.argmin((pl[0]-r)**2+(pl[1]-z)**2)])
    return name,f,W.sum(),W[isf].sum(),W[side].sum(),W[back].sum(),vrms(isf),vrms(side),vrms(back),Pw,at(0,ZH),at(Rr,.0375),at(0,ZL)


CASES={"5 mm face,  8 mm wall, 70 deep":dict(face=.005,wall=.008),"6 mm face, 12 mm wall, 70 deep":dict(face=.006,wall=.012),
       "6 mm face, 12 mm wall, 60 deep":dict(face=.006,wall=.012,depth=.060),"7 mm face, 12 mm wall, 60 deep":dict(face=.007,wall=.012,depth=.060)}
if __name__=="__main__":
    F=np.arange(1500,8751,250.)
    J=[(n,f,k,fx) for n,k in CASES.items() for fx in (False,True) for f in F]
    with Pool(4) as p: R=p.map(run,J,chunksize=4)
    dB=lambda x:20*np.log10(x)
    print("sound straight ahead, dB re the first line               LOW band   3-8.75 kHz   weakest tone | body/face speed")
    ref=None
    for fx in (False,True):
        for n in CASES:
            a=np.array([(j[1],r[10],(r[7]+r[8])/2/r[6]) for j,r in zip(J,R) if j[0]==n and j[3]==fx])
            lo,wa=a[:,0]<=4400,a[:,0]>=3000
            v=np.array([dB(a[lo,1]).mean(),dB(a[wa,1]).mean(),dB(a[wa,1]).min()])
            if ref is None: ref=v
            v=v-ref
            print(f"{n}{'  body held still' if fx else '':17s}      {v[0]:+6.1f}     {v[1]:+6.1f}       {v[2]:+6.1f}      | {a[wa,2].mean():.2f}")
