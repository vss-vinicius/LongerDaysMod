"""Isolated method tests. Engine services replaced with small fixtures. Game methods
are read only from the game installation and never bundled with the mod."""
import types, zipfile, sys, os, marshal, weakref, collections, math, random, time
from types import SimpleNamespace as N
source_dir=os.path.dirname(os.path.abspath(__file__))
base_dir=os.path.dirname(source_dir) if os.path.basename(source_dir)=='Fonte' else source_dir
if len(sys.argv) != 2:
    raise ValueError('Passe o caminho do arquivo simulation.zip como argumento.')
z=zipfile.ZipFile(sys.argv[1])
gameplay=os.path.dirname(os.path.abspath(sys.argv[1]))
game_root=os.path.abspath(os.path.join(gameplay,'..','..','..'))
sys.path.extend([os.path.join(gameplay,'core.zip'),os.path.join(game_root,'Game','Bin','Python','generated.zip')])
from protocolbuffers import DistributorOps_pb2 as protocols, ResourceKey_pb2
cache={}
def code(module, path):
    if module not in cache:
        cache[module]=marshal.loads(z.read(module+'.pyc')[16:])
    c=cache[module]
    for part in path.split('.'):
        c=next(a for a in c.co_consts if isinstance(a,types.CodeType) and a.co_name==part)
    return c

def mod(name,**kw):
    m=types.ModuleType(name)
    m.__dict__.update(kw)
    sys.modules[name]=m
    if '.' in name:
        parent,child=name.rsplit('.',1)
        setattr(sys.modules.get(parent) or mod(parent),child,m)
    return m

def cell(value):
    return (lambda:value).__closure__[0]

loaded=[]
def bind(cls,module,path,attr=None,defaults=None,is_prop=False):
    c=code(module,path)
    assert all(s=='__class__' for s in c.co_freevars)
    fn=types.FunctionType(c,globals(),c.co_name,defaults,(cell(cls),) if c.co_freevars else None)
    loaded.append((module,path))
    setattr(cls,attr or c.co_name,property(fn) if is_prop else fn)
    return fn

def load(cls,module,names):
    for name in names.split():
        bind(cls,module,cls.__name__+'.'+name)

commands_out=[]
registered={}
def command(*names,command_type):
    def install(fn):
        for alias in names:registered[alias]=fn
        return fn
    return install
sims4=mod('sims4',math=N(clamp=lambda lo,n,hi:min(hi,max(lo,n)),MAX_UINT64=2**64-1))
commands=mod('sims4.commands',Command=command,CommandType=N(Live=5),CheatOutput=lambda _conn:commands_out.append)
sent=[]
commands.execute=lambda text,ctx:sent.append(text)
class TimeSpan:pass
class DateAndTime(int):pass
dt=date_and_time=mod('date_and_time',TICKS_PER_REAL_WORLD_SECOND=1000,REAL_MILLISECONDS_PER_SIM_SECOND=25)
# Bind these methods to globals that see mutations to the game's clock unit.
dt.__dict__.update(dict(math=math,TimeSpan=TimeSpan,DateAndTime=DateAndTime,SECONDS_PER_DAY=86400,
                        SECONDS_PER_MINUTE=60,sims4=sims4,__builtins__=__builtins__))
def dtmethod(obj,path):
    c=code('date_and_time',path)
    setattr(obj,c.co_name,types.FunctionType(c,dt.__dict__))
    loaded.append(('date_and_time',path))
for name in ('send_clock_tuning','sim_ticks_per_day','create_time_span'):
    dtmethod(dt,name)
dt.SECONDS_PER_HOUR=3600
dt.create_time_span.__defaults__=(0,0,0)
for name in ('__init__','in_ticks','in_minutes','in_seconds','in_real_world_seconds','__mul__'):
    dtmethod(TimeSpan,'TimeSpan.'+name)
for name in ('__add__','__sub__','absolute_ticks'):
    dtmethod(DateAndTime,'DateAndTime.'+name)
class Clock:pass
class GameClock:
    PAUSED_SPEED_MULTIPLIER=0
    NORMAL_SPEED_MULTIPLIER=1
    MAX_GAME_CLOCK_TICK_STEP=5000
    SECONDS_BETWEEN_CLOCK_BROADCAST=5
    @staticmethod
    def NEW_GAME_START_TIME():return DateAndTime(0)
    def _sync_clock_and_broadcast_gameclock(self): pass
class _SpeedController:
    def push_speed(self,*args,**kw):pass
ClockSpeedMode=N(PAUSED=0,NORMAL=1,SPEED2=2,SPEED3=3,INTERACTION_STARTUP_SPEED=4,SUPER_SPEED3=5)
ClockSpeedMultiplierType=N(DEFAULT=0)
GameSpeedChangeSource=N(INITIAL=0)
ClockSpeedMultipliers=N(speed_two_multiplier=lambda typ:3,speed_three_multiplier=lambda typ:7,
                        super_speed_three_multiplier=lambda typ:36,get_interaction_startup_speed_multiplier=lambda:10)
clock=mod('clock',GameClock=GameClock,ClockSpeedMode=ClockSpeedMode)
for name in ('interval_in_sim_minutes','interval_in_real_seconds'):
    bind(clock,'clock',name)
load(Clock,'clock','__init__ set_ticks')
load(GameClock,'clock','__init__ current_clock_speed_scale _clock_speed_to_scale tick_game_clock now setup save _update_time_spent_in_speed')
for name in ('clock_speed','clock_speed_multiplier_type'):
    bind(GameClock,'clock','GameClock.'+name,is_prop=True)
break_point_triggered=False
dist=N(add_op_with_no_owner=lambda op:None)
distributor=N(system=N(Distributor=N(instance=lambda:dist)),ops=N(Heartbeat=lambda:None))
ts=N(sim_now=DateAndTime(0))
services=mod('services',server_clock_service=lambda:N(ticks=lambda:0),game_clock_service=lambda:g,time_service=lambda:ts)
gsm=mod('game_services',service_manager=None)
def start(save_slot_data):
    global g
    if gsm.service_manager is None:
        gsm.service_manager=N(allow_shutdown=True)
        g=GameClock()
        g.setup(None,save_slot_data)
        g._clock_speed=1
        ts.sim_now=g.now()
    return 123
def stop():
    if gsm.service_manager.allow_shutdown:gsm.service_manager=None
gsm.start_services=start
gsm.stop_services=stop
class Save:
    def __init__(self,name,tick=0):
        self.slot_name=name
        self.gameplay_data=N(world_game_time=tick,HasField=lambda s:True)
    def HasField(self,s):return True
class Interaction:
    def get_resolver(self):return None
class CareerSuperInteraction(Interaction):pass
mod('interactions.base.interaction',Interaction=Interaction)
mod('careers.career_interactions',CareerSuperInteraction=CareerSuperInteraction)
class TimeBasedCondition:pass
class TimedEventCondition(TimeBasedCondition):pass
class WakeupCondition(TimeBasedCondition):pass
class DaytimeStateChangeCondition(TimeBasedCondition):pass
conditions=mod('statistics.statistic_conditions',TimeBasedCondition=TimeBasedCondition,TimedEventCondition=TimedEventCondition)
load(TimeBasedCondition,'statistics/statistic_conditions','set_alarm attach_to_owner get_time_until_satisfy')
load(TimedEventCondition,'statistics/statistic_conditions','handle_event')
class Alarm:
    def __init__(self,owner,span,callback):
        self.span=span
    def get_remaining_time(self):return self.span
alarms=N(add_alarm=Alarm,cancel_alarm=lambda h:None)
class RabbitHole:
    sim_id=11
    time_tracking_policy=1
    time_remaining_on_load=None
    alarm_handle=None
    def __init__(self,minutes=10):
        self.minutes=minutes
        self._selected_affordance_for_sim={}
    def select_affordance_for_sim(self,sim):
        if self.minutes is None:return None
        cond=N(_tuned_values=N(min_time=self.minutes,max_time=self.minutes))
        return N(basic_content=N(conditional_actions=[N(conditions=[cond])]))
class CareerRabbitHole(RabbitHole):pass
RabbitHoleTimingPolicy=N(NO_TIME_LIMIT=0)
mod('rabbit_hole.rabbit_hole',RabbitHole=RabbitHole)
mod('rabbit_hole.career_rabbit_hole',CareerRabbitHole=CareerRabbitHole)
load(RabbitHole,'rabbit_hole/rabbit_hole','_get_duration set_expiration_alarm')
class Adventure:
    _maximum_triggers=None
    _trigger_interval=N(random_float=lambda:10)
    tracker=N(set_adventure_moment=lambda *args:None)
def add_alarm(owner,time_span,callback):
    return Alarm(owner,time_span,callback)
adventure=mod('interactions.utils.adventure', Adventure=Adventure, add_alarm=add_alarm,
              clock=clock, __builtins__=__builtins__)
adpath='Adventure.queue_adventure_moment'
Adventure.queue_adventure_moment=types.FunctionType(code('interactions/utils/adventure',adpath),adventure.__dict__)
loaded.append(('interactions/utils/adventure',adpath))
class ConditionalActionManager(list):pass
load(ConditionalActionManager,'interactions/utils/exit_condition_manager','get_percent_rate_for_best_exit_conditions')
ProgressBarAction=N(IGNORE_CONDITION=0,NO_ACTION=1,FORCE_USE_CONDITION=2)
ConditionalInteractionAction=N(GO_INERTIAL=0,EXIT_NATURALLY=1)
class Group(list):
    conditional_action=N(progress_bar_action=1,interaction_action=1)
def display(cond):
    return ConditionalActionManager([Group([cond])]).get_percent_rate_for_best_exit_conditions(act)
class PeriodicStatisticChangeElement:pass
class ProgressiveStatisticChangeElement(PeriodicStatisticChangeElement):pass
mod('interactions.utils.statistic_element',PeriodicStatisticChangeElement=PeriodicStatisticChangeElement)
DEFAULT=object()
StatisticOperation=N(STATIC_CHANGE_INTERVAL=5)
load(PeriodicStatisticChangeElement,'interactions/utils/statistic_element','__init__ _add_participant_and_mod_to_dict')
class ElementParent:
    def __init__(self,**kw):pass
class XevtTriggeredElement(ElementParent):
    AT_BEGINNING=0
    success_chance=N(get_chance=lambda resolver:1)
mod('interactions.utils.interaction_elements', XevtTriggeredElement=XevtTriggeredElement)
load(XevtTriggeredElement,'interactions/utils/interaction_elements','__init__')
class Sim:
    def __init__(self):
        self._mixers_locked_out={}
    def _get_mixer_key(self,target,affordance,specific):return affordance
mod('sims.sim',Sim=Sim)
bind(Sim,'sims/sim','Sim.set_sub_action_lockout',defaults=(None,False,False))
# Use the game's actual playlist, protocol, and distributor functions.
# Replace only native key handling and the receiver of the serialized message.
class VideoPlaylist:pass
class VideoComponent:pass
class VideoSetPlaylistOp:
    def serialize_op(self,receiver,msg,kind):
        receiver.append((kind,msg.SerializeToString()))
VideoDisplayType=N(NORMAL=0,LIGHT_OVERLAY=1)
RESOURCE_TYPE_VP6=929579223
RESOURCE_GROUP_PLAYLIST=12535179
protocol_constants=N(VIDEO_SET_PLAYLIST='VIDEO_SET_PLAYLIST')
class ClipKey:
    def __init__(self,instance):
        self.type=RESOURCE_TYPE_VP6
        self.group=0
        self.instance=instance
sims4.resources=N(Key=ClipKey,Types=N(PLAYLIST=22))
mod('objects.components.video',VideoDisplayType=VideoDisplayType,VideoPlaylist=VideoPlaylist)
video_module='objects/components/video'
load(VideoPlaylist,video_module,'__init__ get_protocol_msg append_clips')
for k in ('_encode_clip_names','_encode_clip_name'):
    setattr(VideoPlaylist,k,staticmethod(bind(VideoPlaylist,video_module,'VideoPlaylist.'+k)))
VideoComponent._next_version=staticmethod(bind(VideoComponent,video_module,'VideoComponent._next_version'))
bind(VideoComponent,video_module,'VideoComponent.set_video_clips',defaults=([],False,False))
bind(VideoComponent,video_module,'VideoComponent.add_video_clips',defaults=(False,))
load(VideoSetPlaylistOp,'distributor/ops','__init__ write')
class ScreenOwner:
    def __init__(self):
        self.video_playlist=None
        self.resent=0
    def _resend_video_playlist(self):
        self.resent+=1
def screen(threshold=2,display=0,mute=2,replacement=77371):
    component=VideoComponent()
    component.owner=ScreenOwner()
    component.video_display_type=display
    component.mute_speed=mute
    component.distortion_speed=threshold
    component.speed_audio_clip_replacement=N(instance=replacement) if replacement is not None else None
    return component
def wire_fields(data):
    # Independent reader for varints and embedded keys of VideoSetPlaylist.
    def varint(i):
        v=0
        for shift in range(0,70,7):
            b=data[i]
            i+=1
            v|=(b&127)<<shift
            if b<128:return v,i
        raise AssertionError('invalid video message')
    i=0
    while i<len(data):
        tag,i=varint(i)
        value,i=varint(i)
        if tag&7==2:
            size=value
            value=data[i:i+size]
            assert len(value)==size
            i+=size
        else:
            assert tag&7==0
        yield tag>>3,value
def transmitted(playlist):
    output=[]
    op=VideoSetPlaylistOp(playlist)
    op.write(output)
    assert len(output)==1 and output[0][0]==protocol_constants.VIDEO_SET_PLAYLIST
    actual=op.protocol_msg
    fields=list(wire_fields(output[0][1]))
    wire=dict(fields)
    assert wire[5]==actual.mute_speed and wire[6]==actual.distortion_speed
    assert (7 in wire)==actual.HasField('speed_audio_clip_replacement')
    if 7 in wire:assert wire[7]==actual.speed_audio_clip_replacement
    assert [dict(wire_fields(k))[3] for f,k in fields if f==2]==[c.instance for c in actual.clip_keys]
    return actual
class AnimationRoot:
    def _soft_stop(self):return True
class AnimationSleepElement(AnimationRoot):pass
mod('animation.animation_sleep_element',AnimationSleepElement=AnimationSleepElement)
load(AnimationSleepElement,'animation/animation_sleep_element','__init__ _run_gen _soft_stop')
AnimationSleepElement.__init__.__defaults__=(True,())
elements=N(SleepElement=lambda span:span,SoftSleepElement=lambda span:span)
def simulate_child(timeline, sequence):
    timeline.now+=sequence
    yield sequence
element_utils=N(run_child=simulate_child,sleep_until_next_tick_element=lambda:TimeSpan(1))
build_animation_drift_monitor_sequence=lambda element,sequence:sequence
# Return intervals requested by the real game generator. The renderer is not simulated.
def anim_delays(clip,repeat=False):
    timeline=N(now=DateAndTime(0))
    phases=clip._run_gen(timeline)
    if repeat:
        result=[next(phases) for _ in range(4)]
        clip._soft_stop()
        assert not list(phases)
    else:
        result=list(phases)
    return [t.in_real_world_seconds()/g.current_clock_speed_scale() for t in result]
base_video=VideoPlaylist.get_protocol_msg
sys.path.insert(0,os.path.join(base_dir,'LongerDaysMod.ts4script'))
import longerdaysmod as d
assert '.ts4script' in d.__file__
assert d.VERSION=='1.2'
assert set(registered)=={'longerdaysmod.status','longerdaysmod.medir','longerdaysmod.animacoes','dia48.status','dia48.medir'}
assert registered['dia48.status'] is registered['longerdaysmod.status']
assert registered['dia48.medir'] is registered['longerdaysmod.medir']
checks=0
def check(value,label):
    global checks
    if not value:raise AssertionError(label)
    checks+=1
def close(a,b,msg,tol=0.000001):
    check(abs(a-b)<tol,'{}: {} expected {}'.format(msg,a,b))
def phase(name):
    print('PASS',checks,name)
ref=GameClock._clock_speed_to_scale
save_ref=GameClock.save
# Deliberately call the original start/stop for the unmodified baseline.
check(start(Save('Controle'))==123,'preserve base return')
check(not d._active() and sent[-1].endswith(' 25'),'baseline')
check(GameClock._clock_speed_to_scale is ref,'untouched outside save')
def advance(ms,step=37):
    for i in range(step,ms,step):g.tick_game_clock(i)
    g.tick_game_clock(ms)
    return int(g.now())
check(advance(2160000)==dt.sim_ticks_per_day(),'vanilla day in 36 minutes')
tv=screen()
tv.set_video_clips([ClipKey(1)],True)
check(transmitted(tv.owner.video_playlist).distortion_speed==2,'base distortion at SPEED2')
base_sent=transmitted(tv.owner.video_playlist)
check(base_sent.mute_speed==2 and base_sent.speed_audio_clip_replacement==77371,'original fast-forward mute and replacement')
d.status()
check('ATIVO EM TODAS' not in commands_out[-1],'status inactive')
stop()
check(gsm.start_services(Save('Minha familia'))==123,'preserve return')
check(d._active() and sent[-1].endswith(' 25'),'untagged game')
check(advance(2880000)==dt.sim_ticks_per_day(),'48 minutes without prefix')
def client_message(playlist):
    expected=base_video(playlist)
    if expected.distortion_speed>1:expected.distortion_speed=0
    if expected.mute_speed>1:
        expected.mute_speed=0
        expected.ClearField('speed_audio_clip_replacement')
    return expected
for display_type in (0,1):
    for mute in (0,1,2,3,4,5):
        for distortion in (0,1,2,3,5):
            for replacement in (None,0,0xe00000000000dce1):
                tv_case=screen(distortion,display_type,mute,replacement)
                tv_case.set_video_clips([ClipKey(2341)],True)
                playlist=tv_case.owner.video_playlist
                pristine=base_video(playlist).SerializeToString()
                stats=d._video_counts.copy()
                result=transmitted(playlist)
                # Check each threshold separately, including unmuted/no-effect
                # screens and clips that were already silent at normal speed.
                fields=dict(wire_fields(result.SerializeToString()))
                check(fields[5]==(mute if mute in (0,1) else 0),'serialized audio threshold')
                check(fields[6]==(distortion if distortion in (0,1) else 0),'serialized picture threshold')
                if mute in (0,1) and replacement is not None:
                    check(7 in fields and fields[7]==replacement,'preserve normal-speed replacement')
                else:
                    check(7 not in fields,'no synthetic fast-forward sound in payload')
                check(result.SerializeToString()==client_message(playlist).SerializeToString(),'all other fields intact')
                check(base_video(playlist).SerializeToString()==pristine,'no changes to source playlist')
                check(d._video_counts==dict(received=stats['received']+1,picture=stats['picture']+int(distortion>1),
                                           audio=stats['audio']+int(mute>1)),'independent picture and sound counters')
unrelated=screen(2,99)
unrelated.set_video_clips([ClipKey(20)])
plist=unrelated.owner.video_playlist
check(transmitted(plist).SerializeToString()==base_video(plist).SerializeToString(),'unknown display ignored')
phase('independent sound, picture, optional replacement, original mute and projection')
for screen_mode in (0,1):
    for threshold in (0,1,2,3,5):
        for mode in (0,1,2,3,5):
            g._clock_speed=mode
            before=(int(g.now()),g.current_clock_speed_scale())
            monitor=screen(threshold,screen_mode)
            for i in range(3):
                if i==0:
                    monitor.set_video_clips([ClipKey(31)],True)
                elif i==1:
                    monitor.add_video_clips([ClipKey(33)],False)
                else:
                    monitor.speed_audio_clip_replacement=None
                    monitor.set_video_clips([ClipKey(35)],True,True)
                playlist=monitor.owner.video_playlist
                expected=client_message(playlist)
                actual=transmitted(playlist)
                check(actual.SerializeToString()==expected.SerializeToString(),'all wire fields, including sound and overlay')
                check(playlist.distortion_speed==threshold and monitor.distortion_speed==threshold,'no change to object or playlist')
                check(actual.distortion_speed==(0 if threshold>1 else threshold),'fast forward only')
                check(actual.mute_speed==0 and not actual.HasField('speed_audio_clip_replacement'),'no mute or static after clip update')
                check([x.instance for x in actual.clip_keys]==[[31],[31,33],[35]][i],'untouched clips')
            check(monitor.owner.resent==1,'exactly one append and no forced restarts')
            check((int(g.now()),g.current_clock_speed_scale())==before,'clock unchanged by screen')
g._clock_speed=1
tv.set_video_clips([ClipKey(19)],True)
sent_at_normal=transmitted(tv.owner.video_playlist)
for mode in (2,3,5,0,1,3,2,1):
    g._clock_speed=mode
    check(sent_at_normal.distortion_speed==0,'no fast filter on a playlist opened at 1x')
    check(sent_at_normal.mute_speed==0 and not sent_at_normal.HasField('speed_audio_clip_replacement'),'no fast mute on a playlist opened at 1x')
    check(transmitted(tv.owner.video_playlist).SerializeToString()==sent_at_normal.SerializeToString(),'no playlist rewrites on speed change')
for key in (0x6235ef26af73e7dc,0x661fa0711fde2827,0xc2ad4110e74bb6e5,0xf13a0e5abf5381f9):
    for threshold in (0,2):
        monitor=screen(threshold)
        monitor.set_video_clips([ClipKey(key)],True)
        actual=transmitted(monitor.owner.video_playlist)
        check(actual.clip_keys[0].instance==key and actual.final_loop,'PC clip and loop')
        check(actual.distortion_speed==0 and actual.mute_speed==0,'PC screen with fast-forward audio fix')
check(all(0<d._video_counts[k]<d._video_counts['received'] for k in ('audio','picture')) and not d._warnings,'audio and picture paths active')
before_empty=d._video_counts.copy()
monitor.set_video_clips()
check(len(transmitted(monitor.owner.video_playlist).clip_keys)==0 and d._video_counts==before_empty,'empty screen does not count')
check(transmitted(monitor.owner.video_playlist).SerializeToString()==base_video(monitor.owner.video_playlist).SerializeToString(),'stop playback unmodified')
phase('screen, projection, channel change, append, loop and serialized protocol')
d.status()
check(any('ATIVO EM TODAS AS PARTIDAS' in line and '48.00' in line for line in commands_out),'global status')
check(any('LongerDaysMod v1.2' in line for line in commands_out),'new name and version')
check(any('Imagem ajustada:' in line and 'Audio ajustado: '+str(d._video_counts['audio']) in line for line in commands_out),'video and audio status')
msg=N(clip_keys=[1],distortion_speed=2)
hook=d._clear_video(lambda obj:msg)
check(hook(tv.owner.video_playlist).distortion_speed==0 and 'audio de video' in d._warnings,'optional audio failure leaves picture working')
del msg.distortion_speed
msg.mute_speed=2
msg.HasField=lambda key:False
check(hook(tv.owner.video_playlist).mute_speed==0 and 'telas' in d._warnings,'optional video failure leaves audio working')
gsm.stop_services()
check(VideoPlaylist.get_protocol_msg is base_video,'restore playlist method')
check(transmitted(tv.owner.video_playlist).distortion_speed==2,'restore normal client instructions')
check(transmitted(tv.owner.video_playlist).SerializeToString()==base_video(tv.owner.video_playlist).SerializeToString(),'restore mute and sound replacement on shutdown')
gsm.start_services(Save('   d48 Teste',320000))
check(d._active(),d._reason)
check(int(g.now())==320000,'honors existing raw tick')
check(sent[-1]=='clock._set_milliseconds_per_sim_second 25','client unit')
check(dt.sim_ticks_per_day()==2160000,'day units')
for mode,expected in ((0,0),(1,.75),(2,2.25),(3,5.25),(4,10),(5,27)):
    close(g._clock_speed_to_scale(mode),expected,'speed')
check(advance(2880000)-320000==dt.sim_ticks_per_day(),'mod day 48 min')
g._clock_speed=0
still=int(g.now())
g.tick_game_clock(2880900)
check(still==int(g.now()),'pause')
g._clock_speed=1
g.tick_game_clock(2881900)
check(int(g.now())-still==750,'resume')
phase('real clock code, complete days, pauses + other speeds')
saved=Save('D48 Vini')
ts.sim_now=g.now()
g.save(None,saved)
check(saved.gameplay_data.world_game_time==int(g.now()),'save')
game=g
gsm.service_manager.allow_shutdown=False
gsm.stop_services()
gsm.start_services(Save('carga de viagem'))
check(d._active() and g is game and len(d._hooks)==11,'travel no double hook')
gsm.service_manager.allow_shutdown=True
gsm.stop_services()
check(dt.REAL_MILLISECONDS_PER_SIM_SECOND==25 and len(d._hooks)==0,'restore')
gsm.start_services(saved)
check(int(g.now())==int(game.now()) and d._active(),'reload tagged')
phase('isolated save/load + lot switch')
check(not any(d._video_counts.values()),'screen counters reset each session')
check(transmitted(tv.owner.video_playlist).distortion_speed==0,'clear filter after travel and reload')
check(transmitted(tv.owner.video_playlist).mute_speed==0,'clear fast-forward mute after travel and reload')
act=Interaction()
def timed(cls,owner,mins):
    cond=cls()
    cond._interval=mins
    cond._satisfy=lambda:None
    cond._satisfied=False
    cond.attach_to_owner(owner,None)
    return cond
for cls in (TimeBasedCondition,TimedEventCondition):
    for minutes in (1,2,3,5,7.5,8,10,20,45,60,120,750):
        obj=timed(cls,act,minutes)
        original=minutes*1.5
        close(obj._handle.span.in_real_world_seconds()/.75,original,'real time',.0011)
        close(obj.get_time_until_satisfy(act)[0],obj._handle.span.in_minutes(),'display duration matches actual alarm')
        check(obj._interval==minutes,'untouched original interval')
        span=obj._handle.span.in_ticks()
        if cls==TimedEventCondition:obj.handle_event(None,None,None)
        else:obj.set_alarm()
        check(span==obj._handle.span.in_ticks(),'no double scaling on reset')
for cls,who in ((TimeBasedCondition,N()),(TimeBasedCondition,CareerSuperInteraction()),
                (WakeupCondition,act),(DaytimeStateChangeCondition,act)):
    close(timed(cls,who,60)._handle.span.in_minutes(),60,'schedule preserved')
phase('timed conditions, resets, progress bar, calendar exceptions')
for cls in (TimeBasedCondition,TimedEventCondition):
    for minutes in (.05,.3,1,1.05,1.2,2,3,4,7.75,10,90,600):
        cond=timed(cls,act,minutes)
        total=cond._handle.span.in_ticks()
        for remaining in (total+1,total,total//2,1,0,-1):
            cond._handle.span=TimeSpan(remaining)
            fraction,rate=display(cond)
            close(fraction,1.0-min(total,max(0,remaining))/total,'progress precision')
            close(rate,1500/total,'progress rate')
            check(remaining<=0 or fraction<1,'no premature completion')
        cond._handle=None
        check(display(cond)==(None,None),'missing alarm')
        cond._satisfied=True
        close(display(cond)[0],1,'completed, removed alarm')
brief=timed(TimeBasedCondition,act,2)
brief._handle.span=TimeSpan(brief._handle.span.in_ticks()-825)
close(display(brief)[0],1.1/3,'regression 1.1s out of 3s')
phase('fractional progress, missing and completed alarms')
def element(who,cls=PeriodicStatisticChangeElement):
    return cls(who,[],N(actions=[],alarm_interval=5),False,False,False,None)
for cls in (PeriodicStatisticChangeElement,ProgressiveStatisticChangeElement):
    p=element(act,cls)
    close(p._alarm_interval,3.75,'pulses')
    for x in (0.311,0.20835,5.6,4,-2.5,0):
        stats={}
        p._add_participant_and_mod_to_dict('sim','stat',x,stats)
        close(stats['sim']['stat']*.75,x,'rate')
    other=element(CareerSuperInteraction(),cls)
    close(other._alarm_interval,5,'career pulse')
    otherstats={}
    other._add_participant_and_mod_to_dict('sim','energy',3,otherstats)
    close(otherstats['sim']['energy'],3,'career rates')
for kind,want in [(0,3.75),(1,5)]:
    timing=N(timing=kind,criticality=0,xevt_id=0,supports_failsafe=False,offset_time=5)
    offset=XevtTriggeredElement(act,timing=timing,sequence=None)
    close(offset.offset_time,want,'Xevt offset')
    check(timing.offset_time==5,'tuning unmodified')
phase('periodic, continuous, progressive accumulator, offsets')
load(PeriodicStatisticChangeElement,'interactions/utils/statistic_element','_add_operation_if_valid _start_statistic_gains _do_gain')
PeriodicStatisticChangeElement._add_operation_if_valid.__defaults__=(False,)
load(ProgressiveStatisticChangeElement,'interactions/utils/statistic_element','__init__')
class Participant:
    is_sim=True
    def get_stat_instance(self,*args,**kwargs):return N(stat_type='work')
actor=Participant()
act.get_participant=lambda subject:actor
act.get_participants=lambda subject:[actor]
act.is_super=True
act.aditional_instance_ops=[]
act.send_current_progress=lambda **kw:None
ParticipantType=N(Actor='Actor')
snippets=N(SnippetInstanceMetaclass=type)
PeriodicStatisticBehavior=N(APPLY_AT_INTERVAL_ONLY=3,RETEST_ON_INTERVAL=4)
class DynamicSkillLootOp:pass
class StatisticChangeOp:
    def __init__(self,amount,subject,stat,**kw):
        self.amount=amount
        self.subject=subject
        self.stat=stat
        self.periodic_change_behavior=1
    def test_resolver(self,r):return True
    def get_stat(self,inter):return NStat
    def get_value(self,**kw):return self.amount
class NStat:continuous=True
StatisticChangeHelper=lambda *a:N(apply=lambda:None)
PeriodicStatisticChangeElement._end_statistic_gains=lambda self:None
def fake_mods(self,mods,*a):
    if mods:self.test_mods=mods
PeriodicStatisticChangeElement._create_and_add_autonomy_modifier=fake_mods
alarms.add_alarm=lambda owner,span,callback,**kw:Alarm(owner,span,callback)
for duration in (5,330,750):
    prog=ProgressiveStatisticChangeElement(act,additional_operations=[],subject='Actor',
        advertise=False,goal_value=N(stat='work',get_maximum_change=lambda st:100,get_goal_value=lambda st:100),
        goal_completion_time=N(get_maximum_running_time=lambda a:duration),goal_exit_condition=None,
        suppress_skill_bars=False,show_while_routing=False,sequence=None)
    check(prog._start_statistic_gains(),'progressive started')
    close(100/prog.test_mods[actor][NStat]*2,duration*1.5,'progressive goal no stacking')
    check(not prog._operations_on_alarm,'no duplication')
    close(prog._alarm_handle.span.in_real_world_seconds()/.75,7.5,'pulse timing')
one=StatisticChangeOp(5.6,'Actor','hygiene')
two=StatisticChangeOp(3,'Actor','one_shot')
two.periodic_change_behavior=3
both=PeriodicStatisticChangeElement(act,[one,two],None,False,False,False,None)
check(both._start_statistic_gains(),'start mixed gains')
close(both.test_mods[actor][NStat],5.6*4/3,'continuous and periodic split')
check(both._operations_on_alarm==[two] and two.amount==3,'unchanged discrete amount')
phase('progressive constructor, goals and actual tick scheduling')
sim=Sim()
prior=ts.sim_now+clock.interval_in_sim_minutes(80)
sim._mixers_locked_out['early']=prior
for dur in (1,10,20):
    rng=N(random_float=lambda:dur)
    mix=N(lock_out_time_initial=rng,lock_out_time=N(interval=rng,target_based_lock_out=False),
          target=None,affordance='eat',lock_out_affordances=[])
    sim.set_sub_action_lockout(mix,initial_lockout=True)
    close((sim._mixers_locked_out['eat']-ts.sim_now).in_minutes(),dur*.75,'initial lockout')
    sim.set_sub_action_lockout(mix)
    close((sim._mixers_locked_out['eat']-ts.sim_now).in_minutes(),dur*.75,'lockout')
    check(sim._mixers_locked_out['early'] is prior,'unrelated deadline')
check(clock.interval_in_real_seconds(10).in_ticks()==10000,'native intervals not retimed')
def effective(span):
    return span.in_real_world_seconds()/g.current_clock_speed_scale()
hole=RabbitHole()
hole.set_expiration_alarm(None)
close(effective(hole.alarm_handle.span),15,'offscreen new')
hole.alarm_handle.span=TimeSpan(4912)
hole.set_expiration_alarm(None)
check(hole.alarm_handle.span.in_ticks()==4912,'offscreen rearm')
hole.alarm_handle=None
hole.time_remaining_on_load=TimeSpan(2738)
hole.set_expiration_alarm(None)
check(hole.alarm_handle.span.in_ticks()==2738,'offscreen reload')
check(RabbitHole(None)._get_duration() is None,'no offscreen timer')
check(RabbitHole(0)._get_duration().in_ticks()==0,'zero time')
by_uid=RabbitHole()
by_uid._career_uid=776
by_affordance=RabbitHole()
by_affordance._selected_affordance_for_sim[11]=CareerSuperInteraction
for protected in [CareerRabbitHole(),by_uid,by_affordance]:
    close(protected._get_duration().in_minutes(),10,'career outside')
adv=Adventure()
for who,seconds in ((act,15),(CareerSuperInteraction(),20),(None,20)):
    adv.interaction=who
    adv.queue_adventure_moment(7)
    close(effective(adv._alarm_handle.span),seconds,'adventure')
close(effective(adventure.add_alarm(None,clock.interval_in_sim_minutes(10),None).span),20,'other alarms')
check(all(d._counts.values()) and all(d._video_counts.values()) and not d._warnings,'all eight paths')
audition=Interaction()
audition.guid64=197611
audition_hole=RabbitHole()
audition_hole.guid64=197610
close(audition_hole._get_duration().in_minutes(),10,'scheduled audition')
for parent in (audition,CareerSuperInteraction()):
    child=Interaction()
    child.super_interaction=parent
    mix.super_interaction=parent
    sim.set_sub_action_lockout(mix)
    close((sim._mixers_locked_out['eat']-ts.sim_now).in_minutes(),dur,'scheduled mixer')
    for protected in (parent,child):
        close(timed(TimeBasedCondition,protected,12)._handle.span.in_minutes(),12,'appointment timer')
        close(element(protected)._alarm_interval,5,'appointment pulse')
        linked=RabbitHole()
        linked._selected_affordance_for_sim[11]=protected
        close(linked._get_duration().in_minutes(),10,'appointment linked to parent')
phase('mixer deadlines and scheduled career activities')
asset=(object(),)
for mode,divisor in [(1,1),(2,3),(3,7),(5,36)]:
    g._clock_speed=mode
    clip=AnimationSleepElement(10,2,0,True,asset)
    check(clip._arbs is asset,'original request objects')
    check(anim_delays(clip)==[10/divisor,2/divisor],'animation delays')
    clip=AnimationSleepElement(1.2,0,0.4,arbs=asset)
    for delay,nominal in zip(anim_delays(clip,True),[1.2,0.4,0.4,0.4]):
        close(delay,nominal/divisor,'repeat until soft stop',.0014)
g._clock_speed=1
check(AnimationSleepElement(7,0,0)._duration_must_run==7,'no request')
check(AnimationSleepElement(0,0,.001,arbs=asset)._duration_repeat==.001,'keep one tick')
check(AnimationSleepElement(0,0,0,arbs=asset)._duration_must_run==0,'zero')
d.animations()
check(AnimationSleepElement(10,0,0,arbs=asset)._duration_must_run==10,'animation opt out')
check(g.current_clock_speed_scale()==.75 and dt.sim_ticks_per_day()==2160000,'opt out leaves calendar alone')
d.animations()
check(AnimationSleepElement(10,0,0,arbs=asset)._duration_must_run==7.5,'opt in')
phase('animation waits, optional time, repeated cycles and opt out')
d.status()
check(any('48.00' in line for line in commands_out),'status')
seq=iter([10,130])
d.time=N(monotonic=lambda:next(seq))
d.measure()
advance(120000,step=19)
d.measure()
check('48.00' in commands_out[-1] and '60.00' in commands_out[-1],'clock measurement output')
print(commands_out[-4:])
for mode in (0,2,3,5):
    seq=iter([0,150])
    d.measure()
    services.server_clock_service=lambda:N(ticks=lambda:199000+mode)
    g._update_time_spent_in_speed(1)
    g._clock_speed=mode
    services.server_clock_service=lambda:N(ticks=lambda:229000+mode)
    g._update_time_spent_in_speed(mode)
    g._clock_speed=1
    d.measure()
    check('cancelada' in commands_out[-1] and d._watch is None,'interrupted clock sample')
services.server_clock_service=lambda:N(ticks=lambda:0)
gsm.stop_services()
start(Save('Original'))
check(adventure.add_alarm is add_alarm,'restore adventure alias')
close(effective(RabbitHole()._get_duration()),15,'restore offscreen')
check(dt.REAL_MILLISECONDS_PER_SIM_SECOND==25 and not d._active(),'switch to normal')
check(element(act)._alarm_interval==5,'no change after teardown')
check(anim_delays(AnimationSleepElement(10,2,0,arbs=asset))==[10,2],'native baseline animation')
stop()
dt.REAL_MILLISECONDS_PER_SIM_SECOND=40
gsm.start_services(saved)
check(dt.REAL_MILLISECONDS_PER_SIM_SECOND==40 and not d._active(),'respect custom clock')
gsm.stop_services()
dt.REAL_MILLISECONDS_PER_SIM_SECOND=25
missing=Sim.set_sub_action_lockout
del Sim.set_sub_action_lockout
gsm.start_services(saved)
check(not d._active() and GameClock._clock_speed_to_scale is ref and dt.REAL_MILLISECONDS_PER_SIM_SECOND==25,'partial failure')
gsm.stop_services()
Sim.set_sub_action_lockout=missing
for i in range(6):
    gsm.start_services(saved)
    check(len(d._hooks)==11 and d._active(),'reattach')
    gsm.stop_services()
    check(len(d._hooks)==0 and dt.REAL_MILLISECONDS_PER_SIM_SECOND==25,'shutdown restoration')
phase('diagnostics, conflicts, fallback and six reloads')
save_ref=GameClock.save
def copy_slot(name,slot_id):
    record=Save(name)
    record.slot_id=slot_id
    ts.sim_now=g.now()
    g.save(None,record)
    check(record.slot_id==slot_id and record.gameplay_data.world_game_time==int(g.now()),'unchanged raw save')
    return record
dtmethod(dt,'create_date_and_time')
old_start_time=GameClock.NEW_GAME_START_TIME
GameClock.NEW_GAME_START_TIME=staticmethod(lambda:dt.create_date_and_time(0,8,0))
gsm.start_services(None)
check(int(g.now())==8*3600*25,'new game start configured in native units')
check(advance(120000)==9*3600*25,'new game reaches 09:00 in 120s')
gsm.stop_services()
GameClock.NEW_GAME_START_TIME=staticmethod(old_start_time)
class NoName:
    @property
    def slot_name(self):
        raise AssertionError('mod inspected the name')
    def HasField(self,field):return False

for source in [None, NoName(), Save(''), Save('  '), Save('Controle'), Save('D48'), Save('Familia 42')]:
    gsm.start_services(save_slot_data=source)
    check(d._active() and len(d._hooks)==11,'new game or arbitrary name')
    check(advance(2880000)==dt.sim_ticks_per_day(),'48 min regardless of slot')
    check(GameClock.save is save_ref and not d._warnings,'no save hook')
    gsm.stop_services()
    check(GameClock._clock_speed_to_scale is ref and dt.REAL_MILLISECONDS_PER_SIM_SECOND==25,'return to menu')
for label in ('D48 Comparacao','Controle Comparacao'):
    gsm.start_services(Save(label,963133))
    check(d._active() and int(g.now())==963133,'same starting time')
    check(dt.REAL_MILLISECONDS_PER_SIM_SECOND==25,'same time unit')
    clone=copy_slot('Copia',7)
    check(clone.slot_name=='Copia','leave copied name alone')
    gsm.stop_services()
for i in range(25):
    gsm.start_services(clone)
    check(d._active() and int(g.now())==963133,'copy reload with same epoch')
    check(GameClock.save is save_ref and dt.REAL_MILLISECONDS_PER_SIM_SECOND==25,'restore and retain units')
    label=['Nova partida', 'D48 Teste','', '  familia  ', 'Caf\u00e9 \U0001F31E'][i%5]
    clone=copy_slot(label,clone.slot_id)
    check(clone.slot_name==label,'arbitrary new name')
    gsm.stop_services()
phase('global activation without names + 25 reloads and renames')
hold=adventure.add_alarm
del adventure.add_alarm
gsm.start_services(saved)
check(d._active() and 'aventuras' in d._warnings,'optional hook fallback')
gsm.stop_services()
adventure.add_alarm=hold
del VideoPlaylist.get_protocol_msg
gsm.start_services(saved)
check(d._active() and 'telas' in d._warnings,'optional video fallback')
d.status()
check(any('Nao foi possivel confirmar o ajuste de video' in line for line in commands_out),'honest video status when absent')
gsm.stop_services()
VideoPlaylist.get_protocol_msg=base_video
for mode,fac in [(1,1),(2,3),(3,7),(5,36)]:
    runs=[]
    for label in ('Vanilla','Controle','D48 Teste'):
        if label=='Vanilla':
            start(Save(label))
        else:
            gsm.start_services(Save(label))
        check(d._active()==(label!='Vanilla'),'active regardless of prefix')
        g._clock_speed=mode
        ms=(2160000 if label=='Vanilla' else 2880000)/fac
        check(abs(advance(round(ms),step=31)-dt.sim_ticks_per_day())<=fac,'full day all speeds')
        print(label,'mode',mode,'day',round(ms/1000,4),'s')
        adv.interaction=act
        adv.queue_adventure_moment(8)
        runs.append([effective(timed(c,act,m)._handle.span)
                     for c in (TimeBasedCondition,TimedEventCondition)
                     for m in (.01,.1234,.75,1,1.2,2,3.5,4,5,20,100.25,500,1500)]
                    +[effective(RabbitHole(m)._get_duration()) for m in (1,2,10,60)]
                    +[effective(adv._alarm_handle.span)])
        if label=='Vanilla': stop()
        else: gsm.stop_services()
    for a,b,c in zip(*runs):
        close(a,b,'duration across clock modes',.0011)
        close(b,c,'duration identical with and without prefix')
gsm.start_services(Save('D48 Teste',963133))
prng=random.Random(20261220)
expected_delta=wall_ms=0
for i in range(50000):
    g._clock_speed=mode=prng.choice((0,1,2,3,5))
    millis=prng.randint(1,210)
    wall_ms+=millis
    expected_delta+=millis*{0:0,1:1,2:3,3:7,5:36}[mode]*75
    g.tick_game_clock(wall_ms)
    assert abs((int(g.now())-963133)*100-expected_delta)<=50
gsm.stop_services()
print('50000 variable time steps and speed changes, error <= 0.5 tick')
print('TOTAL',checks,'checks,',len(loaded),'bound EA methods; no live game.')

