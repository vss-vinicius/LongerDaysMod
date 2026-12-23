"""Offline schedule regression tests for LongerDaysMod (Python 3.7).
Run calendar37.py simulation.zip LongerDaysMod.ts4script test37.py.
Only the fixture definitions are shared with the action tests. All tuning
examples here are synthetic inputs. The scheduler, career, semester, sleep
and calendar calculations come from the supplied local game installation.
"""
import os
import sys

if len(sys.argv) != 4:
    raise SystemExit(__doc__)
archive, fixtures = map(os.path.abspath, sys.argv[2:])
sys.argv = sys.argv[:2]
with open(fixtures, encoding="utf-8-sig") as source:
    setup, marker, _ = source.read().partition("base_video=VideoPlaylist.get_protocol_msg")
if not marker:
    raise RuntimeError("Use a compatible test37.py from the same distribution")
exec(compile(setup, fixtures, "exec"))
sys.path.insert(0, archive)
import longerdaysmod as mod_under_test
if not os.path.normcase(mod_under_test.__file__).startswith(os.path.normcase(archive + os.sep)):
    raise RuntimeError("Loaded wrong archive")

# Supplement the game clock and service fixtures with the real methods
# relevant to dates, alarms, work schedules and the wake-up condition.
dt.DAYS_PER_WEEK = 7
dt.HOURS_PER_DAY = 24
dt.MINUTES_PER_HOUR = 60
dt.SECONDS_PER_WEEK = 604800
for name in ("create_date_and_time", "sim_ticks_per_week"):
    dtmethod(dt, name)
dt.create_date_and_time.__defaults__ = (0, 0, 0)
for name in ("absolute_seconds", "second", "minute", "hour", "day",
             "_ticks_in_week", "_ticks_in_day", "time_till_timespan_of_week",
             "time_of_next_week_time", "time_to_week_time", "time_till_next_day_time"):
    dtmethod(DateAndTime, "DateAndTime." + name)
DateAndTime.time_till_next_day_time.__defaults__ = (True,)
for name in ("__lt__", "__gt__", "__eq__", "__cmp__", "__add__", "__sub__"):
    dtmethod(TimeSpan, "TimeSpan." + name)
TimeSpan.ZERO = TimeSpan(0)
TimeSpan.ONE = TimeSpan(1)
bind(dt, "tunable_time", "date_and_time_from_hours_minutes")


class ScheduleEntry:
    pass


class WeeklySchedule:
    pass


class CareerBase:
    _work_scheduler_override = None
    requested_day_off = False


class AutonomyComponent:
    pass


class DegreeTracker:
    _start_of_term_handle = _end_of_term_handle = None
    _start_of_term_callback = _end_of_term_callback = None
    TERM_LENGTH = 5


Days = range(7)
AlarmData = collections.namedtuple("AlarmData", "start_time end_time entry random_start")
alarms.add_alarm = lambda owner, span, callback, cross_zone=False: Alarm(owner, span, callback)
logger = N(assert_log=lambda valid, msg, **kw: check(valid, msg))
load(ScheduleEntry, "scheduler", "__init__ get_start_and_end_times")
load(WeeklySchedule, "scheduler", "__init__ time_until_next_scheduled_event schedule_next_alarm "
     "_alarm_callback _early_warning_alarm_callback")
WeeklySchedule.time_until_next_scheduled_event.__defaults__ = (False, None)
load(CareerBase, "careers/career_base", "_get_work_scheduler get_next_work_time get_next_wakeup_time")
load(AutonomyComponent, "autonomy/autonomy_component", "get_time_until_next_wakeup")
load(WakeupCondition, "statistics/statistic_conditions", "attach_to_owner")
load(DegreeTracker, "sims/university/degree_tracker", "_setup_start_of_term_alarm _setup_end_of_term_alarm")

# Oracle based on elapsed Sim minutes in a week, independent of game conversions.
DAY = 1440
WEEK = 7 * DAY
WEEKDAYS = (1, 2, 3, 4, 5)
# Days, hour, minute, duration in minutes. Sunday is zero.
CASES = {
    "school": (WEEKDAYS, 8, 0, 420),
    "culinary": (WEEKDAYS, 9, 0, 480),
    "university": ((1, 3, 5), 11, 0, 85),
    "after_school": ((2, 4), 15, 45, 90),
    "night_shift": ((1, 3, 6), 22, 30, 480),
    "weekend": ((0, 6), 7, 0, 300),
    "midnight": ((0,), 0, 0, 60),
    "term_start": (WEEKDAYS, 8, 0, 60),
    "term_end": (WEEKDAYS, 18, 0, 60),
}
checks = 0


def check(ok, label):
    global checks
    if not ok:
        raise AssertionError(label)
    checks += 1


def entry(days, hour, minute, duration):
    value = ScheduleEntry.__new__(ScheduleEntry)
    value.days_available = {i: i in days for i in Days}
    value.duration = duration / 60.0
    value.start_time = dt.date_and_time_from_hours_minutes(hour, minute)
    value.schedule_shift_type = 0
    value.random_start = False
    value.__init__()
    return value


def tune():
    entries = {key: entry(*values) for key, values in CASES.items()}
    return entries, dt.date_and_time_from_hours_minutes(6, 0)


def weekly(item, notify=False):
    return WeeklySchedule([item], None, False, None, None, (lambda: None) if notify else None,
                          dt.create_time_span(hours=1), None, not notify, None, 0, False)


def at(minutes):
    return dt.create_date_and_time(minutes=minutes)


def expect(value, minutes, label):
    expected = (minutes // DAY % 7, minutes // 60 % 24, minutes % 60, 0)
    actual = (value.day(), value.hour(), value.minute(), value.second())
    check(actual == expected, "{} expected {} got {}".format(label, expected, actual))
    check(value.absolute_ticks() == minutes * 60 * 25, label + " absolute time")


def verify(tuning, label):
    entries, wake = tuning
    job = CareerBase()
    job.current_level_tuning = N(wakeup_time=wake)
    autonomy = AutonomyComponent()
    autonomy.owner = N(sim_info=N(careers={1: job}))
    bed = Interaction()
    bed.get_participant = lambda target: autonomy
    for key, item in entries.items():
        days, hour, minute, duration = CASES[key]
        starts = [day * DAY + hour * 60 + minute for day in days]
        schedule = job._work_scheduler = weekly(item)
        check(len(schedule._schedule_entries) == len(days), key + " number of days")
        for week in (0, 1, 52, 240):
            for day in Days:
                # Query before the next event. Verify actual days off and week rollover.
                now = week * WEEK + day * DAY + 5
                ts.sim_now = at(now)
                target = now + min((start - now) % WEEK for start in starts)
                desc = "{} {} week {} day {}".format(label, key, week, day)
                delay, data = schedule.time_until_next_scheduled_event(ts.sim_now)
                expect(ts.sim_now + delay, target, desc)
                expect(data[0].end_time, target % WEEK + duration, desc + " end")
                # CareerBase computes its end independently, including cross-midnight shifts.
                # Query shortly before the start to avoid any previous overnight shift.
                ts.sim_now = at(target - 90)
                _, start, end = job.get_next_work_time(None, False, False, False)
                expect(start, target, desc + " career")
                expect(end, target + duration, desc + " career end")
                notified = weekly(item, True)
                expect(ts.sim_now + notified._alarm_handle.span, target, desc + " alarm")
                expect(ts.sim_now + notified._early_warning_alarm_handle.span, target - 60, desc + " reminder")
                ts.sim_now = at(target + 10)
                elapsed, _ = schedule.time_until_next_scheduled_event(ts.sim_now, True)
                check(elapsed.in_ticks() == 0, desc + " in progress")
    # Cover overnight wake alarms and alarms with offsets on either side of 06:00.
    for day in (0, 1, 5, 6, 7, 364):
        ts.sim_now = at(day * DAY + 22 * 60)
        for offset in (-1, 0, 1):
            condition = WakeupCondition()
            condition._satisfy = lambda: None
            condition.who = "Actor"
            condition.hours_prior_to_schedule_start = offset
            _, handle = condition.attach_to_owner(bed, None)
            expect(ts.sim_now + handle.span, (day + 1) * DAY + (6 - offset) * 60, label + " wake")
    term = DegreeTracker()
    term.START_OF_TERM_SCHEDULE = lambda: weekly(entries["term_start"])
    term.END_OF_TERM_SCHEDULE = lambda: weekly(entries["term_end"])
    ts.sim_now = at(6 * DAY + 12 * 60)  # Saturday
    term._setup_start_of_term_alarm(None)
    expect(ts.sim_now + term._start_of_term_handle.span, 8 * DAY + 8 * 60, label + " Monday term start")
    for start_day, end_day in ((8, 12), (10, 16)):
        ts.sim_now = at(start_day * DAY + 8 * 60)
        term._setup_end_of_term_alarm(None)
        expect(ts.sim_now + term._end_of_term_handle.span, end_day * DAY + 18 * 60, label + " term end")
    print("PASS", checks, label)


# The bug in 1.1 depended on tuning being loaded before game_services.start_services.
preloaded = tune()
start(Save("Control"))
verify(preloaded, "baseline")
stop()
for cycle in (1, 2):
    gsm.start_services(Save("Calendar", 2 * DAY * 60 * 25))
    check(mod_under_test._active(), "mod active")
    verify(preloaded, "preloaded schedules, session {}".format(cycle))
    verify(tune(), "runtime schedules, session {}".format(cycle))
    check(g.current_clock_speed_scale() == 0.75, "48-minute day")
    check(dt.sim_ticks_per_day() == 2160000, "native calendar")
    gsm.stop_services()
    check(dt.REAL_MILLISECONDS_PER_SIM_SECOND == 25, "native clock after shutdown")
print("PASS", checks, "calendar and wake-up checks", mod_under_test.VERSION)
