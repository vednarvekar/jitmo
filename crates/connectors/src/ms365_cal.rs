//! Microsoft 365 calendar (Phase 3, Track A): the `outlook_calendar` connector.
//!
//! Same shape as [`crate::ms365`]: a [`CalendarBackend`] trait, a seeded [`FakeCalendar`]
//! for the tests, and Graph later. Reading the agenda and finding a free time are plain code
//! (no model); sending an invite or declining one is a skill with a confirm (SR4), and every
//! change can be undone except an answer already sent.

use crate::ms365::{arg, out, person_in, ready};
use crate::reminders::{durations, weekday};
use crate::{ActionSpec, Args, ConnError, Connector, Health, Output};
use chrono::{
    DateTime, Datelike, Duration, Local, NaiveDate, NaiveDateTime, NaiveTime, Timelike, Weekday,
};
use std::sync::{Arc, Mutex};

const FMT: &str = "%Y-%m-%d %H:%M";
/// Working hours for finding a free time.
const DAY_START: u32 = 9;
const DAY_END: u32 = 18;

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Event {
    pub id: String,
    pub title: String,
    pub start: NaiveDateTime,
    pub end: NaiveDateTime,
    pub attendees: Vec<String>,
    /// An invitation the user has not answered yet.
    pub invite_pending: bool,
    pub declined: bool,
}

pub trait CalendarBackend: Send + Sync {
    fn all(&self) -> Result<Vec<Event>, ConnError>;
    fn add(
        &self,
        title: &str,
        start: NaiveDateTime,
        end: NaiveDateTime,
        attendees: &[String],
    ) -> Result<String, ConnError>;
    fn remove(&self, id: &str) -> Result<(), ConnError>;
    fn reschedule(
        &self,
        id: &str,
        start: NaiveDateTime,
        end: NaiveDateTime,
    ) -> Result<(), ConnError>;
    fn set_declined(&self, id: &str, declined: bool) -> Result<(), ConnError>;
    /// Accept an invitation (and tell the organiser).
    fn accept(&self, id: &str) -> Result<(), ConnError>;
    /// Add a person to an existing event (and send them the invite).
    fn add_attendee(&self, id: &str, who: &str) -> Result<(), ConnError>;
    fn remove_attendee(&self, id: &str, who: &str) -> Result<(), ConnError>;
    /// When somebody else is busy (their free/busy, which Graph shares for colleagues).
    fn busy_of(&self, person: &str) -> Result<Vec<(NaiveDateTime, NaiveDateTime)>, ConnError>;
    /// The people whose calendars can be compared.
    fn people(&self) -> Result<Vec<String>, ConnError>;
}

fn dt(s: &str) -> NaiveDateTime {
    NaiveDateTime::parse_from_str(s, FMT).unwrap_or_default()
}

pub struct FakeCalendar {
    events: Mutex<Vec<Event>>,
    next: Mutex<u32>,
}

fn ev(id: &str, title: &str, start: &str, end: &str, attendees: &[&str], pending: bool) -> Event {
    Event {
        id: id.into(),
        title: title.into(),
        start: dt(start),
        end: dt(end),
        attendees: attendees.iter().map(|s| s.to_string()).collect(),
        invite_pending: pending,
        declined: false,
    }
}

/// The week of Monday 9 November 2026. Today holds three meetings.
fn seeded_events() -> Vec<Event> {
    vec![
        ev(
            "e1",
            "Standup",
            "2026-11-09 09:30",
            "2026-11-09 10:00",
            &[],
            false,
        ),
        ev(
            "e2",
            "Project review",
            "2026-11-09 15:00",
            "2026-11-09 16:00",
            &["Rahul Sharma"],
            false,
        ),
        ev(
            "e3",
            "Team sync",
            "2026-11-09 17:00",
            "2026-11-09 17:30",
            &[],
            false,
        ),
        ev(
            "e4",
            "Dentist checkup",
            "2026-11-10 11:00",
            "2026-11-10 12:00",
            &[],
            false,
        ),
        ev(
            "e5",
            "Budget sync",
            "2026-11-12 11:00",
            "2026-11-12 12:00",
            &["Priya Nair"],
            true,
        ),
        ev(
            "e6",
            "Friday review",
            "2026-11-13 14:00",
            "2026-11-13 15:00",
            &["Priya Nair"],
            true,
        ),
    ]
}

impl FakeCalendar {
    pub fn seeded() -> FakeCalendar {
        FakeCalendar {
            events: Mutex::new(seeded_events()),
            next: Mutex::new(100),
        }
    }

    pub fn reset(&self) {
        if let Ok(mut g) = self.events.lock() {
            *g = seeded_events();
        }
    }

    fn lock(&self) -> Result<std::sync::MutexGuard<'_, Vec<Event>>, ConnError> {
        self.events
            .lock()
            .map_err(|_| ConnError::Failed("The test calendar is broken.".into()))
    }
}

impl CalendarBackend for FakeCalendar {
    fn all(&self) -> Result<Vec<Event>, ConnError> {
        Ok(self.lock()?.clone())
    }

    fn add(
        &self,
        title: &str,
        start: NaiveDateTime,
        end: NaiveDateTime,
        attendees: &[String],
    ) -> Result<String, ConnError> {
        let mut n = self
            .next
            .lock()
            .map_err(|_| ConnError::Failed("The test calendar is broken.".into()))?;
        *n += 1;
        let id = format!("e{n}");
        self.lock()?.push(Event {
            id: id.clone(),
            title: title.into(),
            start,
            end,
            attendees: attendees.to_vec(),
            invite_pending: false,
            declined: false,
        });
        Ok(id)
    }

    fn remove(&self, id: &str) -> Result<(), ConnError> {
        self.lock()?.retain(|e| e.id != id);
        Ok(())
    }

    fn reschedule(
        &self,
        id: &str,
        start: NaiveDateTime,
        end: NaiveDateTime,
    ) -> Result<(), ConnError> {
        let mut g = self.lock()?;
        let e = g
            .iter_mut()
            .find(|e| e.id == id)
            .ok_or_else(|| ConnError::Failed("I can't find that meeting.".into()))?;
        e.start = start;
        e.end = end;
        Ok(())
    }

    fn set_declined(&self, id: &str, declined: bool) -> Result<(), ConnError> {
        let mut g = self.lock()?;
        let e = g
            .iter_mut()
            .find(|e| e.id == id)
            .ok_or_else(|| ConnError::Failed("I can't find that invite.".into()))?;
        e.declined = declined;
        e.invite_pending = !declined;
        Ok(())
    }

    fn accept(&self, id: &str) -> Result<(), ConnError> {
        let mut g = self.lock()?;
        let e = g
            .iter_mut()
            .find(|e| e.id == id)
            .ok_or_else(|| ConnError::Failed("I can't find that invite.".into()))?;
        e.declined = false;
        e.invite_pending = false;
        Ok(())
    }

    fn add_attendee(&self, id: &str, who: &str) -> Result<(), ConnError> {
        let mut g = self.lock()?;
        let e = g
            .iter_mut()
            .find(|e| e.id == id)
            .ok_or_else(|| ConnError::Failed("I can't find that meeting.".into()))?;
        if !e.attendees.iter().any(|a| a == who) {
            e.attendees.push(who.to_string());
        }
        Ok(())
    }

    fn remove_attendee(&self, id: &str, who: &str) -> Result<(), ConnError> {
        let mut g = self.lock()?;
        if let Some(e) = g.iter_mut().find(|e| e.id == id) {
            e.attendees.retain(|a| a != who);
        }
        Ok(())
    }

    fn busy_of(&self, person: &str) -> Result<Vec<(NaiveDateTime, NaiveDateTime)>, ConnError> {
        let p = person.to_lowercase();
        Ok(match p.as_str() {
            // Rahul: out Monday afternoon (the project review), busy Tuesday afternoon and
            // Thursday morning.
            "rahul" | "rahul sharma" => vec![
                (dt("2026-11-10 13:00"), dt("2026-11-10 17:00")),
                (dt("2026-11-12 09:00"), dt("2026-11-12 12:00")),
            ],
            "priya" | "priya nair" => vec![(dt("2026-11-11 09:00"), dt("2026-11-11 18:00"))],
            _ => Vec::new(),
        })
    }

    fn people(&self) -> Result<Vec<String>, ConnError> {
        Ok(vec![
            "Rahul Sharma".into(),
            "Priya Nair".into(),
            "Neha Joshi".into(),
        ])
    }
}

// ---------------------------------------------------------------------------
// Reading dates out of a request
// ---------------------------------------------------------------------------

/// The day a request names: "today", "tomorrow", a weekday ("on Thursday", "thurs"). The
/// next such weekday after today, since a past day is never what is meant.
pub(crate) fn day_in(text: &str, today: NaiveDate) -> Option<NaiveDate> {
    for w in text
        .to_lowercase()
        .split(|c: char| !c.is_alphanumeric())
        .filter(|w| !w.is_empty())
    {
        match w {
            "today" | "tonight" => return Some(today),
            "tomorrow" | "tmrw" => return today.succ_opt(),
            _ => {
                if let Some(wd) = weekday(w) {
                    let mut d = today;
                    for _ in 0..7 {
                        d = d.succ_opt()?;
                        if d.weekday() == wd {
                            return Some(d);
                        }
                    }
                }
            }
        }
    }
    None
}

/// "morning", "afternoon", "evening" as an hour range.
fn part_of_day(text: &str) -> Option<(u32, u32)> {
    let l = text.to_lowercase();
    if l.contains("morning") {
        Some((6, 12))
    } else if l.contains("afternoon") {
        Some((12, 18))
    } else if l.contains("evening") {
        Some((17, 23))
    } else {
        None
    }
}

/// The clock times written like "3pm" or "10:30am" in a request, in order, as (hour, minute).
pub(crate) fn clock_times(text: &str) -> Vec<(u32, u32)> {
    let lower = text.to_lowercase();
    let bytes: Vec<char> = lower.chars().collect();
    let mut out = Vec::new();
    let mut i = 0;
    while i < bytes.len() {
        if bytes[i].is_ascii_digit() && (i == 0 || !bytes[i - 1].is_alphanumeric()) {
            let mut j = i;
            while j < bytes.len() && bytes[j].is_ascii_digit() {
                j += 1;
            }
            let h: u32 = bytes[i..j].iter().collect::<String>().parse().unwrap_or(99);
            let mut m = 0;
            let mut k = j;
            if k < bytes.len() && bytes[k] == ':' {
                let s = k + 1;
                let mut e = s;
                while e < bytes.len() && bytes[e].is_ascii_digit() {
                    e += 1;
                }
                m = bytes[s..e].iter().collect::<String>().parse().unwrap_or(99);
                k = e;
            }
            while k < bytes.len() && bytes[k] == ' ' {
                k += 1;
            }
            let rest: String = bytes[k..].iter().take(2).collect();
            if (rest == "am" || rest == "pm") && (1..=12).contains(&h) && m < 60 {
                let h24 = match (h % 12, rest == "pm") {
                    (x, true) => x + 12,
                    (x, false) => x,
                };
                out.push((h24, m));
            }
            i = j.max(i + 1);
        } else {
            i += 1;
        }
    }
    out
}

fn at(date: NaiveDate, h: u32, m: u32) -> NaiveDateTime {
    date.and_time(NaiveTime::from_hms_opt(h, m, 0).unwrap_or_default())
}

pub(crate) fn short(t: NaiveDateTime) -> String {
    t.format("%H:%M").to_string()
}

pub(crate) fn day_name(d: NaiveDate) -> String {
    d.format("%a %-d %b").to_string()
}

/// The free stretches of one day (within working hours) that nobody is busy in.
fn free_between(
    day: NaiveDate,
    busy: &[(NaiveDateTime, NaiveDateTime)],
    min: Duration,
) -> Vec<(NaiveDateTime, NaiveDateTime)> {
    let (start, end) = (at(day, DAY_START, 0), at(day, DAY_END, 0));
    let mut spans: Vec<_> = busy
        .iter()
        .filter(|(s, e)| *e > start && *s < end)
        .map(|(s, e)| ((*s).max(start), (*e).min(end)))
        .collect();
    spans.sort();
    let mut free = Vec::new();
    let mut cursor = start;
    for (s, e) in spans {
        if s - cursor >= min {
            free.push((cursor, s));
        }
        cursor = cursor.max(e);
    }
    if end - cursor >= min {
        free.push((cursor, end));
    }
    free
}

pub struct OutlookCalendar {
    backend: Arc<dyn CalendarBackend>,
    health: Box<dyn Fn() -> Health + Send + Sync>,
    now: Box<dyn Fn() -> DateTime<Local> + Send + Sync>,
}

impl OutlookCalendar {
    pub fn new(
        backend: Arc<dyn CalendarBackend>,
        health: Box<dyn Fn() -> Health + Send + Sync>,
        now: Box<dyn Fn() -> DateTime<Local> + Send + Sync>,
    ) -> OutlookCalendar {
        OutlookCalendar {
            backend,
            health,
            now,
        }
    }

    pub fn fake(calendar: Arc<FakeCalendar>) -> OutlookCalendar {
        OutlookCalendar::new(
            calendar,
            Box::new(|| Health::Ready),
            Box::new(crate::ms365::fixed_now),
        )
    }

    fn today(&self) -> NaiveDate {
        (self.now)().date_naive()
    }

    fn my_busy(&self) -> Result<Vec<(NaiveDateTime, NaiveDateTime)>, ConnError> {
        Ok(self
            .backend
            .all()?
            .into_iter()
            .filter(|e| !e.declined)
            .map(|e| (e.start, e.end))
            .collect())
    }

    /// The first stretch of `len` on `day` that I and `with` are both free in.
    fn first_free(
        &self,
        day: NaiveDate,
        len: Duration,
        with: Option<&str>,
        window: Option<(u32, u32)>,
    ) -> Result<Option<NaiveDateTime>, ConnError> {
        let mut busy = self.my_busy()?;
        if let Some(p) = with {
            busy.extend(self.backend.busy_of(p)?);
        }
        let (wf, wt) = window.unwrap_or((DAY_START, DAY_END));
        for (s, e) in free_between(day, &busy, len) {
            let from = s.max(at(day, wf, 0));
            if e - from >= len && from + len <= at(day, wt.max(wf), 0).max(from + len) {
                return Ok(Some(from));
            }
        }
        Ok(None)
    }

    fn find_by_hour(&self, text: &str, day: NaiveDate) -> Result<Event, ConnError> {
        let times = clock_times(text);
        let todays: Vec<Event> = self
            .backend
            .all()?
            .into_iter()
            .filter(|e| e.start.date() == day && !e.declined)
            .collect();
        let hit: Vec<&Event> = match times.first() {
            Some(&(h, m)) => todays
                .iter()
                .filter(|e| e.start.time() == NaiveTime::from_hms_opt(h, m, 0).unwrap_or_default())
                .collect(),
            None => todays.iter().collect(),
        };
        match hit.as_slice() {
            [one] => Ok((*one).clone()),
            [] => Err(ConnError::Failed("I can't find that meeting.".into())),
            _ => Err(ConnError::Failed(
                "Which meeting, and to when? Try “move my 3pm to tomorrow”.".into(),
            )),
        }
    }

    /// The meetings a typed "which one" names ("my 3pm", "tomorrow's standup", "the design
    /// review", "the 11 o'clock call"), from today to two weeks ahead, soonest first. A time
    /// or a day in the words narrows by it; title words narrow to the best title match.
    fn events_named(
        &self,
        which: &str,
        today: NaiveDate,
        pending_only: bool,
    ) -> Result<Vec<Event>, ConnError> {
        let times = meeting_times(which);
        let day = day_in(which, today);
        let words = title_words(which);
        let last = today + Duration::days(14);
        let mut hits: Vec<Event> = self
            .backend
            .all()?
            .into_iter()
            .filter(|e| !e.declined && (!pending_only || e.invite_pending))
            .filter(|e| e.start.date() >= today && e.start.date() <= last)
            .filter(|e| day.is_none_or(|d| e.start.date() == d))
            .filter(|e| {
                times.is_empty()
                    || times.iter().any(|&(h, m)| {
                        e.start.time() == NaiveTime::from_hms_opt(h, m, 0).unwrap_or_default()
                    })
            })
            .collect();
        if !words.is_empty() {
            let score = |e: &Event| title_score(&e.title, &words);
            let best = hits.iter().map(score).max().unwrap_or(0);
            if best > 0 {
                hits.retain(|e| score(e) == best);
            } else if times.is_empty() && day.is_none() {
                // Title words that match nothing, and nothing else to go by.
                hits.clear();
            }
        }
        hits.sort_by_key(|e| e.start);
        Ok(hits)
    }

    /// The one meeting a typed value names. Several with the same title are a series: the
    /// next one is meant. Different meetings are a question.
    fn one_event(&self, which: &str, today: NaiveDate, pending: bool) -> Result<Event, ConnError> {
        let hits = self.events_named(which, today, pending)?;
        let what = if pending { "invite" } else { "meeting" };
        match hits.as_slice() {
            [] => Err(ConnError::Failed(format!("I can't find that {what}."))),
            [first, rest @ ..] if rest.iter().all(|e| e.title == first.title) => Ok(first.clone()),
            _ => Err(ConnError::Failed(format!(
                "Which {what}? Say its time or its title, like “the 3pm” or “the design review”."
            ))),
        }
    }
}

/// Clock times in a typed meeting value: "3pm", "10:30 am", and also "11 o'clock" or a bare
/// hour after "at" ("at 4"), which mean a working hour (1 to 7 are afternoon).
fn meeting_times(text: &str) -> Vec<(u32, u32)> {
    let mut times = clock_times(text);
    if times.is_empty() {
        let lower = text.to_lowercase().replace("o'clock", " oclock");
        let words: Vec<&str> = lower.split_whitespace().collect();
        for (i, w) in words.iter().enumerate() {
            let next = words.get(i + 1).copied().unwrap_or("");
            let prev = if i > 0 { words[i - 1] } else { "" };
            let Ok(h) = w.trim_end_matches(['\'', 's']).parse::<u32>() else {
                continue;
            };
            if (1..=12).contains(&h) && (next == "oclock" || prev == "at" || prev == "my") {
                times.push((working_hour(h), 0));
            }
        }
    }
    times
}

/// A bare hour as a working hour: 8 to 12 as said, 1 to 7 in the afternoon.
fn working_hour(h: u32) -> u32 {
    if h < 8 {
        h + 12
    } else {
        h % 24
    }
}

/// The words of a typed value that could be part of a meeting title.
fn title_words(text: &str) -> Vec<String> {
    const SKIP: &[&str] = &[
        "the",
        "my",
        "our",
        "and",
        "with",
        "for",
        "meeting",
        "meetings",
        "call",
        "invite",
        "invitation",
        "event",
        "today",
        "todays",
        "tomorrow",
        "tomorrows",
        "this",
        "next",
        "week",
        "oclock",
        "clock",
        "morning",
        "afternoon",
        "evening",
        "tonight",
        "from",
    ];
    text.to_lowercase()
        .replace("'s", "")
        .split(|c: char| !c.is_alphanumeric())
        .filter(|w| w.len() > 2 && !SKIP.contains(w) && weekday(w).is_none())
        // Numbers and clock words ("3pm", "1030am") are times, not title words.
        .filter(|w| !w.starts_with(|c: char| c.is_ascii_digit()))
        .map(str::to_string)
        .collect()
}

/// How many of `words` are in a title (a plural or a short form counts: "reviews", "sync").
fn title_score(title: &str, words: &[String]) -> usize {
    let t: Vec<String> = title
        .to_lowercase()
        .split(|c: char| !c.is_alphanumeric())
        .filter(|w| w.len() > 2)
        .map(str::to_string)
        .collect();
    words
        .iter()
        .filter(|w| {
            t.iter()
                .any(|x| x == *w || x.trim_end_matches('s') == w.trim_end_matches('s'))
        })
        .count()
}

/// The new start a typed "to when" gives for `e`: "4" or "4pm" (a new time the same day),
/// "tomorrow", "friday morning", "next week" (a new day, same time unless one is said), "an
/// hour later", "30 minutes earlier". `None` when it says none of these.
fn moved_start(to: &str, e: &Event, today: NaiveDate) -> Option<NaiveDateTime> {
    let lower = to.to_lowercase();
    // "an hour later", "half an hour earlier", "push it back 30 minutes".
    let later = ["later", "back", "after"].iter().any(|w| lower.contains(w));
    let earlier = ["earlier", "sooner", "before", "forward", "up"]
        .iter()
        .any(|w| lower.split_whitespace().any(|x| x == *w));
    if later || earlier {
        if let Some((d, _)) = durations(&lower) {
            return Some(if earlier { e.start - d } else { e.start + d });
        }
    }
    let mut day = day_in(&lower.replace("my ", ""), today);
    if day.is_none() && lower.contains("next week") {
        day = Some(e.start.date() + Duration::days(7));
    }
    let time = clock_times(&lower)
        .first()
        .copied()
        .or_else(|| {
            // A bare hour ("to 4", "4 o'clock"): the one nearest the meeting's own time.
            let l = lower.replace("o'clock", " ");
            l.split_whitespace()
                .find_map(|w| w.parse::<u32>().ok().filter(|h| (1..=12).contains(h)))
                .map(|h| {
                    let base = e.start.hour();
                    let pm = if h < 12 { h + 12 } else { h };
                    let am = h % 12;
                    let near = |x: u32| (x as i32 - base as i32).abs();
                    (if near(pm) <= near(am) { pm } else { am }, 0)
                })
        })
        .or_else(|| {
            // "friday morning": the first hour of that part of the day.
            part_of_day(&lower).map(|(from, _)| (from.max(9), 0))
        });
    if day.is_none() && time.is_none() {
        return None;
    }
    let date = day.unwrap_or(e.start.date());
    let at = time
        .and_then(|(h, m)| NaiveTime::from_hms_opt(h, m, 0))
        .unwrap_or(e.start.time());
    Some(date.and_time(at))
}

fn title_from(request: &str) -> String {
    let mut words: Vec<&str> = request.split_whitespace().collect();
    while words.first().is_some_and(|w| {
        matches!(
            w.to_lowercase().as_str(),
            "add"
                | "schedule"
                | "book"
                | "put"
                | "create"
                | "set"
                | "up"
                | "a"
                | "an"
                | "my"
                | "to"
                | "the"
                | "calendar"
        )
    }) {
        words.remove(0);
    }
    let t = words.join(" ");
    let mut c = t.chars();
    match c.next() {
        Some(f) => format!("{}{}", f.to_uppercase(), c.as_str()),
        None => "Meeting".into(),
    }
}

impl Connector for OutlookCalendar {
    fn id(&self) -> &str {
        "outlook_calendar"
    }

    fn actions(&self) -> Vec<ActionSpec> {
        let a = |n: &str, r: &[&str]| ActionSpec {
            name: n.into(),
            required_args: r.iter().map(|s| s.to_string()).collect(),
        };
        vec![
            a("agenda", &["text"]),
            a("free", &["text"]),
            a("add", &["text"]),
            a("block", &["text"]),
            a("invite", &["to", "text"]),
            a("move", &["text"]),
            a("decline", &["text"]),
            a("accept", &["text"]),
            a("context", &["text"]),
            a("heads_up", &[]),
        ]
    }

    fn health(&self) -> Health {
        (self.health)()
    }

    fn execute(&self, action: &str, args: &Args) -> Result<Output, ConnError> {
        ready(&*self.health, "Outlook calendar")?;
        let text = arg(args, "text").unwrap_or("");
        let today = self.today();
        match action {
            // The next meeting starting within `text` minutes (default 10), for the heads-up
            // toast: its id (so it is announced once), minutes to go and a one-line message.
            "heads_up" => {
                let within: i64 = text.trim().parse().unwrap_or(10);
                let now = (self.now)().naive_local();
                let soon = self
                    .backend
                    .all()?
                    .into_iter()
                    .filter(|e| !e.declined && !e.invite_pending && e.start > now)
                    .filter(|e| (e.start - now).num_minutes() <= within)
                    .min_by_key(|e| e.start);
                Ok(match soon {
                    Some(e) => {
                        let mins = ((e.start - now).num_seconds() + 59) / 60;
                        let msg = if mins <= 1 {
                            format!("{} starts now.", e.title)
                        } else {
                            format!("{} starts in {mins} minutes.", e.title)
                        };
                        out(&[
                            ("message", msg),
                            ("id", e.id),
                            ("minutes", mins.to_string()),
                        ])
                    }
                    None => out(&[("message", String::new())]),
                })
            }
            // "when is my next meeting": the next one that has not started yet.
            "agenda"
                if {
                    let l = text.to_lowercase();
                    l.contains("next meeting")
                        || l.contains("next event")
                        || l.contains("next appointment")
                } =>
            {
                let now = (self.now)().naive_local();
                let mut upcoming: Vec<Event> = self
                    .backend
                    .all()?
                    .into_iter()
                    .filter(|e| e.start > now && !e.declined)
                    .collect();
                upcoming.sort_by_key(|e| e.start);
                let message = match upcoming.first() {
                    None => "You have no upcoming meetings.".to_string(),
                    Some(e) => {
                        let mins = (e.start - now).num_minutes();
                        let when = if mins < 60 {
                            format!("in {mins} minutes")
                        } else if e.start.date() == now.date() {
                            format!("at {}", short(e.start))
                        } else {
                            format!("{} at {}", day_name(e.start.date()), short(e.start))
                        };
                        format!("Your next meeting is “{}” {when}.", e.title)
                    }
                };
                Ok(out(&[("message", message)]))
            }
            // "any invites", "pending invites": the invitations not answered yet.
            "agenda"
                if {
                    let l = text.to_lowercase();
                    l.contains("invite") || l.contains("invitation")
                } =>
            {
                let mut pending: Vec<Event> = self
                    .backend
                    .all()?
                    .into_iter()
                    .filter(|e| e.invite_pending && !e.declined)
                    .collect();
                pending.sort_by_key(|e| e.start);
                let message = if pending.is_empty() {
                    "You have no invites waiting.".to_string()
                } else {
                    format!(
                        "{} invite{} waiting: {}.",
                        pending.len(),
                        if pending.len() == 1 { "" } else { "s" },
                        pending
                            .iter()
                            .map(|e| format!(
                                "{} ({} {})",
                                e.title,
                                day_name(e.start.date()),
                                short(e.start)
                            ))
                            .collect::<Vec<_>>()
                            .join("; ")
                    )
                };
                Ok(out(&[
                    ("message", message),
                    ("count", pending.len().to_string()),
                ]))
            }
            // "do I have a meeting with Rahul", "when am I meeting Rahul": their meetings.
            "agenda"
                if {
                    let l = text.to_lowercase();
                    (l.contains("meeting") || l.contains("meet"))
                        && person_in(text, &self.backend.people().unwrap_or_default()).is_some()
                } =>
            {
                let who = person_in(text, &self.backend.people()?).unwrap_or_default();
                let now = (self.now)().naive_local();
                let mut mine: Vec<Event> = self
                    .backend
                    .all()?
                    .into_iter()
                    .filter(|e| e.start > now && !e.declined)
                    .filter(|e| {
                        e.attendees.iter().any(|a| {
                            a.split_whitespace()
                                .next()
                                .is_some_and(|f| f.eq_ignore_ascii_case(&who))
                        })
                    })
                    .collect();
                mine.sort_by_key(|e| e.start);
                let message = if mine.is_empty() {
                    format!("You have no meetings coming up with {who}.")
                } else {
                    format!(
                        "With {who}: {}.",
                        mine.iter()
                            .map(|e| format!(
                                "{} {} {}",
                                day_name(e.start.date()),
                                short(e.start),
                                e.title
                            ))
                            .collect::<Vec<_>>()
                            .join("; ")
                    )
                };
                Ok(out(&[
                    ("message", message),
                    ("count", mine.len().to_string()),
                ]))
            }
            // "how's my week": a line for each day.
            "agenda" if text.to_lowercase().contains("week") => {
                let mut lines = Vec::new();
                let mut day = today;
                for _ in 0..7 {
                    if matches!(day.weekday(), Weekday::Sat | Weekday::Sun) {
                        day = day.succ_opt().unwrap_or(day);
                        continue;
                    }
                    let n = self
                        .backend
                        .all()?
                        .iter()
                        .filter(|e| e.start.date() == day && !e.declined)
                        .count();
                    if n > 0 {
                        lines.push(format!("{} {n}", day_name(day)));
                    }
                    day = day.succ_opt().unwrap_or(day);
                }
                let message = if lines.is_empty() {
                    "Your week is clear.".to_string()
                } else {
                    format!("This week: {}.", lines.join("; "))
                };
                Ok(out(&[("message", message)]))
            }
            "agenda" => {
                let day = day_in(text, today).unwrap_or(today);
                let part = part_of_day(text);
                let mut events: Vec<Event> = self
                    .backend
                    .all()?
                    .into_iter()
                    .filter(|e| e.start.date() == day && !e.declined)
                    .filter(|e| part.is_none_or(|(f, t)| e.start.time().hour_in(f, t)))
                    .collect();
                events.sort_by_key(|e| e.start);
                let label = if day == today {
                    "today".to_string()
                } else {
                    day_name(day)
                };
                let message = if events.is_empty() {
                    format!("Nothing on your calendar {label}.")
                } else {
                    format!(
                        "{label}: {}.",
                        events
                            .iter()
                            .map(|e| format!("{} {}", short(e.start), e.title))
                            .collect::<Vec<_>>()
                            .join("; ")
                    )
                };
                Ok(out(&[
                    ("message", message),
                    ("count", events.len().to_string()),
                ]))
            }
            "free" => {
                let people = self.backend.people()?;
                let with = person_in(text, &people);
                let mut slots = Vec::new();
                // This week: the rest of Monday to Friday, from today on.
                let mut day = today;
                while day.weekday() != Weekday::Sat && slots.len() < 3 {
                    let mut busy = self.my_busy()?;
                    if let Some(p) = &with {
                        busy.extend(self.backend.busy_of(p)?);
                    }
                    let from_now = if day == today {
                        (self.now)().naive_local()
                    } else {
                        at(day, 0, 0)
                    };
                    for (s, e) in free_between(day, &busy, Duration::hours(1)) {
                        let s = s.max(from_now);
                        if e - s >= Duration::hours(1) {
                            slots.push(format!("{} {}–{}", day_name(day), short(s), short(e)));
                        }
                    }
                    day = day.succ_opt().unwrap_or(day);
                    if day.weekday() == Weekday::Sun {
                        break;
                    }
                }
                slots.truncate(3);
                let who = with
                    .as_deref()
                    .map_or("you are".to_string(), |p| format!("you and {p} are both"));
                let message = if slots.is_empty() {
                    "I found no shared free time this week.".to_string()
                } else {
                    format!("When {who} free: {}.", slots.join("; "))
                };
                Ok(out(&[
                    ("message", message),
                    ("count", slots.len().to_string()),
                ]))
            }
            "add" => {
                let due = crate::reminders::parse(&format!("remind me {text}"), (self.now)())
                    .map_err(ConnError::Failed)?;
                let start = due.due.naive_local();
                let title = title_from(&due.what);
                let id = self
                    .backend
                    .add(&title, start, start + Duration::hours(1), &[])?;
                Ok(out(&[
                    (
                        "message",
                        format!(
                            "Added “{title}” on {} at {}.",
                            day_name(start.date()),
                            short(start)
                        ),
                    ),
                    ("id", id),
                    ("title", title),
                    ("start", start.format(FMT).to_string()),
                ]))
            }
            "block" => {
                let digits = crate::local_calc::number_words_to_digits(text);
                let (len, _) = durations(&digits).ok_or_else(|| {
                    ConnError::Failed(
                        "For how long? Try “block two hours tomorrow morning”.".into(),
                    )
                })?;
                let day = day_in(text, today).unwrap_or(today);
                let window = part_of_day(text);
                let len = Duration::seconds(len.num_seconds());
                let start = self.first_free(day, len, None, window)?.ok_or_else(|| {
                    ConnError::Failed("There is no free stretch that long then.".into())
                })?;
                let id = self.backend.add("Focus time", start, start + len, &[])?;
                Ok(out(&[
                    (
                        "message",
                        format!(
                            "Blocked {}–{} on {} for focus.",
                            short(start),
                            short(start + len),
                            day_name(day)
                        ),
                    ),
                    ("id", id),
                    ("title", "Focus time".into()),
                    ("start", start.format(FMT).to_string()),
                ]))
            }
            "invite" => {
                let who = arg(args, "to")?;
                let digits = crate::local_calc::number_words_to_digits(text);
                let (len, _) = durations(&digits).unwrap_or((Duration::minutes(30), vec![]));
                let len = Duration::seconds(len.num_seconds());
                // "invite Priya to the project review": add her to a meeting that exists.
                if day_in(text, today).is_none() && !clock_times(text).is_empty() {
                    // "invite Rahul to my 3pm": the meeting at that time today.
                    if let Ok(e) = self.find_by_hour(text, today) {
                        self.backend.add_attendee(&e.id, who)?;
                        return Ok(out(&[
                            (
                                "message",
                                format!("Invited {who} to “{}” at {}.", e.title, short(e.start)),
                            ),
                            ("attendee_of", e.id.clone()),
                            ("who", who.to_string()),
                        ]));
                    }
                }
                if day_in(text, today).is_none() {
                    let words: Vec<String> = text
                        .to_lowercase()
                        .split(|c: char| !c.is_alphanumeric())
                        .filter(|w| w.len() > 3)
                        .map(str::to_string)
                        .collect();
                    let mut hits: Vec<Event> = self
                        .backend
                        .all()?
                        .into_iter()
                        .filter(|e| e.start.date() >= today && !e.declined)
                        .filter(|e| {
                            e.title
                                .to_lowercase()
                                .split_whitespace()
                                .any(|t| t.len() > 3 && words.iter().any(|w| w == t))
                        })
                        .collect();
                    // The newest one: the meeting that was just made.
                    // The best title match, and of those the latest (a meeting just made).
                    let score = |e: &Event| {
                        e.title
                            .to_lowercase()
                            .split_whitespace()
                            .filter(|t| t.len() > 3 && words.iter().any(|w| w == t))
                            .count()
                    };
                    hits.sort_by_key(|e| std::cmp::Reverse((score(e), e.start)));
                    if let Some(e) = hits.first() {
                        self.backend.add_attendee(&e.id, who)?;
                        return Ok(out(&[
                            (
                                "message",
                                format!(
                                    "Invited {who} to “{}” on {} at {}.",
                                    e.title,
                                    day_name(e.start.date()),
                                    short(e.start)
                                ),
                            ),
                            ("attendee_of", e.id.clone()),
                            ("who", who.to_string()),
                        ]));
                    }
                }
                let day = day_in(text, today).ok_or_else(|| {
                    ConnError::Failed(
                        "Which day? Try “set up 30 minutes with Rahul on Thursday”.".into(),
                    )
                })?;
                let first = who.split_whitespace().next().unwrap_or(who);
                let start = self
                    .first_free(day, len, Some(first), None)?
                    .ok_or_else(|| {
                        ConnError::Failed(format!(
                            "You and {who} have no shared free time that day."
                        ))
                    })?;
                let id = self.backend.add(
                    &format!("Meeting with {who}"),
                    start,
                    start + len,
                    &[who.to_string()],
                )?;
                Ok(out(&[
                    (
                        "message",
                        format!("Invited {who} for {} at {}.", day_name(day), short(start)),
                    ),
                    ("id", id),
                    ("title", format!("Meeting with {who}")),
                    ("start", start.format(FMT).to_string()),
                ]))
            }
            // Typed values: the meeting the model named and where it goes, used when the
            // sentence alone is not enough.
            "move" if args.contains_key("event") => {
                // The sentence as the rules read it first; the typed values only when that fails.
                let mut plain = args.clone();
                plain.remove("event");
                plain.remove("to");
                if let Ok(done) = self.execute("move", &plain) {
                    return Ok(done);
                }
                let e = self.one_event(arg(args, "event")?, today, false)?;
                let to = args.get("to").map_or("", String::as_str);
                let new_start = moved_start(to, &e, today).ok_or_else(|| {
                    ConnError::Failed("To when? Try “move my 3pm to tomorrow”.".into())
                })?;
                if new_start == e.start {
                    return Err(ConnError::Failed(format!(
                        "“{}” is already at that time.",
                        e.title
                    )));
                }
                let len = e.end - e.start;
                self.backend.reschedule(&e.id, new_start, new_start + len)?;
                Ok(out(&[
                    (
                        "message",
                        format!(
                            "Moved “{}” to {} at {}.",
                            e.title,
                            day_name(new_start.date()),
                            short(new_start)
                        ),
                    ),
                    ("id", e.id.clone()),
                    ("old_start", e.start.format(FMT).to_string()),
                    ("old_end", e.end.format(FMT).to_string()),
                ]))
            }
            "decline" if args.contains_key("event") => {
                // The sentence as the rules read it first; the typed values only when that fails.
                let mut plain = args.clone();
                plain.remove("event");
                plain.remove("to");
                if let Ok(done) = self.execute("decline", &plain) {
                    return Ok(done);
                }
                let e = self.one_event(arg(args, "event")?, today, true)?;
                self.backend.set_declined(&e.id, true)?;
                Ok(out(&[
                    ("message", format!("Declined “{}”.", e.title)),
                    ("id", e.id.clone()),
                ]))
            }
            "move" => {
                let times = clock_times(text);
                let day = today;
                let e = self.find_by_hour(text, day)?;
                // "to tomorrow, same time", or "to Friday at 4pm": the target day, and the new
                // time when one is given after the first.
                let to_day = day_in(&text.to_lowercase().replace("my ", ""), today)
                    .filter(|d| *d != today)
                    // "move my 3pm to 4pm": the same day, a new time.
                    .or_else(|| times.get(1).map(|_| today))
                    .ok_or_else(|| {
                        ConnError::Failed("To when? Try “move my 3pm to tomorrow”.".into())
                    })?;
                let new_time = times.get(1).map_or(e.start.time(), |&(h, m)| {
                    NaiveTime::from_hms_opt(h, m, 0).unwrap_or(e.start.time())
                });
                let len = e.end - e.start;
                let new_start = to_day.and_time(new_time);
                self.backend.reschedule(&e.id, new_start, new_start + len)?;
                Ok(out(&[
                    (
                        "message",
                        format!(
                            "Moved “{}” to {} at {}.",
                            e.title,
                            day_name(to_day),
                            short(new_start)
                        ),
                    ),
                    ("id", e.id.clone()),
                    ("old_start", e.start.format(FMT).to_string()),
                    ("old_end", e.end.format(FMT).to_string()),
                ]))
            }
            "decline" => {
                let day = day_in(text, today);
                let words: Vec<String> = text
                    .to_lowercase()
                    .split(|c: char| !c.is_alphanumeric())
                    .filter(|w| w.len() > 2)
                    .map(str::to_string)
                    .collect();
                let mut pending: Vec<Event> = self
                    .backend
                    .all()?
                    .into_iter()
                    .filter(|e| e.invite_pending && !e.declined)
                    .filter(|e| day.is_none_or(|d| e.start.date() == d))
                    .collect();
                // Narrow by the title words that appear in the request.
                let named: Vec<Event> = pending
                    .iter()
                    .filter(|e| {
                        e.title
                            .to_lowercase()
                            .split_whitespace()
                            .any(|t| words.iter().any(|w| w == t))
                    })
                    .cloned()
                    .collect();
                if !named.is_empty() {
                    pending = named;
                }
                match pending.as_slice() {
                    [one] => {
                        self.backend.set_declined(&one.id, true)?;
                        Ok(out(&[
                            ("message", format!("Declined “{}”.", one.title)),
                            ("id", one.id.clone()),
                        ]))
                    }
                    [] => Err(ConnError::Failed("I can't find that invite.".into())),
                    _ => Err(ConnError::Failed("Which invite should I decline?".into())),
                }
            }
            "accept" => {
                let day = day_in(text, today);
                let words: Vec<String> = text
                    .to_lowercase()
                    .split(|c: char| !c.is_alphanumeric())
                    .filter(|w| w.len() > 2)
                    .map(str::to_string)
                    .collect();
                let mut pending: Vec<Event> = self
                    .backend
                    .all()?
                    .into_iter()
                    .filter(|e| e.invite_pending && !e.declined)
                    .filter(|e| day.is_none_or(|d| e.start.date() == d))
                    .collect();
                let named: Vec<Event> = pending
                    .iter()
                    .filter(|e| {
                        e.title
                            .to_lowercase()
                            .split_whitespace()
                            .any(|t| words.iter().any(|w| w == t))
                    })
                    .cloned()
                    .collect();
                if !named.is_empty() {
                    pending = named;
                }
                match pending.as_slice() {
                    [one] => {
                        self.backend.accept(&one.id)?;
                        Ok(out(&[("message", format!("Accepted “{}”.", one.title))]))
                    }
                    [] => Err(ConnError::Failed("I can't find that invite.".into())),
                    _ => Err(ConnError::Failed("Which invite should I accept?".into())),
                }
            }
            "context" => {
                // "Show me what I need for my 3pm": the meeting, and its people.
                let e = self.find_by_hour(text, today)?;
                let with = if e.attendees.is_empty() {
                    String::new()
                } else {
                    format!(" with {}", e.attendees.join(", "))
                };
                Ok(out(&[
                    (
                        "message",
                        format!("{} at {}{with}.", e.title, short(e.start)),
                    ),
                    ("title", e.title),
                ]))
            }
            other => Err(ConnError::UnknownAction(other.into())),
        }
    }

    fn check(&self, action: &str, args: &Args) -> Result<bool, ConnError> {
        ready(&*self.health, "Outlook calendar")?;
        match action {
            "agenda" | "free" | "context" | "heads_up" => Ok(true),
            // A check sees only the arguments, so these prove the calendar is reachable.
            "add" | "block" | "invite" | "move" | "decline" | "accept" => {
                Ok(self.backend.all().is_ok())
            }
            other => {
                let _ = args;
                Err(ConnError::UnknownAction(other.into()))
            }
        }
    }

    fn undo(&self, action: &str, output: &Output) -> Option<Result<(), ConnError>> {
        match action {
            "invite" if output.0.contains_key("attendee_of") => Some(
                self.backend
                    .remove_attendee(output.0.get("attendee_of")?, output.0.get("who")?),
            ),
            "invite" if output.0.contains_key("attendee_of") => Some(
                self.backend
                    .remove_attendee(output.0.get("attendee_of")?, output.0.get("who")?),
            ),
            "add" | "block" | "invite" => {
                let id = output.0.get("id")?;
                Some(self.backend.remove(id))
            }
            "move" => {
                let id = output.0.get("id")?;
                let s = NaiveDateTime::parse_from_str(output.0.get("old_start")?, FMT).ok()?;
                let e = NaiveDateTime::parse_from_str(output.0.get("old_end")?, FMT).ok()?;
                Some(self.backend.reschedule(id, s, e))
            }
            "decline" => {
                let id = output.0.get("id")?;
                Some(self.backend.set_declined(id, false))
            }
            _ => None,
        }
    }
}

trait HourIn {
    fn hour_in(&self, from: u32, to: u32) -> bool;
}

impl HourIn for NaiveTime {
    fn hour_in(&self, from: u32, to: u32) -> bool {
        use chrono::Timelike;
        self.hour() >= from && self.hour() < to
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn args(pairs: &[(&str, &str)]) -> Args {
        pairs
            .iter()
            .map(|(k, v)| (k.to_string(), v.to_string()))
            .collect()
    }

    fn setup() -> (OutlookCalendar, Arc<FakeCalendar>) {
        let b = Arc::new(FakeCalendar::seeded());
        (OutlookCalendar::fake(b.clone()), b)
    }

    fn run(c: &OutlookCalendar, action: &str, text: &str) -> Result<Output, ConnError> {
        c.execute(action, &args(&[("text", text)]))
    }

    fn msg(c: &OutlookCalendar, action: &str, text: &str) -> String {
        run(c, action, text).unwrap().0["message"].clone()
    }

    #[test]
    fn the_agenda_for_today_a_day_and_a_part_of_the_day() {
        let (c, _) = setup();
        assert_eq!(
            msg(&c, "agenda", "What's on my calendar today?"),
            "today: 09:30 Standup; 15:00 Project review; 17:00 Team sync."
        );
        assert!(msg(&c, "agenda", "am i free thurs afternoon")
            .starts_with("Nothing on your calendar Thu 12 Nov"));
        assert_eq!(
            msg(&c, "agenda", "what do i have thursday morning"),
            "Thu 12 Nov: 11:00 Budget sync."
        );
    }

    #[test]
    fn shared_free_time_leaves_out_both_calendars() {
        let (c, _) = setup();
        let m = msg(&c, "free", "When are Rahul and I both free this week?");
        assert!(m.starts_with("When you and rahul are both free:"), "{m}");
        // Monday: after 10:00 now and not in the 15:00 review.
        assert!(m.contains("Mon 9 Nov 10:00–15:00"), "{m}");
        let alone = msg(&c, "free", "when am i free this week");
        assert!(alone.starts_with("When you are free:"));
    }

    #[test]
    fn adding_an_event_parses_the_day_and_time_and_can_be_undone() {
        let (c, b) = setup();
        let r = run(&c, "add", "Add dentist on Friday at 4pm").unwrap();
        assert_eq!(r.0["message"], "Added “Dentist” on Fri 13 Nov at 16:00.");
        assert_eq!(b.all().unwrap().len(), 7);
        assert_eq!(c.undo("add", &r), Some(Ok(())));
        assert_eq!(b.all().unwrap().len(), 6);
    }

    #[test]
    fn adding_an_event_uses_or_asks_a_bare_hour_and_keeps_numbers_in_titles() {
        let (c, b) = setup();
        let e = run(&c, "add", "tomorrow 6 gym event").unwrap_err();
        assert!(
            e.to_string().starts_with("Which time did you mean? (6:00"),
            "{e}"
        );
        assert_eq!(b.all().unwrap().len(), 6, "nothing was added");
        // The answer to that question.
        let r = run(&c, "add", "tomorrow 6pm gym event").unwrap();
        assert_eq!(r.0["message"], "Added “Gym event” on Tue 10 Nov at 18:00.");
        let r = run(&c, "add", "review chapter 6 tomorrow").unwrap();
        assert_eq!(
            r.0["message"],
            "Added “Review chapter 6” on Tue 10 Nov at 09:00."
        );
    }

    #[test]
    fn a_focus_block_lands_in_the_free_part_of_the_day() {
        let (c, b) = setup();
        let r = run(&c, "block", "Block two hours tomorrow morning").unwrap();
        // Tomorrow has the 11:00 dentist: the first free two hours in the morning start at 09:00? No:
        // 09:00–11:00 is free.
        assert_eq!(
            r.0["message"],
            "Blocked 09:00–11:00 on Tue 10 Nov for focus."
        );
        assert_eq!(c.undo("block", &r), Some(Ok(())));
        assert_eq!(b.all().unwrap().len(), 6);
        assert!(run(&c, "block", "block some time").is_err());
    }

    #[test]
    fn an_invite_picks_a_time_when_both_are_free() {
        let (c, b) = setup();
        let r = c
            .execute(
                "invite",
                &args(&[
                    ("to", "Rahul Sharma"),
                    ("text", "Set up 30 minutes with Rahul on Thursday"),
                ]),
            )
            .unwrap();
        // Thursday: Rahul is busy 09:00–12:00, I have the Budget sync invite at 11:00.
        assert_eq!(
            r.0["message"],
            "Invited Rahul Sharma for Thu 12 Nov at 12:00."
        );
        assert_eq!(c.undo("invite", &r), Some(Ok(())));
        assert_eq!(b.all().unwrap().len(), 6);
        assert!(c
            .execute(
                "invite",
                &args(&[
                    ("to", "Rahul Sharma"),
                    ("text", "set up 30 minutes with Rahul")
                ])
            )
            .is_err());
    }

    #[test]
    fn inviting_someone_to_a_named_meeting_adds_them_and_undo_removes_them() {
        let (c, b) = setup();
        let r = c
            .execute(
                "invite",
                &args(&[
                    ("to", "Priya"),
                    ("text", "invite priya to the project review"),
                ]),
            )
            .unwrap();
        assert_eq!(
            r.0["message"],
            "Invited Priya to “Project review” on Mon 9 Nov at 15:00."
        );
        assert!(b
            .all()
            .unwrap()
            .iter()
            .find(|e| e.id == "e2")
            .unwrap()
            .attendees
            .contains(&"Priya".to_string()));
        assert_eq!(c.undo("invite", &r), Some(Ok(())));
        assert!(!b
            .all()
            .unwrap()
            .iter()
            .find(|e| e.id == "e2")
            .unwrap()
            .attendees
            .contains(&"Priya".to_string()));
    }

    #[test]
    fn moving_the_3pm_to_tomorrow_keeps_the_time_and_undoes() {
        let (c, b) = setup();
        let r = run(&c, "move", "Move my 3pm to tomorrow, same time").unwrap();
        assert_eq!(
            r.0["message"],
            "Moved “Project review” to Tue 10 Nov at 15:00."
        );
        assert_eq!(c.undo("move", &r), Some(Ok(())));
        assert_eq!(
            b.all()
                .unwrap()
                .iter()
                .find(|e| e.id == "e2")
                .unwrap()
                .start,
            dt("2026-11-09 15:00")
        );
        let r = run(&c, "move", "move my 3pm to friday at 4pm").unwrap();
        assert!(r.0["message"].ends_with("Fri 13 Nov at 16:00."));
    }

    #[test]
    fn typed_values_name_the_meeting_and_where_it_goes() {
        let (c, b) = setup();
        let moved = |event: &str, to: &str| {
            c.execute(
                "move",
                &args(&[("text", "ignored"), ("event", event), ("to", to)]),
            )
        };
        // A bare hour goes to the nearest working hour: 4 after a 3pm is 4pm.
        let r = moved("my 3pm", "4").unwrap();
        assert_eq!(
            r.0["message"],
            "Moved “Project review” to Mon 9 Nov at 16:00."
        );
        assert_eq!(c.undo("move", &r), Some(Ok(())));
        // A title and a whole week; the time stays.
        let r = moved("the dentist checkup", "next week").unwrap();
        assert_eq!(
            r.0["message"],
            "Moved “Dentist checkup” to Tue 17 Nov at 11:00."
        );
        // Relative moves.
        let r = moved("the team sync", "an hour later").unwrap();
        assert!(r.0["message"].ends_with("Mon 9 Nov at 18:00."), "{r:?}");
        let r = moved("the 11 o'clock budget sync", "friday morning").unwrap();
        assert_eq!(
            r.0["message"],
            "Moved “Budget sync” to Fri 13 Nov at 09:00."
        );
        // Two different meetings fit: ask, never guess.
        let e = moved("the review", "tomorrow").unwrap_err();
        assert!(e.to_string().starts_with("Which meeting?"), "{e}");
        // Nothing fits, or nowhere to go.
        assert!(moved("the yoga class", "tomorrow").is_err());
        assert!(moved("my 3pm", "whenever").is_err());
        assert_eq!(
            b.all()
                .unwrap()
                .iter()
                .find(|e| e.id == "e2")
                .unwrap()
                .start,
            dt("2026-11-09 15:00"),
            "a failed move changes nothing"
        );
    }

    #[test]
    fn a_typed_invite_is_declined_only_when_it_is_pending() {
        let (c, b) = setup();
        let declined = |event: &str| {
            let said = format!("decline {event}");
            c.execute("decline", &args(&[("text", &said), ("event", event)]))
        };
        let r = declined("the friday review").unwrap();
        assert_eq!(r.0["message"], "Declined “Friday review”.");
        assert!(
            b.all()
                .unwrap()
                .iter()
                .find(|e| e.id == "e6")
                .unwrap()
                .declined
        );
        // The standup is a meeting, not an invite.
        assert_eq!(
            declined("tomorrow's standup").unwrap_err().to_string(),
            "I can't find that invite."
        );
    }

    #[test]
    fn moving_with_three_meetings_and_no_time_asks_which() {
        let (c, _) = setup();
        let e = run(&c, "move", "Move my meeting to tomorrow").unwrap_err();
        assert!(e.to_string().starts_with("Which meeting"));
        assert!(run(&c, "move", "move my 7pm to tomorrow").is_err());
    }

    #[test]
    fn declining_names_one_invite_or_asks() {
        let (c, b) = setup();
        let r = run(&c, "decline", "Decline the Friday review").unwrap();
        assert_eq!(r.0["message"], "Declined “Friday review”.");
        assert!(
            b.all()
                .unwrap()
                .iter()
                .find(|e| e.id == "e6")
                .unwrap()
                .declined
        );
        assert_eq!(c.undo("decline", &r), Some(Ok(())));
        // "Decline it" with two pending invites: ask.
        let e = run(&c, "decline", "Decline it").unwrap_err();
        assert_eq!(e.to_string(), "Which invite should I decline?");
    }

    #[test]
    fn the_3pm_context_names_the_meeting_and_the_people() {
        let (c, _) = setup();
        assert_eq!(
            msg(&c, "context", "Show me what I need for my 3pm"),
            "Project review at 15:00 with Rahul Sharma."
        );
    }

    #[test]
    fn clock_times_and_days_are_read_from_words() {
        assert_eq!(
            clock_times("move my 3pm to 10:30 am"),
            vec![(15, 0), (10, 30)]
        );
        assert_eq!(clock_times("at 12am and 12pm"), vec![(0, 0), (12, 0)]);
        assert!(clock_times("room 3 floor 4").is_empty());
        let today = NaiveDate::from_ymd_opt(2026, 11, 9).unwrap();
        assert_eq!(
            day_in("on thurs", today),
            NaiveDate::from_ymd_opt(2026, 11, 12)
        );
        assert_eq!(
            day_in("tomorrow", today),
            NaiveDate::from_ymd_opt(2026, 11, 10)
        );
        assert_eq!(
            day_in("monday", today),
            NaiveDate::from_ymd_opt(2026, 11, 16)
        );
    }

    #[test]
    fn signed_out_changes_nothing() {
        let b = Arc::new(FakeCalendar::seeded());
        let c = OutlookCalendar::new(
            b.clone(),
            Box::new(|| Health::NotSignedIn),
            Box::new(crate::ms365::fixed_now),
        );
        assert_eq!(
            run(&c, "add", "add dentist friday 4pm")
                .unwrap_err()
                .to_string(),
            "Please sign in to Microsoft 365 again."
        );
        assert_eq!(b.all().unwrap().len(), 6);
    }
}

#[cfg(test)]
mod next_tests {
    use super::*;

    #[test]
    fn the_next_meeting_is_the_next_one_not_yet_started() {
        let c = OutlookCalendar::fake(Arc::new(FakeCalendar::seeded()));
        let args: Args = [("text".to_string(), "when is my next meeting".to_string())].into();
        let m = c.execute("agenda", &args).unwrap().0["message"].clone();
        // It is 10:00 on Monday: the 09:30 standup has started, the 15:00 review has not.
        assert_eq!(m, "Your next meeting is “Project review” at 15:00.");
    }

    #[test]
    fn heads_up_names_a_meeting_starting_soon_and_nothing_otherwise() {
        let c = OutlookCalendar::fake(Arc::new(FakeCalendar::seeded()));
        let none = c.execute("heads_up", &Args::new()).unwrap();
        // 10:00: the review is at 15:00, well outside ten minutes.
        assert_eq!(none.0["message"], "");
        let mut a = Args::new();
        a.insert("text".into(), "300".into());
        let some = c.execute("heads_up", &a).unwrap();
        assert!(
            some.0["message"].contains("Project review starts in"),
            "{:?}",
            some.0
        );
        assert!(some.0.contains_key("id"));
    }
}
