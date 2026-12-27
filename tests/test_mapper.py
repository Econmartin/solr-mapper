"""Checks the mapping logic with pretend sticks, pretend keys and pretend game calls.

Run: python tests/test_mapper.py
It never presses a key or contacts the game.
"""
import importlib.util,importlib.machinery,sys,time,ctypes,os
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
p=ROOT+'/solr_mapper.pyw'; l=importlib.machinery.SourceFileLoader('m',p); m=importlib.util.module_from_spec(importlib.util.spec_from_loader('m',l)); l.exec_module(m)
import json
class S:
    def __init__(s): s.log=[]
    def key(s,k,d): s.log.append(('+' if d else '-')+k)
    def wheel(s,a): s.log.append(('wheel',a))
class G:
    def __init__(s): s.t=[]
    def throttle(s,f): s.t.append(round(f,2))
    def cancel(s): s.t=[]
    def do(s,a,l): s.d=getattr(s,'d',[])+[l]
K=m.key_table(json.load(open(ROOT+'/frontier_keys.json'))); st={s:m.Stick(s,read=False) for s in 'LR'}
for s in st.values(): s.connected=s.seen=True
st['R'].axes['Z']=1.0
mp=m.default_mapping(); mp['L:B5']={'press':{'key':'MOUSE1'}}; mp['L:B6']={'press':{'cmd':next(n for n,r in K.items() if r['label']=='Zoom In')}}; front=[True]; s,g=S(),G(); e=m.Engine(st,s,g,K,mp,lambda:front[0])
def T(): s.log.clear(); e.tick(); return list(s.log)
def ck(n,a,b): print('ok  ' if a==b else 'FAIL',n,a if a!=b else ''); bad.append(n) if a!=b else None
bad=[]; L,R=st['L'],st['R']
ck('stopped sends nothing',T(),[]); e.start(); ck('idle',T(),[])
L.axes['X']=0.0; ck('left strafe',T(),['+ALT','+A']); ck('held not repeated',T(),[])
L.axes['Rz']=1.0; ck('roll right too, ALT shared',T(),['+E'])
L.axes['X']=.5; ck('strafe off keeps ALT',T(),['-A']); L.axes['Rz']=.5; ck('all off',T(),['-E','-ALT'])
L.axes['Y']=0.0; ck('forward is strafe up',T(),['+ALT','+W']); front[0]=False; ck('lose focus releases',T(),['-W','-ALT']); front[0]=True; ck('refocus waits for release',T(),[]); L.axes['Y']=.5; T(); L.axes['Y']=1.0; ck('back works after',T(),['+ALT','+S']); L.axes['Y']=.5; T()
L.buttons=frozenset({5}); ck('mouse',T(),['+MOUSE1']); L.buttons=frozenset({6}); ck('wheel once',T(), [('wheel',120),'-MOUSE1']); ck('wheel not repeated',T(),[]); L.buttons=frozenset()
R.axes['Z']=.4; T(); ck('no throttle before zero is set',g.t,[]); R.axes['Z']=1.0; T(); mp['R:Z']['invert']=True; e.stop(); e.start(); T(); ck('throttle waits for lever',g.t,[]); R.axes['Z']=.5; T(); ck('throttle half',g.t,[.5]); R.axes['Z']=0.0; T(); ck('full',g.t[-1],1.0); R.axes['Z']=1.0; T(); ck('zero',g.t[-1],0.0)
L.axes['X']=1.0; T(); s.log.clear(); e.stop(); ck('stop releases',s.log,['-D','-ALT'])
L.axes['X']=.5; L.hat=1; ck('hat diagonal',L.hat_directions(),{'up','right'})
u=[(r['label'],r['key']) for r in K.values() if r['key'] and not m.chord(r['key'])]; ck('every game key can be pressed',u,[]); ck('INPUT size',ctypes.sizeof(m.INPUT),40)
ck('game keys missing from defaults',[a['cmd'] for x in mp.values() for a in x.values() if isinstance(a,dict) and 'cmd' in a and a['cmd'] not in K],[])

e.start(); g.d=[]; R.axes['Z']=.5; T(); ck('lever at half',g.t,[.5])
for z in(.501,.499,.505): R.axes['Z']=z; T()
ck('lever jitter is ignored',g.t,[.5])
mp['L:B7']={'press':{'link':'throttle100'}}; mp['L:B8']={'press':{'module':'Displacement Shield'}}; mp['L:B9']={'press':{'cmd':'CmdFleetBroadcast_NeedBackup'}}; mp['L:B10']={'press':{'cmd':next(n for n,r in K.items() if r['label']=='Free Look')}}
L.buttons=frozenset({7}); ck('direct action sends no key',T(),[]); T(); T(); ck('direct action once per press',g.d,['Throttle to 100%']); ck('lever does not undo the preset',g.t,[.5])
R.axes['Z']=.3; T(); ck('lever takes over when moved',g.t,[.5,.71]); L.buttons=frozenset({8}); T(); L.buttons=frozenset({9}); T(); L.buttons=frozenset({10}); ck('unset key does nothing',T(),[]); ck('module and keyless action',g.d[1:],['Displacement Shield on/off','Broadcast: Need Backup'])
front[0]=False; L.buttons=frozenset({8}); T(); ck('nothing direct out of focus',len(g.d),3); e.stop()
# ship power: only a long press cuts it
front[0]=True; clock=[100.0]; real=m.time.perf_counter; m.time.perf_counter=lambda:clock[0]
def P(b,after=0): clock[0]+=after; L.buttons=frozenset({b} if b else ()); T(); return [x.get('held',False) for x in g.a]
class GP(G):
    def do(s,a,l): s.a.append(a)
g=e.game=GP(); g.a=[]
for b,k in((11,'power'),(12,'power_on'),(13,'power_off')): mp[f'L:B{b}']={'press':{'link':k}}
P(0); e.start(); T(); ck('off ignores a tap',(P(13),P(13,.9),P(0,.2)),([],[],[])); ck('taps do not add up',(P(13),P(13,.5)),([],[])); ck('off after a long press, once',(P(13,.6),P(13,5)),([True],[True]))
P(0); g.a=[]; ck('on works at once and once',(P(12),P(12,3)),([False],[False])); P(0); g.a=[]
ck('on/off asks at once, then after the hold',(P(11),P(11,.9),P(11,.2),P(11,9)),([False],[False],[False,True],[False,True])); P(0); g.a=[]
P(13); front[0]=False; P(13,.5); front[0]=True; ck('switching window cancels the hold',(P(13,5),P(13,5)),([],[])); P(0)
P(13); e.stop(); e.start(); ck('stop cancels the hold',P(13,5),[]); P(0)
P(13); e.swap(mp); ck('swapping mapping cancels the hold',P(13,5),[]); P(0); e.stop(); m.time.perf_counter=real
# the real Game worker, with its calls to the game replaced
def mk(mods):
    x=m.Game(); x.connected=True; x.calls=[]
    def call(c,**a):
        x.calls.append((c,a)); 
        if c=='boom' : raise RuntimeError('x')
        return {'modules':mods}
    x.call=call; return x
M=lambda i,active,online=True: {'name':'Shield','active':active,'online':online,'module_id':i,'slot_mode':'','abilities':[]}
def go(x,a): x.calls.clear(); x.do(a,'t'); time.sleep(.15); return x.calls[:],x.status
ck('module on',go(mk([M(1,False),M(2,False)]),{'module':'Shield'})[0][1:],[('activate_module',{'module_id':1}),('activate_module',{'module_id':2})])
ck('module off',go(mk([M(1,True),M(2,False)]),{'module':'Shield'})[0][1:],[('deactivate_module',{'module_id':1})])
ck('module offline',go(mk([M(1,False,False)]),{'module':'Shield'})[1],"t: it's offline")
ck('module missing',go(mk([]),{'module':'Shield'})[1],"t: this ship doesn't have one")
ck('press key',go(mk([]),{'cmd':'X'})[0],[('press_key',{'name':'X'})]); ck('reverse',go(mk([]),{'link':'reverse'})[0],[('set_throttle',{'fraction':-0.25})])
def pw(on):
    x=mk([]); x.on=on; x.fail=False
    def call(c,**a):
        x.calls.append((c,a))
        if x.fail: raise RuntimeError('refused')
        if c=='set_ship_power': x.on=a['on']
        return {'ship_powered':x.on,'modules':[]}
    x.call=call; return x
tap,hold={'link':'power'},{'link':'power','held':True}
x=pw(False); go(x,tap); ck('press turns power on',x.on,True); go(x,hold); ck('the same press never cuts it again',x.on,True)
go(x,tap); ck('a tap leaves power on',x.on,True); go(x,hold); ck('holding cuts it',x.on,False)
x=pw(True); go(x,tap); x.fail=True; go(x,tap); x.fail=False; r=go(x,hold); ck('no cut when the press could not read the ship',(x.on,r[1]),(True,"t: couldn't tell if it was on, so nothing was turned off"))
x=pw(True); go(x,{'link':'power_off','held':True}); ck('power off',x.on,False); go(x,{'link':'power_on'}); ck('power on',x.on,True)
ck('power actions survive sharing',[m.clean_action({'link':k,'held':True}) for k in('power','power_on','power_off')],[{'link':'power'},{'link':'power_on'},{'link':'power_off'}])
r=dict(M(5,False),abilities=[{'commands':['swap_worn_charges'],'usable':True}]); ck('lenses',go(mk([r]),{'link':'lenses'})[0][1:],[('swap_worn_charges',{'module_id':5})])
print('FAILED' if bad else 'ALL PASSED',bad)
sys.exit(bool(bad))
