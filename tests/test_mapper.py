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
P(0); e.start(); T(); ck('off ignores a tap',(P(13),P(13,.9),P(0,.2)),([False],[False],[False])); ck('taps do not add up',(P(13),P(13,.5)),([False]*2,[False]*2)); ck('off after a long press, once',(P(13,.6),P(13,5)),([False,False,True],[False,False,True]))
P(0); g.a=[]; ck('on works at once and once',(P(12),P(12,3)),([False],[False])); P(0); g.a=[]
ck('on/off asks at once, then after the hold',(P(11),P(11,.9),P(11,.2),P(11,9)),([False],[False],[False,True],[False,True])); P(0); g.a=[]
P(13); front[0]=False; P(13,.5); front[0]=True; ck('switching window cancels the hold',(P(13,5),P(13,5)),([False],[False])); P(0)
P(0); g.a=[]; P(13); e.stop(); e.start(); ck('stop cancels the hold',P(13,5),[False]); P(0); g.a=[]
P(13); e.swap(mp); ck('swapping mapping cancels the hold',P(13,5),[False]); P(0); e.stop(); m.time.perf_counter=real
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
        was=x.on
        if c=='set_ship_power': x.on=a['on']
        return {'ship_powered':x.on,'modules':[],'changed':x.on!=was}
    x.call=call; return x
class No(m.GameError):
    def __init__(s,code): RuntimeError.__init__(s,code); s.code=code
tap,hold={'link':'power'},{'link':'power','held':True}
x=pw(False); go(x,tap); ck('press turns power on',x.on,True); go(x,hold); ck('the same press never cuts it again',x.on,True)
go(x,tap); ck('a tap leaves power on',x.on,True); go(x,hold); ck('holding cuts it',x.on,False)
x=pw(True); go(x,tap); x.fail=True; go(x,tap); x.fail=False; r=go(x,hold); ck('no cut when the press could not read the ship',(x.on,r[1]),(True,"t: couldn't tell if it was on, so nothing was turned off"))
x=pw(True); r=go(x,{'link':'power_off'}); ck('a tap on power off only says to hold',(x.on,r),(True,([],'t: keep holding')))
r=go(x,{'link':'power_off','held':True}); ck('power off',(x.on,r[1]),(False,'t: off')); r=go(x,{'link':'power_on'}); ck('power on',(x.on,r[1]),(True,'t: on')); ck('says when it was on already',go(x,{'link':'power_on'})[1],"t: it's already on")
ck('power actions survive sharing',[m.clean_action({'link':k,'held':True}) for k in('power','power_on','power_off')],[{'link':'power'},{'link':'power_on'},{'link':'power_off'}])
# ship power with the shield running: the rest goes off one by one, as the game's own button does
FIT=[(1,'Displacement Shield',99034,'Countermeasure'),(2,'Emergency Generator',5,'Power Generator'),(3,'Fuel Bay',6,'Energy'),(4,'Capacitor',7,'Energy'),(5,'Command Pod',8,'Command'),
     (6,'Nest',9,'Storage'),(7,'Beacon',10,'Network'),(8,'Locus',99418,'Cast'),(9,'Docking Clamp',11,'Utility'),(10,'Cutting Laser',12,'Extractor'),(11,'Thruster',13,'Propulsion'),(12,'Cargo Hold',14,'Storage'),(13,'Leap',15,'Propulsion')]
def sh(shield=True,parked=()):
    x=mk([]); x.main=True; x.parked=list(parked); x.shield=shield; x.stuck=False; x.sent=[]; x.mods={i:i!=13 for i,*_ in FIT}
    def call(c,**a):
        if c=='list_abilities': return {'ship_powered':x.main,'modules':[{'module_id':i,'name':n,'type_id':t,'online':x.mods[i] and x.main,'active':i==1 and x.shield,'abilities':[]} for i,n,t,_ in FIT]}
        if c=='list_modules': return {'modules':[{'module_id':i,'type_name':n,'type_id':t,'group_name':g,'online':x.mods[i] and x.main,'active':i==1 and x.shield,'power_switch':n!='Cargo Hold'} for i,n,t,g in FIT]}
        x.sent.append(c)
        if c=='set_ship_power': was=x.main; x.main=a['on']; x.shield=x.shield and a['on']; return {'changed':was!=x.main}
        if c=='deactivate_module': assert a['module_id']==1; x.shield=x.stuck; return {}
        assert c=='set_module_online',c
        x.mods[a['module_id']]=a['online']; return {'online':a['online']}
    x.call=call; return x
offs=lambda x: sorted(i for i,v in x.mods.items() if not v)
off={'link':'power_off','held':True}; up={'link':'power_on'}
x=sh(); r=go(x,off); ck('power off leaves the shield and what it needs on',(offs(x),x.main,x.shield,r[1]),([10,11,13],True,True,'t: shield still up, the rest off')); ck('and never touches main power','set_ship_power' in x.sent,False)
ck('remembers what it switched off',x.parked,[10,11]); ck('a second power off says so',go(x,off)[1],"t: already off, shield up")
r=go(x,up); ck('power on brings back only those, shield still up',(offs(x),x.shield,x.parked,r[1]),([13],True,[],'t: on')); ck('and then says it is on',go(x,up)[1],"t: it's already on")
x=sh(); go(x,tap); r=go(x,hold); ck('the on/off button does the same',(offs(x),x.main,r[1]),([10,11,13],True,'t: shield still up, the rest off')); go(x,tap); ck('and its next press is on',(offs(x),x.parked),([13],[]))
x=sh(False); r=go(x,off); ck('with no shield running it cuts main power',(x.main,x.sent,r[1]),(False,['set_ship_power'],'t: off'))
x=sh(); go(x,off); x.shield=False; r=go(x,off); ck('shield down later: a second power off cuts the rest',(x.main,r[1]),(False,'t: off')); go(x,up); ck('and power on brings everything back',(x.main,offs(x)),(True,[13]))
x=sh(); go(x,off); y=sh(parked=x.parked); y.mods.update(x.mods); go(y,up); ck('still works after a restart',offs(y),[13])
x=sh(parked=[10]); go(x,tap); go(x,hold); ck('modules the player brought back themselves count as on',offs(x),[10,11,13])
cut,low={'link':'power_cut','held':True},{'link':'power_on_lower'}
x=sh(); r=go(x,{'link':'power_cut'}); ck('the full power off needs a hold too',(x.main,r[1]),(True,'t: keep holding')); r=go(x,cut); ck('the full power off takes the shield down',(x.main,x.shield,x.sent,r[1]),(False,False,['set_ship_power'],'t: off')); ck('and says when it is off already',go(x,cut)[1],"t: it's already off")
x=sh(); go(x,off); r=go(x,low); ck('the other power on lowers the shield first',(offs(x),x.shield,x.sent[-4],r[1]),([13],False,'deactivate_module','t: on, shield down'))
x=sh(False); go(x,cut); r=go(x,low); ck('and with no shield up it is a plain power on',(x.main,r[1]),(True,'t: on'))
m.SETTLE=.3; x=sh(); go(x,off); x.stuck=True; x.do(low,'t'); time.sleep(1.2); ck('a shield that will not drop leaves power alone',(offs(x),x.status),([10,11,13],'t: shield still up, nothing changed')); m.SETTLE=6
# module power and groups
SW=[{'commands':['set_module_online'],'usable':True}]
def pm(*mods,stuck=(),links=()):
    x=mk([]); x.ms={i:dict(M(i,False,on),name=n,abilities=SW) for i,n,on in mods}; x.order=[]
    def call(c,**a):
        if c=='list_abilities': return {'modules':[dict(v) for v in x.ms.values()],'ship_powered':True}
        assert c=='set_module_online',c
        v=x.ms[a['module_id']]; held=v['name'] in stuck or (v['name'] in links and not any(o['online'] for o in x.ms.values() if o['name']==links[v['name']]))
        if a['online'] and held: return {'online':False,'offline_reason':'needs a link'}
        v['online']=a['online']; x.order.append(v['name']); return {'online':v['online'],'offline_reason':None}
    x.call=call; x.groups={'Combat':['Laser','Repeater','Power Generator']}; return x
on=lambda x: sorted(v['name'] for v in x.ms.values() if v['online'])
one,oneh={'power':'Laser'},{'power':'Laser','held':True}; grp,grph={'group':'Combat'},{'group':'Combat','held':True}
x=pm((1,'Laser',False),(2,'Laser',False),(3,'Beacon',False)); r=go(x,one); ck('module power on, every one of that name',(on(x),r[1]),(['Laser','Laser'],'t: on')); go(x,oneh); ck('the same press does not turn it off again',on(x),['Laser','Laser'])
r=go(x,one); ck('a tap leaves it on',(on(x),r[1]),(['Laser','Laser'],'t: keep holding to turn it off')); r=go(x,oneh); ck('a hold turns it off',(on(x),r[1]),([],'t: off'))
x=pm((1,'Laser',True)); go(x,one); r=go(x,{'power':'Beacon','held':True}); ck('a hold only counts for the button that was pressed',on(x),['Laser'])
x=pm((1,'Laser',False),(2,'Repeater',False),(3,'Power Generator',False),(4,'Printer',True)); go(x,grp); ck('group on, generator first, others left alone',(on(x),x.order[0]),(['Laser','Power Generator','Printer','Repeater'],'Power Generator'))
x.order.clear(); go(x,grp); go(x,grph); ck('group off, generator last',(on(x),x.order[-1]),(['Printer'],'Power Generator'))
x=pm((1,'Laser',False),(2,'Repeater',False),links={'Laser':'Repeater'}); r=go(x,grp); ck('a module waiting for a link is tried again',(on(x),r[1]),(['Laser','Repeater'],'t: on'))
x=pm((1,'Laser',True),(2,'Repeater',False),stuck=('Repeater',)); r=go(x,grp); ck('says what would not come on',r[1],'t: on, except Repeater: needs a link. Hold to turn the rest off'); go(x,grph); ck('and the rest can still be turned off',on(x),[])
# the game sometimes answers before a module has switched, or takes very long
def late(after):
    x=pm((1,'Laser',False)); base=x.call; x.asked=0
    def call(c,**a):
        if c=='set_module_online': x.asked+=1; x.due=(time.time()+after,a['online']); return {'online':not a['online'],'pending':True,'offline_reason':None}
        if getattr(x,'due',None) and time.time()>=x.due[0]: x.ms[1]['online']=x.due[1]
        return base(c,**a)
    x.call=call; return x
def slow(x,a,t): x.do(a,'t'); time.sleep(t); return x.status
x=late(.6); ck('waits for a module that is still switching, asking once',(slow(x,one,1.4),x.asked),('t: on',1))
m.SETTLE=.6; x=late(9); ck('says when it is still going',slow(x,one,1.5),'t: still turning on'); m.SETTLE=6
x=mk([]); done=[]
def call(c,**a):
    if c=='stop': time.sleep(1)
    done.append(c); return {}
x.call=call; x.do({'link':'stop'},'t'); time.sleep(.1); x.throttle(.5); time.sleep(.3); ck('a slow action does not hold up the lever',done,['set_throttle'])
x=m.Game(); x.run=lambda *a,**k:(_ for _ in()).throw(m.subprocess.TimeoutExpired('secret command',1))
try: x.call('stop'); r=''
except RuntimeError as e: r=str(e)
ck('a timeout reads plainly',r,'the game is taking a long time, so check whether it happened')
ck('unknown group',go(pm((1,'Laser',True)),{'group':'Mining'})[1],"t: you don't have a group with this name: see Manage"); ck('group with nothing fitted',go(pm((1,'Printer',True)),grp)[1],'t: this ship has none of them')
# every other action, against a pretend game
def w(replies,refuse={}):
    x=mk([]); x.sent=[]
    def call(c,**a):
        if refuse.get(c) and (refuse[c] is True or a.get('ball_id') in refuse[c]): raise No('refused')
        if c in replies: r=replies[c]; return r(a) if callable(r) else r
        assert not c.startswith(('list_','get_')),c
        x.sent.append((c,a)); return {}
    x.call=call; return x
def did(x,k,held=False): x.sent.clear(); r=go(x,{'link':k,'held':held} if held else {'link':k}); return x.sent[:],r[1]
O=lambda i,az,el=0,d=100,**k: dict({'ball_id':str(i),'azimuth':az,'elevation':el,'distance':d,'name':f'n{i}','lootable':False},**k)
nose={'get_flight_input':{'forward':[0,0,1]}}; true={'1':3,'2':40,'3':8}     # bearing 90 is +z
sky=dict(nose,list_overview=lambda a:{'objects':[O(2,50),O(3,98),O(1,93)],'ships':1},get_direction=lambda a:{'angle_off_nose':true[a['ball_id']]})
ck('ahead is what the nose points at, not the nearest',did(w(sky),'approach'),([('approach',{'ball_id':'1'})],'t: n1'))
ck('the game has the last word on what is ahead',did(w(dict(sky,get_direction=lambda a:{'angle_off_nose':{'1':90,'3':8}[a['ball_id']]})),'lock_ahead')[0],[('lock_target',{'ball_id':'3'})])
ck('nothing ahead does nothing',did(w(dict(sky,get_flight_input={'forward':[0,-1,0]})),'warp_ahead' if 0 else 'fly_ahead'),([],'t: nothing ahead: point the ship at it first'))
far=dict(sky,list_overview={'objects':[],'ships':0},list_landmarks={'landmarks':[{'ball_id':'7','name':'Moon','position':[10,10,900]},{'ball_id':'8','name':'Sun','position':[900,10,10]}]},get_ship_state={'position':[10,10,10],'solar_system_id':5,'berthed':False},get_direction=lambda a:{'angle_off_nose':0.1})
ck('warp finds a planet ahead',did(w(far),'warp_ahead'),([('warp_to',{'ball_id':'7'})],'t: Moon'))
ck('fleet warp needs a hold',(did(w(far),'fleet_warp'),did(w(far),'fleet_warp',True)[0]),(([],'t: keep holding'),[('warp_fleet_to',{'ball_id':'7'})]))
ck('dock tries the next port when one is refused',did(w({'list_overview':{'objects':[O(1,0),O(2,0),O(3,0,d=5000)]}},{'dock':['1']}),'dock')[0],[('dock',{'ball_id':'2'})])
ck('nothing to dock at',did(w({'list_overview':{'objects':[O(3,0,d=5000)]}}),'dock'),([],'t: nothing to dock at within reach'))
for b,c in((False,'undock'),(True,'undock_berth')): ck(f'undock, berthed {b}',did(w({'get_ship_state':{'berthed':b}}),'undock')[0],[(c,{})])
I=lambda t,q,f=True: {'type_id':t,'quantity':q,'is_fuel':f}
tk=lambda *f:{'get_vitals':{'fuel_tanks':[{'fuel':x} for x in f]}}
x=w({**tk(9,9),'list_cargo':{'items':[I(1,5),I(2,4),I(2,4),I(3,99,False)]},'refuel':lambda a:x.sent.append(a) or {'amount':8}}); ck('refuels with the fuel it has most of',did(x,'refuel'),([{'type_id':2}],'t: loaded 8 kg')); ck('no fuel',did(w({'list_cargo':{'items':[]}}),'refuel')[1],"t: there's no fuel in your cargo")
ck('never puts a second kind of fuel in an empty bay',did(w({**tk(9,0),'list_cargo':{'items':[I(1,5),I(2,4)]}}),'refuel'),([],'t: you have two kinds of fuel and an empty bay, so load it in the game'))
ck('loot',did(w({'list_overview':lambda a:{'objects':[O(4,0)] if a.get('lootable_only') else []}}),'loot')[0],[('loot',{'ball_id':'4'})]); ck('take skips containers and far things',did(w({'list_overview':{'objects':[O(1,0,lootable=True),O(2,0),O(3,0,d=9e3)]}}),'take')[0],[('take',{'ball_id':'2'})])
tg=lambda a,l,k=():{'list_targets':{'active':a,'locked':l,'locking':list(k)}}
ck('locks the nearest ship not locked yet',did(w(dict(tg('1',['1']),list_overview={'objects':[O(1,0),O(2,0),O(9,0)],'ships':2})),'lock_ship')[0],[('lock_target',{'ball_id':'2'})]); ck('never locks something that is not a ship',did(w(dict(tg(None,[]),list_overview={'objects':[O(9,0)],'ships':0})),'lock_ship'),([],'t: no ship here to lock'))
ck('next lock goes round',[did(w(tg(a,['1','2'])),'next_lock')[0][0][1]['ball_id'] for a in('1','2',None)],['2','1','1']); ck('unlock, broadcast and tag need a target',[did(w(tg(None,[])),k) for k in('unlock','fleet_target','fleet_tag')],[([],'t: you have no active target')]*3)
ck('unlock, broadcast and tag',[did(w(tg('1',['1'])),k)[0][0] for k in('unlock','fleet_target','fleet_tag')],[('unlock_target',{'ball_id':'1'}),('fleet_broadcast',{'kind':'target','ball_id':'1'}),('tag_target',{'ball_id':'1','tag':'X'})])
B=lambda i,on=True: dict(M(i,False,on),fire_mode='beam')
def beams(f): return dict(sky,list_abilities={'modules':[B(1),B(2),B(3,False),dict(M(4,False),fire_mode='')]},get_beam_state=lambda a:{'firing':a['module_id'] in f})
ck('mine starts every online beam on what is ahead',did(w(beams([])),'mine'),([('start_mining',{'module_id':i,'ball_id':'1'}) for i in(1,2)],'t: 2 on n1')); ck('mine again stops the ones firing',did(w(beams([2])),'mine'),([('stop_mining',{'module_id':2})],'t: stopped'))
ck('stop all beams',did(w(beams([1])),'weapons_off')[0],[('stop_weapon',{'module_id':1})])
J=lambda i,s,n='Optic': {'module_id':i,'job':{'state':s,'makes':[{'type_name':n}]}}
jobs={'list_industry':{'modules':[J(1,'ready'),J(2,'ready','Coolant'),J(3,'running'),J(4,'paused'),{'module_id':5,'job':None}]}}
ck('collects what is finished but never Coolant',did(w(jobs),'collect')[0],[('collect_output',{'module_id':1})]); ck('pause and resume',(did(w(jobs),'pause_jobs')[0],did(w(jobs),'resume_jobs')[0]),([('pause_job',{'module_id':3})],[('resume_job',{'module_id':4})]))
F=lambda i,c,ok=True: dict(M(i,False),abilities=[{'commands':[c],'usable':ok,'reason':None if ok else 'offline'}])
ck('one scan at a time, with the first scanner ready',did(w({'list_abilities':{'modules':[F(1,'directional_scan',False),F(2,'directional_scan'),F(3,'directional_scan')]}}),'scan_wide')[0],[('directional_scan',{'module_id':2,'angle':45})])
ck('public transponder needs a hold',[did(w({'list_abilities':{'modules':[F(1,'set_transponder_mode')]}}),'signal_public',h)[0] for h in(False,True)],[[],[('set_transponder_mode',{'module_id':1,'channel':'public'})]])
ck('clears the racks that have something spent',did(w({'list_abilities':{'modules':[F(1,'swap_worn_charges'),F(2,'swap_worn_charges')]}}),'clear_spent')[0],[('clear_spent_charges',{'module_id':i}) for i in(1,2)])
bc=lambda *b:{'list_beacons':{'beacons':[{'beacon_id':i,'mine':y,'distance':d} for i,y,d in b]}}
ck('warps to the nearest beacon that is not mine',did(w(bc((1,True,0),(2,False,9),(3,False,5))),'warp_beacon')[0],[('warp_to_beacon',{'beacon_id':3})])
S=lambda i,n,sy=5,st='online': {'item_id':i,'name':f's{i}','state':st,'solar_system_id':sy,'is_network_node':n}
ck('warps home to the node here',did(w({'get_ship_state':{'solar_system_id':5},'list_my_structures':{'structures':[S(1,False),S(2,True),S(3,True,6),S(4,True,5,'destroyed')]}}),'warp_home')[0],[('warp_to_structure',{'item_id':2})])
ck('static cast',did(w({'list_overview':{'objects':[O(1,0),O(2,0,static=True)]}}),'static_cast')[0],[('initiate_static_cast',{'ball_id':'2'})])
ck('every action without arguments has its own rule',[k for k,v in m.DIRECT.items() if v[2] is None and k!='power' and not hasattr(m.Game,'_'+k)],[]); ck('no name is used in two areas',sum(map(len,m.AREAS.values())),len(m.DIRECT))
ck('nothing that destroys or spends is offered',sorted({v[1] for v in m.DIRECT.values()}&{'self_destruct','jettison','jettison_section','jettison_industry_items','detach_section','repackage_item','stop_job','sell_to_trader','sell_feral_data','jump_gate','uninstall_module'}),[])
ck('never asks for the wallet','wallet' in m.SCOPES,False); ck('access',[m.access(a) for a in({'link':'mine'},{'link':'lock_ship'},{'link':'undock'},{'link':'take_dock'},{'power':'x'},{'cmd':'x'},{'link':'fleet_no'})],['industry','combat','nav','cargo','ship','ui','fleet'])
ck('a refusal reads plainly',str(m.GameError('{"data":{"code":"scope_denied"},"message":"Needs combat"}')),'Needs combat'); x=w({},{'stop':True}); x.call=lambda c,**a:(_ for _ in()).throw(m.GameError('{"data":{"code":"scope_denied"},"message":"no"}')); ck('missing access says what to click',go(x,{'link':'stop'})[1],'t: needs Allow extras')
ck('module power and groups survive sharing',[m.clean_action(dict(a,held=True)) for a in(one,grp)],[one,grp]); ck('and clearly too long names do not',m.clean_action({'group':'x'*99}),None)
r=dict(M(5,False),abilities=[{'commands':['swap_worn_charges'],'usable':True}]); ck('lenses',go(mk([r]),{'link':'lenses'})[0][1:],[('swap_worn_charges',{'module_id':5})])
print('FAILED' if bad else 'ALL PASSED',bad)
sys.exit(bool(bad))
