# -*- coding: utf-8 -*-
"""LongerDaysMod para The Sims 4. Ativacao automatica em todas as partidas.
Os ajustes duram uma sessao. Nenhuma leitura de nomes ou gravacao em saves.
"""
import functools
import math
import time
import sims4.commands as commands

VERSION = '1.2'
BASE = 25
TARGET = 48
# As agendas semanais e os horários de despertar já foram carregados quando
# game_services inicia. Mantenha a mesma unidade em todo o jogo, até no menu.
# 86.400 segundos Sim x 25 ms / 0,75 = 2.880.000 ms reais em 1x.
SCALE = BASE * 86400.0 / (TARGET * 60000.0)
DURATION = SCALE
RATE = 1.0 / DURATION
_animation_waits = True
_animation_count = 0
# A audição de ator é agendada pelo calendário, mas não herda as classes
# de carreira. IDs do compromisso e da interação em Rumo à Fama.
_AUDITION_HOLE = 197610
_AUDITION_ACTION = 197611
_COUNTERS = ('tempos', 'taxas', 'pulsos', 'pausas', 'atrasos', 'fora de cena', 'aventuras')
_counts = dict.fromkeys(_COUNTERS, 0)
_video_counts = {'received': 0, 'picture': 0, 'audio': 0}
_warnings = set()
_hooks = []
_owned = False
_reason = 'Aguardando uma partida.'
_watch = None
_dt = None
_modes = ()
_interaction = None
_timed_types = ()
_career = ()


def _active():
    return _owned and _dt.REAL_MILLISECONDS_PER_SIM_SECOND == BASE


def _action(value):
    if value is None:
        return False
    # Uma interação secundária pode pertencer a uma jornada de trabalho.
    for owner in (value, getattr(value, 'super_interaction', None)):
        if (isinstance(owner, _career) or getattr(owner, 'guid64', None) == _AUDITION_ACTION
                or (isinstance(owner, type) and issubclass(owner, _career))):
            return False
    return True


def _watch_clock(original):
    @functools.wraps(original)
    def scaled(self, clock_speed):
        value = original(self, clock_speed)
        if _active() and clock_speed in _modes and isinstance(value, (float, int)):
            return value * SCALE
        return value
    return scaled


def _clear_video(original):
    # A lista pode ser enviada em 1x e continuar tocando em 2 ou 3.
    # O cliente aplica o limiar ao mudar a velocidade, sem nova mensagem.
    # O padrão do VideoComponent é PAUSED para ambos os limiares.
    # O cliente continua silenciando a pausa por conta própria.
    from clock import ClockSpeedMode
    from objects.components.video import VideoDisplayType
    screens = (VideoDisplayType.NORMAL, VideoDisplayType.LIGHT_OVERLAY)
    disabled = int(ClockSpeedMode.PAUSED)
    normal = int(ClockSpeedMode.NORMAL)

    @functools.wraps(original)
    def video_message(self, *args, **kwargs):
        msg = original(self, *args, **kwargs)
        if (not _active() or getattr(self, 'display_type', None) not in screens
                or not getattr(msg, 'clip_keys', None)):
            return msg
        # Alterar apenas a mensagem. A lista original pode ser reenviada
        # após trocar o canal, anexar um clipe ou carregar outro lote.
        _video_counts['received'] += 1
        try:
            if msg.distortion_speed > normal:
                msg.distortion_speed = disabled
                _video_counts['picture'] += 1
        except (AttributeError, TypeError, ValueError, OverflowError):
            _warnings.add('telas')
        # O som e a imagem têm limiares independentes. Não ativar áudio
        # que já estava mudo em 1x. Remover também o ruído de substituição
        # associado ao avanço rápido, sem tocar no volume do usuário.
        try:
            if msg.mute_speed > normal:
                msg.mute_speed = disabled
                if msg.HasField('speed_audio_clip_replacement'):
                    msg.ClearField('speed_audio_clip_replacement')
                _video_counts['audio'] += 1
        except (AttributeError, TypeError, ValueError, OverflowError):
            _warnings.add('audio de video')
        return msg
    return video_message


def _positive(value):
    return type(value) in (int, float) and value > 0 and math.isfinite(value)


def _animation_timing(original):
    # O jogo converte estas esperas em ticks da simulação mesmo quando
    # a duração do clipe foi informada em segundos reais. A compensação
    # é local ao elemento. Não alterar o ARB nem o relógio de tempo real.
    @functools.wraps(original)
    def init(self, duration_must_run, duration_interrupt, duration_repeat,
             enable_optional_sleep_time=True, arbs=()):
        global _animation_count
        times = (duration_must_run, duration_interrupt, duration_repeat)
        if (_animation_waits and _active() and arbs
                and all(t == 0 or _positive(t) for t in times)
                and any(times)):
            # Não criar esperas de zero ticks em ciclos de repetição.
            times = tuple(max(0.001, t * DURATION) if t >= 0.001 else t for t in times)
            _animation_count += 1
        return original(self, *times, enable_optional_sleep_time=enable_optional_sleep_time, arbs=arbs)
    return init


def _timed_interval(condition):
    if not _active() or type(condition) not in _timed_types:
        return None
    owner = getattr(condition, '_owner', None)
    if not isinstance(owner, _interaction) or not _action(owner):
        return None
    minutes = getattr(condition, '_interval', None)
    return minutes * DURATION if _positive(minutes) else None


def _timing(original):
    # O intervalo original também é usado em telemetria e em reagendamentos.
    # Não o encurte permanentemente nem aplique o fator duas vezes em resets.
    @functools.wraps(original)
    def timed(self, *args, **kwargs):
        # Os gatilhos de amanhecer e de despertar antes de um compromisso
        # também herdam desta classe. Esses horários precisam ficar intactos.
        adjusted = _timed_interval(self)
        if adjusted is None:
            return original(self, *args, **kwargs)
        initial = self._interval
        try:
            self._interval = adjusted
        except (AttributeError, TypeError):
            _warnings.add('tempos')
            return original(self, *args, **kwargs)
        try:
            result = original(self, *args, **kwargs)
            _counts['tempos'] += 1
            return result
        finally:
            self._interval = initial
    return timed


def _progress(original):
    # O alarme tem precisão de um tick. Arredondar os minutos para baixo
    # faria a barra desaparecer ou indicar 100% antes do vencimento.
    @functools.wraps(original)
    def progress(self, *args, **kwargs):
        minutes = _timed_interval(self)
        if minutes is None:
            return original(self, *args, **kwargs)
        try:
            import clock
            total = clock.interval_in_sim_minutes(minutes).in_ticks()
            if total <= 0:
                return None, None, None
            if getattr(self, '_satisfied', False):
                left = 0
            else:
                alarm = getattr(self, '_handle', None)
                if alarm is None:
                    return None, None, None
                left = alarm.get_remaining_time().in_ticks()
            done = 1.0 - min(total, max(0, left)) / total
            actual = total / (60.0 * BASE)
            return actual, done, 1.0 / actual
        except (AttributeError, TypeError, ValueError, ArithmeticError):
            _warnings.add('progresso')
            return None, None, None
    return progress


def _shorter(span, counter):
    if isinstance(span, _dt.TimeSpan) and span.in_ticks() > 1:
        # Só é chamado ao gerar uma nova duração.
        result = span * DURATION
        _counts[counter] += 1
        return result
    return span


def _offscreen(original):
    from rabbit_hole.career_rabbit_hole import CareerRabbitHole

    @functools.wraps(original)
    def duration(self, *args, **kwargs):
        span = original(self, *args, **kwargs)
        # _get_duration calcula apenas uma nova duração. A EA trata
        # alarmes já ativos e tempo restante de uma carga separadamente.
        if (not _active() or span is None or isinstance(self, CareerRabbitHole)
                or getattr(self, '_career_uid', None) is not None
                or getattr(self, 'guid64', None) == _AUDITION_HOLE):
            return span
        selected = getattr(self, '_selected_affordance_for_sim', None)
        if hasattr(selected, 'get'):
            action = selected.get(getattr(self, 'sim_id', None))
            if action is not None and not _action(action):
                return span
        return _shorter(span, 'fora de cena')
    return duration


def _adventure_alarm(original):
    from interactions.utils.adventure import Adventure

    @functools.wraps(original)
    def schedule(owner, time_span, *args, **kwargs):
        if (_active() and isinstance(owner, Adventure)
                and _action(getattr(owner, 'interaction', None))):
            time_span = _shorter(time_span, 'aventuras')
        return original(owner, time_span, *args, **kwargs)
    return schedule


def _rates(original):
    # A mesma função trata mudanças positivas e negativas e as metas
    # progressivas. Não tocar a meta ou a taxa de decaimento ambiental.
    @functools.wraps(original)
    def rates(self, participant, stat, mod_per_sec, mods_by_participant_dict):
        if _active() and _action(getattr(self, '_interaction', None)):
            if type(mod_per_sec) in (int, float) and mod_per_sec:
                mod_per_sec *= RATE
                _counts['taxas'] += 1
        return original(self, participant, stat, mod_per_sec, mods_by_participant_dict)
    return rates


def _pulses(original):
    # As operações discretas usam o alarme em lugar da taxa contínua.
    @functools.wraps(original)
    def pulses(self, *args, **kwargs):
        result = original(self, *args, **kwargs)
        if _active() and _action(getattr(self, '_interaction', None)):
            interval = getattr(self, '_alarm_interval', None)
            if _positive(interval):
                try:
                    self._alarm_interval = interval * DURATION
                    _counts['pulsos'] += 1
                except (AttributeError, TypeError):
                    _warnings.add('pulsos')
        return result
    return pulses


def _offsets(original):
    @functools.wraps(original)
    def offsets(self, *args, **kwargs):
        result = original(self, *args, **kwargs)
        if _active() and _action(getattr(self, 'interaction', None)):
            offset = getattr(self, 'offset_time', None)
            if _positive(offset) and getattr(self, 'timing', None) == self.AT_BEGINNING:
                try:
                    self.offset_time = offset * DURATION
                    _counts['atrasos'] += 1
                except (AttributeError, TypeError):
                    _warnings.add('atrasos')
        return result
    return offsets


def _mixers(original):
    @functools.wraps(original)
    def lockout(self, *args, **kwargs):
        mixer = args[0] if args else kwargs.get('mixer_interaction')
        if not _active() or not _action(mixer):
            return original(self, *args, **kwargs)
        timers = getattr(self, '_mixers_locked_out', None)
        if not isinstance(timers, dict):
            _warnings.add('pausas')
            return original(self, *args, **kwargs)
        before = timers.copy()
        result = original(self, *args, **kwargs)
        # Só os prazos recém-definidos. Não renovar intervalos anteriores.
        try:
            import services
            now = services.time_service().sim_now
            for key, deadline in tuple(timers.items()):
                if deadline is not before.get(key) and deadline > now:
                    timers[key] = now + (deadline - now) * DURATION
                    _counts['pausas'] += 1
        except (AttributeError, TypeError, ValueError, ArithmeticError):
            _warnings.add('pausas')
        return result
    return lockout


def _restore():
    global _owned, _watch
    _watch = None
    _owned = False
    while _hooks:
        obj, key, saved, replacement = _hooks.pop()
        if getattr(obj, key, None) is replacement:
            setattr(obj, key, saved)


def _install():
    global _owned, _dt, _modes, _interaction, _reason, _timed_types, _career
    import date_and_time
    import clock
    from interactions.base.interaction import Interaction
    from statistics.statistic_conditions import TimeBasedCondition, TimedEventCondition
    from interactions.utils.statistic_element import PeriodicStatisticChangeElement
    from interactions.utils.interaction_elements import XevtTriggeredElement
    from sims.sim import Sim
    from careers.career_interactions import CareerSuperInteraction
    _dt = date_and_time
    if (_dt.REAL_MILLISECONDS_PER_SIM_SECOND != BASE
            or _dt.TICKS_PER_REAL_WORLD_SECOND != 1000
            or clock.GameClock.NORMAL_SPEED_MULTIPLIER != 1):
        _reason = 'Outro ajuste de tempo detectado. Use o relogio padrao e recarregue.'
        return
    mode = clock.ClockSpeedMode
    _modes = (mode.NORMAL, mode.SPEED2, mode.SPEED3, mode.SUPER_SPEED3)
    _interaction = Interaction
    _timed_types = (TimeBasedCondition, TimedEventCondition)
    _career = CareerSuperInteraction
    plans = (
        (clock.GameClock, '_clock_speed_to_scale', _watch_clock),
        (TimeBasedCondition, 'set_alarm', _timing),
        (TimeBasedCondition, 'get_time_until_satisfy', _progress),
        (PeriodicStatisticChangeElement, '_add_participant_and_mod_to_dict', _rates),
        (PeriodicStatisticChangeElement, '__init__', _pulses),
        (XevtTriggeredElement, '__init__', _offsets),
        (Sim, 'set_sub_action_lockout', _mixers),
    )
    ready = []
    for obj, key, factory in plans:
        saved = getattr(obj, key)
        if not callable(saved) or getattr(saved, '_vini_d48', False):
            raise RuntimeError('Metodo indisponivel ou duplicado: ' + key)
        replacement = factory(saved)
        replacement._vini_d48 = True
        ready.append((obj, key, saved, replacement))
    # Recursos opcionais. Um pacote ausente não deve desligar o relógio.
    # Somente a referência de adventure é trocada, nunca alarms.add_alarm.
    for module, cls, key, factory, label in (
            ('rabbit_hole.rabbit_hole', 'RabbitHole', '_get_duration', _offscreen, 'fora de cena'),
            ('animation.animation_sleep_element', 'AnimationSleepElement', '__init__', _animation_timing, 'animacoes'),
            ('interactions.utils.adventure', None, 'add_alarm', _adventure_alarm, 'aventuras'),
            ('objects.components.video', 'VideoPlaylist', 'get_protocol_msg', _clear_video, 'telas')):
        try:
            obj = __import__(module, fromlist=[cls or key])
            if cls:
                obj = getattr(obj, cls)
            saved = getattr(obj, key)
            if not callable(saved) or getattr(saved, '_vini_d48', False):
                _warnings.add(label)
                continue
            replacement = factory(saved)
            replacement._vini_d48 = True
            ready.append((obj, key, saved, replacement))
        except (ImportError, AttributeError, TypeError):
            _warnings.add(label)
    for item in ready:
        obj, key, saved, replacement = item
        setattr(obj, key, replacement)
        _hooks.append(item)
    _owned = True
    _reason = 'Ativo'


def _setup_session():
    global _reason, _animation_waits, _animation_count
    _restore()
    _animation_count = 0
    _animation_waits = True
    _warnings.clear()
    _counts.update(dict.fromkeys(_COUNTERS, 0))
    _video_counts.update(dict.fromkeys(_video_counts, 0))
    _reason = 'Preparando o relogio.'
    try:
        _install()
    except Exception as exc:
        _restore()
        _reason = 'Inativo por incompatibilidade: {} {}'.format(type(exc).__name__, str(exc)[:100])


def _attach():
    global _reason
    import game_services
    start = game_services.start_services
    stop = game_services.stop_services
    if getattr(start, '_vini_d48', False) or getattr(stop, '_vini_d48', False):
        _reason = 'Instalacao duplicada. Deixe somente uma copia do mod.'
        return

    @functools.wraps(start)
    def begin(*args, **kwargs):
        global _watch
        _watch = None
        fresh = game_services.service_manager is None
        if fresh:
            _setup_session()
        try:
            return start(*args, **kwargs)
        except Exception:
            if fresh:
                _restore()
            raise

    @functools.wraps(stop)
    def end(*args, **kwargs):
        global _reason
        try:
            return stop(*args, **kwargs)
        finally:
            if game_services.service_manager is None:
                _restore()
                _reason = 'Aguardando uma partida.'
    begin._vini_d48 = end._vini_d48 = True
    game_services.start_services = begin
    game_services.stop_services = end


@commands.Command('longerdaysmod.status', 'dia48.status', command_type=commands.CommandType.Live)
def status(_connection=None):
    out = commands.CheatOutput(_connection)
    if not _active():
        msg = 'Conflito de relogio. Saia sem salvar.' if _owned else _reason
        out('LongerDaysMod v{} | {}'.format(VERSION, msg))
        return
    import services
    current = services.game_clock_service()
    if current is None:
        out('LongerDaysMod | Aguarde o carregamento do lote.')
        return
    speed = current._clock_speed_to_scale(_modes[0])
    minutes = _dt.sim_ticks_per_day() / (60000.0 * speed) if speed else 0.0
    other = any(getattr(obj, key, None) is not fn for obj, key, old, fn in _hooks)
    out('LongerDaysMod v{} | ATIVO EM TODAS AS PARTIDAS | Dia calculado em 1x: {:.2f} min'.format(VERSION, minutes))
    out('Calendario nativo | {} ticks por segundo Sim'.format(_dt.REAL_MILLISECONDS_PER_SIM_SECOND))
    if 'animacoes' not in _warnings:
        out('Esperas de animacao | Ajuste {} | Total: {}'.format(
            'ligado' if _animation_waits else 'desligado', _animation_count))
    out('Ajustes desde a carga: ' + ' | '.join(k+' '+str(_counts[k]) for k in _COUNTERS))
    video_ready = any(key == 'get_protocol_msg' and getattr(obj, key, None) is fn
                      for obj, key, old, fn in _hooks)
    if video_ready:
        out('TV e PC | Listas recebidas: {received} | Imagem ajustada: {picture} | Audio ajustado: {audio}'.format(**_video_counts))
    else:
        out('TV e PC | Nao foi possivel confirmar o ajuste de video e audio.')
    if other or abs(minutes - TARGET) > 0.01:
        out('Outro mod pode ter alterado o ritmo. Teste sem outros mods de tempo.')
    if _warnings:
        out('Cobertura parcial: ' + ', '.join(sorted(_warnings)))
    out('Use longerdaysmod.medir duas vezes para cronometrar um trecho da partida.')


@commands.Command('longerdaysmod.animacoes', command_type=commands.CommandType.Live)
def animations(_connection=None):
    global _animation_waits
    out = commands.CheatOutput(_connection)
    if not _active() or 'animacoes' in _warnings:
        out('Ajuste de animacoes indisponivel nesta sessao.')
        return
    _animation_waits = not _animation_waits
    out('Ajuste de esperas {} para novas animacoes nesta sessao.'.format(
        'ligado' if _animation_waits else 'desligado'))


@commands.Command('longerdaysmod.medir', 'dia48.medir', command_type=commands.CommandType.Live)
def measure(_connection=None):
    global _watch
    import services
    out = commands.CheatOutput(_connection)
    current = services.game_clock_service()
    if current is None:
        _watch = None
        out('Entre em um lote para medir.')
        return
    from clock import ClockSpeedMode
    if current.clock_speed != ClockSpeedMode.NORMAL:
        _watch = None
        out('Coloque na velocidade 1 e repita o comando.')
        return
    tick = current.now().absolute_ticks()
    now = time.monotonic()
    stamp = (id(current), getattr(current, '_last_speed_change_server_time', None),
             getattr(current, '_loading_monotonic_ticks', None))
    if _watch is None:
        _watch = (tick, now, stamp)
        out('Inicio. Mantenha 1x, sem pausar ou viajar. Apos 1 h Sim repita longerdaysmod.medir.')
        return
    import date_and_time
    start_tick, start_time, previous = _watch
    _watch = None
    if previous != stamp:
        out('Medicao cancelada por pausa, troca de velocidade ou viagem. Reinicie em 1x.')
        return
    span = (tick - start_tick) / (60.0 * date_and_time.REAL_MILLISECONDS_PER_SIM_SECOND)
    elapsed = now - start_time
    if span <= 0 or elapsed <= 0:
        out('Tempo insuficiente. Repita a medicao.')
        return
    out('{:.2f} min Sim em {:.2f} s reais. Dia projetado: {:.2f} min.'.format(
        span, elapsed, elapsed * 24.0 / span))
    if span < 30:
        out('Para reduzir a variacao, meca pelo menos 30 minutos Sim.')


try:
    _attach()
except Exception as _exc:
    _reason = 'Falha na inicializacao: {} {}'.format(type(_exc).__name__, str(_exc)[:100])
