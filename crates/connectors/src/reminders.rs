//! `reminders`: set a reminder or a timer (tasks R1 and R2).
//!
//! The connector only records the reminder in the database. The app's scheduler
//! shows a Windows notification when it is due, so a reminder still fires
//! after the command bar is closed. Undo deletes the reminder.
//!
//! The action reads the user's whole request (`text`) and works out the time
//! and what to be reminded of with [`parse`].

use crate::repeat::{find_clock, find_repeat, next_after, with_clock, Repeat};
use crate::{ActionSpec, Args, ConnError, Connector, Health, Output};
use chrono::{DateTime, Datelike, Duration, Local, NaiveTime, TimeZone, Utc, Weekday};
use jitmo_store::Store;
use regex::Regex;
use std::path::PathBuf;

/// What the user asked for.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Parsed {
    pub due: DateTime<Local>,
    /// What to say when it fires.
    pub what: String,
    pub timer: bool,
    pub repeat: Option<Repeat>,
}

const ASK_WHEN: &str = "When should I remind you? Try “remind me to call mom at 6pm”.";

/// The longest length accepted in "in N hours" and timers: 7 days in seconds.
const MAX_LENGTH_SECS: f64 = 7.0 * 86_400.0;

fn dur_unit(unit: &str) -> Duration {
    match unit.chars().next() {
        Some('h') => Duration::hours(1),
        Some('s') => Duration::seconds(1),
        _ => Duration::minutes(1),
    }
}

/// "10 minutes", "an hour", "half an hour", "1 hour 30 minutes" -> total.
pub(crate) fn durations(text: &str) -> Option<(Duration, Vec<(usize, usize)>)> {
    let re = Regex::new(
        r"(?i)\b(half an|half a|an|a|one|\d+(?:\.\d+)?)\s*[- ]?\s*(hours?|hrs?|h|minutes?|mins?|m|seconds?|secs?)\b",
    )
    .ok()?;
    let mut total = Duration::zero();
    let mut spans = Vec::new();
    for c in re.captures_iter(text) {
        let n = c.get(1)?.as_str().to_lowercase();
        let unit = dur_unit(&c.get(2)?.as_str().to_lowercase());
        let count = match n.as_str() {
            "half an" | "half a" => 0.5,
            "an" | "a" | "one" => 1.0,
            x => x.parse::<f64>().ok()?,
        };
        // Bounded: a typo such as 1000000000000000000000 minutes must not overflow time
        // arithmetic (it used to panic), and a minus sign is not a length.
        let secs = count * unit.num_seconds() as f64;
        if !secs.is_finite() || secs < 0.0 || secs > MAX_LENGTH_SECS {
            return None;
        }
        let m = c.get(0)?;
        if let Some(rest) = text[..m.start()].strip_suffix('-') {
            if rest.is_empty() || rest.ends_with(char::is_whitespace) {
                return None;
            }
        }
        total += Duration::seconds(secs.round() as i64);
        spans.push((m.start(), m.end()));
    }
    (total > Duration::zero()).then_some((total, spans))
}

/// Month number for "jan", "january", "sept"...
fn month_number(word: &str) -> Option<u32> {
    let w = word.to_lowercase();
    [
        "jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec",
    ]
    .iter()
    .position(|m| w.starts_with(m))
    .map(|i| i as u32 + 1)
}

/// The next date at or after `today` that has this day of the month.
fn next_day_of_month(today: chrono::NaiveDate, day: u32) -> Option<chrono::NaiveDate> {
    let mut month_start = today.with_day(1)?;
    for _ in 0..13 {
        if let Some(d) = month_start.with_day(day) {
            if d > today {
                return Some(d);
            }
        }
        month_start = month_start.checked_add_months(chrono::Months::new(1))?;
    }
    None
}

/// A date found in the text, and the part of the text it came from.
type FoundDate = (chrono::NaiveDate, (usize, usize));

/// Dates beyond today/tomorrow/weekday: "in 2 days", "in 3 weeks", "next week",
/// "15 nov", "nov 15th", "15th of november", "on the 1st". Returns the date and the
/// part of the text it came from. `Ok(None)` when there is none.
fn calendar_date(text: &str, today: chrono::NaiveDate) -> Result<Option<FoundDate>, String> {
    let bad = |e: regex::Error| e.to_string();
    // "in 2 days" / "in 3 weeks"
    let rel = Regex::new(r"(?i)\bin\s+(\d{1,3})\s*(day|days|week|weeks)\b").map_err(bad)?;
    if let Some(c) = rel.captures(text) {
        let n: i64 = c[1]
            .parse()
            .map_err(|_| "That is too far away.".to_string())?;
        let days = if c[2].to_lowercase().starts_with('w') {
            n * 7
        } else {
            n
        };
        if !(1..=365).contains(&days) {
            return Err("I can remind you up to a year ahead.".into());
        }
        let m = c.get(0).ok_or("date")?;
        return Ok(Some((today + Duration::days(days), (m.start(), m.end()))));
    }
    // "next week": the coming Monday.
    let next_week = Regex::new(r"(?i)\bnext\s+week\b").map_err(bad)?;
    if let Some(m) = next_week.find(text) {
        let mut d = today;
        loop {
            d = d.succ_opt().ok_or("date")?;
            if d.weekday() == Weekday::Mon {
                return Ok(Some((d, (m.start(), m.end()))));
            }
        }
    }
    const MONTH: &str = r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)";
    let day_first = Regex::new(&format!(
        r"(?i)\b(?:on\s+)?(?:the\s+)?(\d{{1,2}})(?:st|nd|rd|th)?\s*(?:of\s+)?{MONTH}\b"
    ))
    .map_err(bad)?;
    let month_first = Regex::new(&format!(
        r"(?i)\b(?:on\s+)?{MONTH}\s+(?:the\s+)?(\d{{1,2}})(?:st|nd|rd|th)?\b"
    ))
    .map_err(bad)?;
    let found = day_first
        .captures(text)
        .and_then(|c| {
            Some((
                c.get(0)?,
                c.get(1)?.as_str().parse::<u32>().ok()?,
                month_number(c.get(2)?.as_str())?,
            ))
        })
        .or_else(|| {
            month_first.captures(text).and_then(|c| {
                Some((
                    c.get(0)?,
                    c.get(2)?.as_str().parse::<u32>().ok()?,
                    month_number(c.get(1)?.as_str())?,
                ))
            })
        });
    if let Some((m, day, month)) = found {
        let mut year = today.year();
        let mut date =
            chrono::NaiveDate::from_ymd_opt(year, month, day).ok_or("That date doesn't exist.")?;
        if date < today {
            year += 1;
            date = chrono::NaiveDate::from_ymd_opt(year, month, day)
                .ok_or("That date doesn't exist.")?;
        }
        return Ok(Some((date, (m.start(), m.end()))));
    }
    // "on the 1st", "on 15th": the next time that day of the month comes round.
    let dom = Regex::new(
        r"(?i)\b(?:on\s+)?the\s+(\d{1,2})(?:st|nd|rd|th)\b|\bon\s+(\d{1,2})(?:st|nd|rd|th)\b",
    )
    .map_err(bad)?;
    if let Some(c) = dom.captures(text) {
        let day: u32 = c
            .get(1)
            .or_else(|| c.get(2))
            .and_then(|d| d.as_str().parse().ok())
            .ok_or("date")?;
        let m = c.get(0).ok_or("date")?;
        let date = next_day_of_month(today, day).ok_or("That date doesn't exist.")?;
        return Ok(Some((date, (m.start(), m.end()))));
    }
    Ok(None)
}

pub(crate) fn weekday(word: &str) -> Option<Weekday> {
    Some(match word {
        "monday" | "mon" => Weekday::Mon,
        "tuesday" | "tue" | "tues" => Weekday::Tue,
        "wednesday" | "wed" => Weekday::Wed,
        "thursday" | "thu" | "thur" | "thurs" => Weekday::Thu,
        "friday" | "fri" => Weekday::Fri,
        "saturday" | "sat" => Weekday::Sat,
        "sunday" | "sun" => Weekday::Sun,
        _ => return None,
    })
}

fn local_at(date: chrono::NaiveDate, h: u32, m: u32) -> Option<DateTime<Local>> {
    let t = NaiveTime::from_hms_opt(h, m, 0)?;
    Local.from_local_datetime(&date.and_time(t)).earliest()
}

/// Words whose following number is a name, not an hour: "gate 5", "chapter 6".
const NUMBERED: &[&str] = &[
    "gate", "chapter", "page", "room", "flat", "floor", "unit", "lesson", "episode", "season",
    "part", "phase", "sprint", "level", "module", "round", "version", "building", "block", "tower",
    "wing", "seat", "lab", "class", "table", "bus", "train", "flight", "platform", "route",
    "terminal", "exercise", "question", "section", "no", "number", "day", "week", "top", "iphone",
    "windows", "on", "vs",
];

/// Words that make the number before them a count or a date: "6 people", "15 nov".
const COUNTED: &[&str] = &[
    "min",
    "mins",
    "minute",
    "minutes",
    "hour",
    "hours",
    "hr",
    "hrs",
    "sec",
    "secs",
    "second",
    "seconds",
    "day",
    "days",
    "week",
    "weeks",
    "month",
    "months",
    "year",
    "years",
    "km",
    "kms",
    "people",
    "persons",
    "members",
    "times",
    "rs",
    "rupees",
    "jan",
    "january",
    "feb",
    "february",
    "mar",
    "march",
    "apr",
    "april",
    "may",
    "jun",
    "june",
    "jul",
    "july",
    "aug",
    "august",
    "sep",
    "sept",
    "september",
    "oct",
    "october",
    "nov",
    "november",
    "dec",
    "december",
];

/// Whether the number between `before` and `after` names or counts something.
fn not_an_hour(before: &str, after: &str) -> bool {
    let bare = |w: &str| {
        w.trim_matches(|c: char| !c.is_alphanumeric())
            .to_lowercase()
    };
    let prev = before.split_whitespace().last().map(bare);
    let mut next = after.split_whitespace().map(bare);
    let (first, second) = (next.next(), next.next());
    // "1 on 1"
    let one_on_one = first.as_deref() == Some("on")
        && second.is_some_and(|w| w.starts_with(|c: char| c.is_ascii_digit()));
    prev.is_some_and(|w| NUMBERED.contains(&w.as_str()))
        || first.is_some_and(|w| COUNTED.contains(&w.as_str()))
        || one_on_one
}

/// A number with no "at" or am/pm that sits right beside the day word, as (hour, start, end):
/// "tomorrow 6 gym", "gym 6 tomorrow". "chapter 6 tomorrow" has none.
fn hour_beside_day(
    text: &str,
    day_start: usize,
    day_end: usize,
) -> Result<Option<(u32, usize, usize)>, String> {
    let bad = |e: regex::Error| e.to_string();
    let after =
        Regex::new(r"(?i)^\s+(?:(?:morning|afternoon|evening|night)\s+)?(\d{1,2})(?:$|[\s.,!?])")
            .map_err(bad)?;
    if let Some(n) = after.captures(&text[day_end..]).and_then(|c| c.get(1)) {
        let (s, e) = (day_end + n.start(), day_end + n.end());
        let h: u32 = n.as_str().parse().unwrap_or(99);
        if (1..=23).contains(&h) && !not_an_hour("", &text[e..]) {
            return Ok(Some((h, s, e)));
        }
    }
    // Before the day only 1 to 12: a larger number there is more likely part of a name.
    let before = Regex::new(r"(?:^|\s)(\d{1,2})\s+$").map_err(bad)?;
    if let Some(n) = before.captures(&text[..day_start]).and_then(|c| c.get(1)) {
        let h: u32 = n.as_str().parse().unwrap_or(99);
        if (1..=12).contains(&h) && !not_an_hour(&text[..n.start()], "") {
            return Ok(Some((h, n.start(), n.end())));
        }
    }
    Ok(None)
}

/// In what is left of an alarm request, a lone number is the hour: "tomorrow 6" becomes
/// "tomorrow at 6", so it is used or asked about, never dropped for a default hour.
fn alarm_hour(rest: &str) -> Result<String, String> {
    let bad = |e: regex::Error| e.to_string();
    // A number beside a month or a length is a date, not an hour.
    let date = Regex::new(
        r"\b(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?|days?|weeks?|months?)\b",
    )
    .map_err(bad)?;
    if date.is_match(rest) {
        return Ok(rest.to_string());
    }
    // "6 30" is 6:30.
    let rest = Regex::new(r"\b(\d{1,2}) ([0-5]\d)\b")
        .map_err(bad)?
        .replace(rest, "$1:$2")
        .into_owned();
    let mut words: Vec<&str> = rest.split(' ').collect();
    let hours: Vec<usize> = (0..words.len())
        .filter(|&i| {
            let w = words[i].trim_end_matches(['.', ',', '!', '?']);
            w.len() <= 2
                && w.parse::<u32>().is_ok_and(|h| h <= 23)
                && !not_an_hour(&words[..i].join(" "), &words[i + 1..].join(" "))
        })
        .collect();
    if let [i] = hours[..] {
        if i == 0 || !["at", "until", "till"].contains(&words[i - 1]) {
            words.insert(i, "at");
        }
    }
    Ok(words.join(" "))
}

/// Work out when and what from a request such as "remind me to call mom at 6pm".
pub fn parse(text: &str, now: DateTime<Local>) -> Result<Parsed, String> {
    // "ten minutes", "fifteen min", "one hour": number words before a unit become digits.
    let digits;
    let text = if ["min", "hour", "hr", "sec"]
        .iter()
        .any(|u| text.to_lowercase().contains(u))
    {
        digits = crate::local_calc::number_words_to_digits(text);
        digits.as_str()
    } else {
        text
    };
    let lower = text.to_lowercase();
    // "set alarm for 1 min" is a timer; "set alarm for 7am" rings at that time.
    if lower.contains("alarm") && !lower.contains("timer") {
        if durations(text).is_some() {
            return parse(&lower.replace("alarm", "timer"), now);
        }
        let rest = Regex::new(r"(?i)\b(set|an?|my|the|new|alarm|for|me|please|wake|up)\b")
            .map_err(|e| e.to_string())?
            .replace_all(&lower, "")
            .split_whitespace()
            .collect::<Vec<_>>()
            .join(" ");
        if !rest.is_empty() {
            let rest = alarm_hour(&rest)?;
            match parse(&format!("remind me {rest} to ring"), now) {
                Ok(p) => {
                    return Ok(Parsed {
                        what: "Alarm".to_string(),
                        ..p
                    })
                }
                Err(e) if e.starts_with("Which time did you mean") => return Err(e),
                Err(_) => {}
            }
        }
    }
    let is_timer = lower.contains("timer");
    let mut cut: Vec<(usize, usize)> = Vec::new();

    if !is_timer {
        if let Some(p) = parse_repeating(text, now)? {
            return Ok(p);
        }
    }

    // Relative: "timer for 10 minutes", "in 20 minutes", "a 10-minute timer".
    if let Some((total, spans)) = durations(text) {
        let relative = is_timer || lower.contains(" in ") || lower.starts_with("in ");
        if relative {
            if is_timer && total > Duration::hours(24) {
                return Err("A timer can run for up to 24 hours.".into());
            }
            cut.extend(spans);
            if let Ok(re) = Regex::new(r"(?i)\b(?:in|for)\b") {
                cut.extend(re.find_iter(text).map(|m| (m.start(), m.end())));
            }
            return Ok(Parsed {
                due: now + total,
                what: if is_timer {
                    "Timer".to_string()
                } else {
                    clean(text, &cut)
                },
                timer: is_timer,
                repeat: None,
            });
        }
    }
    if is_timer {
        // Days and weeks: say why, not "how long".
        if Regex::new(r"(?i)\b\d*\s*(?:days?|weeks?|months?)\b")
            .map_err(|e| e.to_string())?
            .is_match(text)
        {
            return Err(
                "A timer can run for up to 24 hours. For longer, say “remind me in 2 days to …”."
                    .into(),
            );
        }
        // "timer until 6pm": the time of day it should go off.
        let until = Regex::new(r"(?i)\b(?:until|till|at)\b")
            .map_err(|e| e.to_string())?
            .replace_all(&lower.replace("timer", ""), "at")
            .to_string();
        if until.contains("at") {
            match parse(&format!("remind me to ring {until}"), now) {
                Ok(p) => {
                    return Ok(Parsed {
                        what: "Timer".to_string(),
                        timer: true,
                        ..p
                    })
                }
                // "timer until 6": morning or evening? The caller asks.
                Err(e) if e.starts_with("Which time did you mean") => return Err(e),
                Err(_) => {}
            }
        }
        // "timer 5": a lone number means minutes (a minus sign is never a length).
        if text.contains('-') {
            return Err("How long should the timer run? Try “set a 10-minute timer”.".into());
        }
        if let Some(c) = Regex::new(r"\b(\d{1,3})\b")
            .map_err(|e| e.to_string())?
            .captures(text)
        {
            if let Ok(n) = c[1].parse::<i64>() {
                if (1..=999).contains(&n) {
                    return Ok(Parsed {
                        due: now + Duration::minutes(n),
                        what: "Timer".to_string(),
                        timer: true,
                        repeat: None,
                    });
                }
            }
        }
        return Err("How long should the timer run? Try “set a 10-minute timer”.".into());
    }

    // A day that has gone cannot be reminded about; saying so beats setting it for today.
    if Regex::new(r"(?i)\byesterday\b")
        .map_err(|e| e.to_string())?
        .is_match(text)
    {
        return Err("That day has already passed.".into());
    }

    // Day words.
    let day_re = Regex::new(
        r"(?i)\b(today|tonight|day after tomorrow|tomorrow|tmrw|tmr|tomorow|tommorow|tomorrw|2morrow|2moro|this (?:morning|afternoon|evening)|(?:next |on )?(monday|tuesday|wednesday|thursday|friday|saturday|sunday|mon|tue|tues|wed|thu|thur|thurs|fri|sat|sun))\b",
    )
    .map_err(|e| e.to_string())?;
    let mut date = now.date_naive();
    let mut explicit_day = false;
    let mut day_default_hour: Option<u32> = None;
    if let Some(c) = day_re.captures(text) {
        let whole = c
            .get(0)
            .map(|m| m.as_str().to_lowercase())
            .unwrap_or_default();
        let m = c.get(0).ok_or("no day")?;
        cut.push((m.start(), m.end()));
        explicit_day = true;
        if matches!(
            whole.as_str(),
            "tomorrow" | "tmrw" | "tmr" | "tomorow" | "tommorow" | "tomorrw" | "2morrow" | "2moro"
        ) {
            date = date.succ_opt().ok_or("date")?;
        } else if whole == "day after tomorrow" {
            date = date.succ_opt().and_then(|d| d.succ_opt()).ok_or("date")?;
        } else if whole == "tonight" {
            day_default_hour = Some(20);
        } else if whole.starts_with("this morning") {
            day_default_hour = Some(9);
        } else if whole.starts_with("this afternoon") {
            day_default_hour = Some(15);
        } else if whole.starts_with("this evening") {
            day_default_hour = Some(18);
        } else if let Some(wd) = c.get(2).and_then(|w| weekday(&w.as_str().to_lowercase())) {
            let mut d = date;
            loop {
                d = d.succ_opt().ok_or("date")?;
                if d.weekday() == wd {
                    break;
                }
            }
            date = d;
        }
    }
    // "in 2 days", "next week", "15 nov", "on the 1st".
    if let Some((d, span)) = calendar_date(text, now.date_naive())? {
        date = d;
        explicit_day = true;
        cut.push(span);
    }
    let morning = Regex::new(r"(?i)\b(?:in the )?morning\b")
        .map_err(|e| e.to_string())?
        .find(text);
    let evening = Regex::new(r"(?i)\b(?:in the )?evening\b")
        .map_err(|e| e.to_string())?
        .find(text);

    // Clock time: "at 6pm", "6:30 pm", "at 6", "noon", "midnight".
    let clock_re = Regex::new(
        r"(?i)\b(?:(?:at|until|till)\s+)?(\d{1,2})(?::(\d{2}))?\s*(a\.?m\.?|p\.?m\.?)?\b|\b(noon|midnight)\b",
    )
    .map_err(|e| e.to_string())?;
    let mut found_clock: Option<(u32, u32, Option<bool>)> = None; // hour, minute, is_pm
    for c in clock_re.captures_iter(text) {
        let whole = c.get(0).ok_or("no match")?;
        let ampm = c.get(3).map(|a| a.as_str().to_lowercase().starts_with('p'));
        let lw = whole.as_str().to_lowercase();
        let has_at = lw.starts_with("at") || lw.starts_with("until") || lw.starts_with("till");
        if let Some(w) = c.get(4) {
            let noon = w.as_str().eq_ignore_ascii_case("noon");
            found_clock = Some((12, 0, Some(noon)));
            cut.push((whole.start(), whole.end()));
            break;
        }
        let h: u32 = c.get(1).and_then(|x| x.as_str().parse().ok()).unwrap_or(99);
        let m: u32 = c.get(2).and_then(|x| x.as_str().parse().ok()).unwrap_or(0);
        // A bare number counts only after "at" or with am/pm or a colon, so
        // "call mom 2 times" is not a time.
        if h <= 23 && m < 60 && (has_at || ampm.is_some() || c.get(2).is_some()) {
            found_clock = Some((h, m, ampm));
            cut.push((whole.start(), whole.end()));
            break;
        }
    }

    // "tomorrow 6 gym": a number beside the day, naming and counting nothing, is the hour.
    if found_clock.is_none() {
        if let Some(day) = day_re.find(text) {
            if let Some((h, start, end)) = hour_beside_day(text, day.start(), day.end())? {
                found_clock = Some((h, 0, None));
                cut.push((start, end));
            }
        }
    }

    let (hour, minute, ampm) = match (found_clock, day_default_hour) {
        (Some(t), _) => t,
        (None, Some(h)) => (h, 0, Some(h >= 12)),
        (None, None) if explicit_day || morning.is_some() || evening.is_some() => {
            // "tomorrow", "tomorrow morning": a sensible default hour.
            let h = if evening.is_some() { 18 } else { 9 };
            if let Some(m) = morning.or(evening) {
                cut.push((m.start(), m.end()));
            }
            (h, 0, Some(h >= 12))
        }
        _ => return Err(ASK_WHEN.into()),
    };
    if let Some(m) = morning.or(evening) {
        cut.push((m.start(), m.end()));
    }
    // "at 8 in the morning", "this evening at 6", "tomorrow afternoon at 3": the words say
    // which half of the day, so nothing is left to ask.
    let ampm = match ampm {
        Some(a) => Some(a),
        None if morning.is_some() && evening.is_none() => Some(false),
        None if evening.is_some() && morning.is_none() => Some(true),
        None => {
            let pm_word = Regex::new(r"(?i)\b(?:in the )?(afternoon|night)\b")
                .map_err(|e| e.to_string())?
                .find(text);
            match (day_default_hour, pm_word) {
                (Some(h), _) => Some(h >= 12),
                (None, Some(m)) => {
                    cut.push((m.start(), m.end()));
                    Some(true)
                }
                (None, None) => None,
            }
        }
    };
    // A bare hour ("remind me at 3") could be morning or afternoon, and a wrong guess
    // (3 in the morning) would never be noticed until it rings. Ask, in words: "3 in the
    // afternoon", never "am or pm". 12 is noon; 13 to 23 and 0 are already clear.
    if ampm.is_none() && (1..=11).contains(&hour) && minute < 60 {
        // The morning one is left out when it has already gone by today.
        let morning_gone = !explicit_day && local_at(date, hour, minute).is_none_or(|t| t <= now);
        let only = if morning_gone { " pm only" } else { "" };
        return Err(format!(
            "Which time did you mean? ({hour}:{minute:02}{only})"
        ));
    }

    // A bare 12 means noon.
    let ampm = if ampm.is_none() && hour == 12 {
        Some(true)
    } else {
        ampm
    };

    // Resolve am/pm. With none given (only 0 and 13 to 23 reach here), the hour is as typed.
    let due = match ampm {
        _ if hour > 12 || hour == 0 => local_at(date, hour % 24, minute),
        Some(pm) => {
            let h24 = match (hour % 12, pm) {
                (h, true) => h + 12,
                (h, false) => h,
            };
            local_at(date, h24, minute)
        }
        None => {
            let (am, pm) = (hour % 12, hour % 12 + 12);
            let candidates = [local_at(date, am, minute), local_at(date, pm, minute)];
            let mut best = candidates
                .iter()
                .flatten()
                .filter(|t| **t > now)
                .min()
                .copied();
            if best.is_none() {
                best = local_at(date.succ_opt().ok_or("date")?, am, minute);
            }
            best
        }
    };
    let mut due = due.ok_or("That time doesn't exist (clocks change).")?;
    if due <= now {
        if explicit_day {
            return Err("That time has already passed.".into());
        }
        due += Duration::days(1);
    }
    let what = clean(text, &cut);
    if what == "Reminder" {
        // A time with nothing to be reminded of: ask, do not save a blank reminder.
        return Err("What should I remind you about? Try “remind me at 6pm to call mom”.".into());
    }
    Ok(Parsed {
        due,
        what,
        timer: false,
        repeat: None,
    })
}

/// "every day at 9am", "every Monday at 10", "every 2 hours": `Ok(None)` if the request does not repeat.
fn parse_repeating(text: &str, now: DateTime<Local>) -> Result<Option<Parsed>, String> {
    let Some(found) = find_repeat(text)? else {
        return Ok(None);
    };
    // Blank out the repeat words (same length, so offsets stay valid).
    let (start, end) = found.span;
    let mut masked = text.to_string();
    masked.replace_range(start..end, &" ".repeat(end - start));
    let mut cut = vec![found.span];
    let rule = match find_clock(&masked, &mut cut).or(found.preset) {
        Some((h, m)) => with_clock(found.rule, h, m),
        None => found.rule,
    };
    let now_utc = now.with_timezone(&Utc);
    let due = match rule {
        Repeat::Every(n) => now_utc + Duration::minutes(i64::from(n)),
        _ => next_after(rule, now_utc, now_utc, &Local).ok_or("That time doesn't exist.")?,
    };
    Ok(Some(Parsed {
        due: due.with_timezone(&Local),
        what: clean(text, &cut),
        timer: false,
        repeat: Some(rule),
    }))
}

/// Remove the time words and "remind me to", leaving what to remember.
fn clean(text: &str, cut: &[(usize, usize)]) -> String {
    let mut cuts = cut.to_vec();
    cuts.sort_unstable();
    let mut out = String::new();
    let mut at = 0;
    for (s, e) in cuts {
        if s >= at {
            out.push_str(&text[at..s]);
            out.push(' ');
            at = e;
        }
    }
    out.push_str(&text[at..]);
    let lead = Regex::new(r"(?i)^\s*(?:please\s+)?(?:can you\s+)?(?:remind me|reminder|set a reminder)\s*(?:to|about|abt|that|of)?\s*")
        .expect("regex");
    let s = lead.replace(&out, "").to_string();
    // "every Monday at 10 to send the report" leaves a dangling "to".
    // "set a reminder for 7pm to pay rent" leaves "for to pay rent".
    let s = Regex::new(r"(?i)^\s*(?:for\s+)?to\s+")
        .expect("regex")
        .replace(&s, "")
        .to_string();
    let s = s.split_whitespace().collect::<Vec<_>>().join(" ");
    let s = s.trim_matches(|c: char| c.is_ascii_punctuation() || c.is_whitespace());
    if s.is_empty() {
        "Reminder".to_string()
    } else {
        // Sentence case for the notification.
        let mut ch = s.chars();
        ch.next()
            .map(|f| f.to_uppercase().collect::<String>() + ch.as_str())
            .unwrap_or_default()
    }
}

fn describe_when(due: DateTime<Local>, now: DateTime<Local>) -> String {
    let day = if due.date_naive() == now.date_naive() {
        "today".to_string()
    } else if Some(due.date_naive()) == now.date_naive().succ_opt() {
        "tomorrow".to_string()
    } else {
        due.format("%A %-d %B").to_string()
    };
    format!("{} {}", due.format("%-I:%M %p"), day)
}

fn describe_length(d: Duration) -> String {
    let secs = d.num_seconds();
    let (h, m, s) = (secs / 3600, secs % 3600 / 60, secs % 60);
    let mut parts = Vec::new();
    if h > 0 {
        parts.push(format!("{h} hour{}", if h == 1 { "" } else { "s" }));
    }
    if m > 0 {
        parts.push(format!("{m} minute{}", if m == 1 { "" } else { "s" }));
    }
    if s > 0 {
        parts.push(format!("{s} second{}", if s == 1 { "" } else { "s" }));
    }
    parts.join(" ")
}

pub fn utc_text(t: DateTime<Local>) -> String {
    t.with_timezone(&Utc)
        .format("%Y-%m-%dT%H:%M:%SZ")
        .to_string()
}

pub struct Reminders {
    db: PathBuf,
    key: Option<jitmo_store::Key>,
    now: Box<dyn Fn() -> DateTime<Local> + Send + Sync>,
}

impl Reminders {
    /// `db` is the same database file the app uses.
    pub fn new(db: PathBuf) -> Self {
        Reminders {
            db,
            key: None,
            now: Box::new(Local::now),
        }
    }

    /// Database key, when the file is encrypted.
    pub fn with_key(mut self, key: jitmo_store::Key) -> Self {
        self.key = Some(key);
        self
    }

    pub fn with_now(mut self, now: impl Fn() -> DateTime<Local> + Send + Sync + 'static) -> Self {
        self.now = Box::new(now);
        self
    }

    fn store(&self) -> Result<Store, ConnError> {
        Store::open(&self.db, self.key.as_ref())
            .map_err(|e| ConnError::Failed(format!("I couldn't open the reminders: {e}")))
    }
}

/// The sentence the model's typed values make (`length` for a timer; `what` and `when` for a
/// reminder), when it gave them.
fn typed_sentence(args: &Args) -> Option<String> {
    let typed = |k: &str| args.get(k).map(|v| v.trim()).filter(|v| !v.is_empty());
    if let Some(length) = typed("length") {
        return Some(format!("set a timer for {length}"));
    }
    let (what, when) = (typed("what")?, typed("when")?);
    let what = what.strip_prefix("to ").unwrap_or(what);
    Some(format!("remind me to {what} {when}"))
}

/// The user's own sentence first, as the rules read it. Only when the rules cannot find a part
/// (no length, no time, nothing to be reminded of) do the model's typed values stand in. A
/// question the rules ask ("Which time did you mean?" for "at 6") stays a question: the
/// model's guess must not answer it.
fn parse_request(args: &Args, now: DateTime<Local>) -> Result<Parsed, ConnError> {
    let text = args
        .get("text")
        .ok_or_else(|| ConnError::MissingArg("text".into()))?;
    match parse(text, now) {
        Ok(p) => Ok(p),
        Err(e) if e.starts_with("Which time did you mean") => Err(ConnError::Failed(e)),
        Err(e) => match typed_sentence(args) {
            Some(s) => parse(&s, now).map_err(|_| ConnError::Failed(e)),
            None => Err(ConnError::Failed(e)),
        },
    }
}

impl Connector for Reminders {
    fn id(&self) -> &str {
        "reminders"
    }

    fn actions(&self) -> Vec<ActionSpec> {
        vec![ActionSpec {
            name: "set".into(),
            required_args: vec!["text".into()],
        }]
    }

    fn health(&self) -> Health {
        Health::Ready
    }

    fn execute(&self, action: &str, args: &Args) -> Result<Output, ConnError> {
        if action != "set" {
            return Err(ConnError::UnknownAction(action.to_string()));
        }
        let now = (self.now)();
        let p = parse_request(args, now)?;
        let id = self
            .store()?
            .add_reminder_repeating(
                &utc_text(p.due),
                &p.what,
                p.repeat.map(Repeat::to_rule).as_deref(),
            )
            .map_err(|e| ConnError::Failed(format!("I couldn't save the reminder: {e}")))?;
        let message = if let Some(r) = p.repeat {
            format!(
                "Reminder set for {}: {}. Repeats {}.",
                describe_when(p.due, now),
                p.what,
                r.describe()
            )
        } else if p.timer {
            format!("Timer set for {}.", describe_length(p.due - now))
        } else {
            format!(
                "Reminder set for {}: {}.",
                describe_when(p.due, now),
                p.what
            )
        };
        Ok(Output(
            [
                ("message".to_string(), message),
                ("id".to_string(), id.to_string()),
            ]
            .into(),
        ))
    }

    fn check(&self, action: &str, args: &Args) -> Result<bool, ConnError> {
        if action != "set" {
            return Err(ConnError::UnknownAction(action.to_string()));
        }
        let p = parse_request(args, (self.now)())?;
        let pending = self
            .store()?
            .pending_reminders()
            .map_err(|e| ConnError::Failed(e.to_string()))?;
        Ok(pending.iter().any(|r| r.text == p.what))
    }

    fn undo(&self, action: &str, output: &Output) -> Option<Result<(), ConnError>> {
        if action != "set" {
            return None;
        }
        let id: i64 = output.0.get("id")?.parse().ok()?;
        Some(self.store().and_then(|s| {
            s.delete_reminder(id)
                .map_err(|e| ConnError::Failed(e.to_string()))
        }))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Sunday 8 Nov 2026, 14:00 local.
    fn now() -> DateTime<Local> {
        Local.with_ymd_and_hms(2026, 11, 8, 14, 0, 0).unwrap()
    }

    fn p(text: &str) -> Parsed {
        parse(text, now()).unwrap_or_else(|e| panic!("{text}: {e}"))
    }

    fn hm(t: DateTime<Local>) -> (u32, u32, u32) {
        use chrono::Timelike;
        (t.day(), t.hour(), t.minute())
    }

    #[test]
    fn t37_remind_me_at_6pm() {
        let r = p("Remind me to call mom at 6pm.");
        assert_eq!(hm(r.due), (8, 18, 0));
        assert_eq!(r.what, "Call mom");
        assert!(!r.timer);
    }

    #[test]
    fn a_bare_hour_asks_which_part_of_the_day() {
        // "at 6", "at 3": never guessed (3 in the morning would never be wanted).
        for said in ["remind me abt mom call at 6", "remind me to stretch at 3"] {
            let e = parse(said, now()).unwrap_err();
            assert!(e.starts_with("Which time did you mean?"), "{said}: {e}");
        }
        assert_eq!(
            parse("remind me at 3:30 to call", now()).unwrap_err(),
            "Which time did you mean? (3:30 pm only)"
        );
    }

    #[test]
    fn words_or_am_pm_settle_the_part_of_the_day() {
        let r = p("remind me to stretch at 3pm");
        assert_eq!(hm(r.due), (8, 15, 0));
        // "this evening at 6" and "tomorrow morning at 8" say which half of the day.
        assert_eq!(hm(p("remind me this evening at 6 to eat").due), (8, 18, 0));
        assert_eq!(
            hm(p("remind me tomorrow morning at 8 to run").due),
            (9, 8, 0)
        );
        assert_eq!(
            hm(p("remind me tomorrow afternoon at 3 to call").due),
            (9, 15, 0)
        );
        // Noon is not asked about, and 24-hour times are clear.
        assert_eq!(hm(p("remind me at 12 to eat").due), (9, 12, 0));
        assert_eq!(hm(p("remind me at 15:00 to call").due), (8, 15, 0));
    }
    #[test]
    fn more_date_forms_are_understood_and_the_impossible_ones_refused() {
        let n = now();
        let p = |t: &str| parse(t, n);
        // Misspelt tomorrow no longer means today.
        for t in [
            "remind me to call mom at 6pm tmrw",
            "remind me to call mom at 6pm tommorow",
            "remind me to call mom tomorow at 6pm",
        ] {
            let r = p(t).unwrap();
            assert_eq!(
                r.due.date_naive(),
                n.date_naive().succ_opt().unwrap(),
                "{t}"
            );
            assert_eq!(r.what, "Call mom", "{t}");
        }
        let after = p("remind me the day after tomorrow at 9am to renew").unwrap();
        assert_eq!(after.due.date_naive(), n.date_naive() + Duration::days(2));
        let in_two = p("remind me in 2 days to renew passport").unwrap();
        assert_eq!(in_two.due.date_naive(), n.date_naive() + Duration::days(2));
        assert_eq!(in_two.what, "Renew passport");
        let week = p("remind me next week to call mom").unwrap();
        assert_eq!(week.due.weekday(), Weekday::Mon);
        assert!(week.due > n);
        let dated = p("remind me on 15 nov at 3pm to call mom").unwrap();
        assert_eq!((dated.due.month(), dated.due.day()), (11, 15));
        assert_eq!(dated.what, "Call mom");
        let dated = p("remind me dec 3rd to pay rent").unwrap();
        assert_eq!((dated.due.month(), dated.due.day()), (12, 3));
        let first = p("remind me on the 1st to pay rent").unwrap();
        assert_eq!(first.due.day(), 1);
        assert!(first.due > n);
        // Refused with a reason, not turned into something else.
        assert!(p("remind me yesterday at 5pm to call")
            .unwrap_err()
            .contains("passed"));
        assert!(p("remind me on 31 feb to x").is_err());
        assert!(p("remind me in 0 days to x").is_err());
        // A time with nothing to remind about asks what.
        assert!(p("remind me at 6pm")
            .unwrap_err()
            .contains("What should I remind you about"));
    }

    #[test]
    fn timers_in_more_wordings() {
        use chrono::Timelike;
        let n = now();
        let p = |t: &str| parse(t, n);
        for (said, minutes) in [
            ("set a timer for ten minutes", 10),
            ("timer for fifteen min", 15),
            ("timer for twenty five minutes", 25),
            ("timer 5", 5),
            ("timer 5 min", 5),
            ("1 hour timer", 60),
        ] {
            let r = p(said).unwrap_or_else(|e| panic!("{said}: {e}"));
            assert!(r.timer, "{said}");
            assert_eq!(r.due, n + Duration::minutes(minutes), "{said}");
        }
        // "until 6pm": a timer that goes off at 6pm.
        let until = p("timer until 6pm").unwrap();
        assert!(until.timer && until.what == "Timer");
        assert_eq!((until.due.hour(), until.due.minute()), (18, 0));
        // Days: a reason, not "how long".
        assert!(p("timer for 2 days").unwrap_err().contains("24 hours"));
        assert_eq!(
            p("set a reminder for 7pm to pay rent").unwrap().what,
            "Pay rent"
        );
        // No length at all still asks.
        assert!(p("set timer for").unwrap_err().contains("How long"));
    }

    #[test]
    fn absurd_or_negative_lengths_are_refused_not_panicked_on() {
        // Used to panic inside chrono and take the engine down.
        let huge = parse("set a timer for 1000000000000000000000 minutes", now());
        assert!(huge.is_err(), "{huge:?}");
        assert!(parse("timer for 9e9999 hours", now()).is_err());
        // A minus sign is not a length.
        assert!(parse("timer for -5 minutes", now()).is_err());
        // Over a day is refused for a timer, with a reason.
        let long = parse("timer for 99999 hours", now()).unwrap_err();
        assert!(
            long.contains("24 hours") || long.contains("How long"),
            "{long}"
        );
        let day = parse("timer for 25 hours", now()).unwrap_err();
        assert!(day.contains("24 hours"), "{day}");
        // A hyphen inside "10-minute" is fine.
        assert!(parse("set a 10-minute timer", now()).is_ok());
        assert!(parse("remind me in 2 hours to stretch", now()).is_ok());
    }

    #[test]
    fn t38_ten_minute_timer() {
        let r = p("Set a 10-minute timer.");
        assert!(r.timer);
        assert_eq!(r.due, now() + Duration::minutes(10));
        assert_eq!(r.what, "Timer");
    }

    #[test]
    fn timer_forms() {
        assert_eq!(
            p("timer for 1 hour 30 minutes").due,
            now() + Duration::minutes(90)
        );
        assert_eq!(p("set a timer for an hour").due, now() + Duration::hours(1));
        assert_eq!(
            p("start a half an hour timer").due,
            now() + Duration::minutes(30)
        );
        assert_eq!(p("45 second timer").due, now() + Duration::seconds(45));
    }

    #[test]
    fn relative_reminders() {
        let r = p("remind me in 20 minutes to check the oven");
        assert_eq!(r.due, now() + Duration::minutes(20));
        assert_eq!(r.what, "Check the oven");
    }

    #[test]
    fn day_words_and_weekdays() {
        let r = p("remind me tomorrow at 9am to send the report");
        assert_eq!(hm(r.due), (9, 9, 0));
        assert_eq!(r.what, "Send the report");
        let r = p("remind me on friday at 3:30pm to book the table");
        assert_eq!(hm(r.due), (13, 15, 30));
        let r = p("remind me tomorrow morning to water the plants");
        assert_eq!(hm(r.due), (9, 9, 0));
        let r = p("remind me tonight to lock up");
        assert_eq!(hm(r.due), (8, 20, 0));
    }

    #[test]
    fn noon_and_twenty_four_hour_times() {
        assert_eq!(hm(p("remind me tomorrow at noon to eat").due), (9, 12, 0));
        assert_eq!(hm(p("remind me at 17:45 to leave").due), (8, 17, 45));
    }

    #[test]
    fn t73_no_time_asks_when() {
        let e = parse("Remind me later.", now()).unwrap_err();
        assert!(e.starts_with("When should I remind you?"), "{e}");
    }

    #[test]
    fn numbers_that_are_not_times_are_not_times() {
        assert!(parse("remind me to call mom 2 times", now()).is_err());
    }

    #[test]
    fn a_timer_with_no_length_asks_how_long() {
        assert!(parse("set a timer", now())
            .unwrap_err()
            .starts_with("How long"));
    }

    #[test]
    fn a_time_earlier_today_with_a_named_day_is_refused() {
        let e = parse("remind me today at 9am to jog", now()).unwrap_err();
        assert_eq!(e, "That time has already passed.");
    }

    // --- connector ---

    fn temp_db(name: &str) -> PathBuf {
        let d = std::env::temp_dir().join(format!("jitmo-rem-{name}-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&d);
        std::fs::create_dir_all(&d).unwrap();
        d.join("jitmo.db")
    }

    fn args(text: &str) -> Args {
        [("text".to_string(), text.to_string())].into()
    }

    #[test]
    fn set_saves_check_passes_and_undo_deletes() {
        let db = temp_db("set");
        let c = Reminders::new(db.clone()).with_now(now);
        let out = c
            .execute("set", &args("Remind me to call mom at 6pm."))
            .unwrap();
        assert_eq!(
            out.0["message"],
            "Reminder set for 6:00 PM today: Call mom."
        );
        assert!(c
            .check("set", &args("Remind me to call mom at 6pm."))
            .unwrap());
        let s = Store::open(&db, None).unwrap();
        assert_eq!(s.pending_reminders().unwrap().len(), 1);
        c.undo("set", &out).unwrap().unwrap();
        assert!(s.pending_reminders().unwrap().is_empty());
        assert!(!c
            .check("set", &args("Remind me to call mom at 6pm."))
            .unwrap());
        let _ = std::fs::remove_dir_all(db.parent().unwrap());
    }

    #[test]
    fn timer_message_names_the_length() {
        let db = temp_db("timer");
        let c = Reminders::new(db.clone()).with_now(now);
        let out = c.execute("set", &args("Set a 10-minute timer.")).unwrap();
        assert_eq!(out.0["message"], "Timer set for 10 minutes.");
        let due = Store::open(&db, None).unwrap().pending_reminders().unwrap();
        assert_eq!(due[0].due_at, utc_text(now() + Duration::minutes(10)));
        let _ = std::fs::remove_dir_all(db.parent().unwrap());
    }

    #[test]
    fn the_sentence_comes_first_and_typed_values_fill_in() {
        let typed = |pairs: &[(&str, &str)]| -> Args {
            pairs
                .iter()
                .map(|(k, v)| (k.to_string(), v.to_string()))
                .collect()
        };
        assert_eq!(
            typed_sentence(&typed(&[("length", "4 minutes")])).as_deref(),
            Some("set a timer for 4 minutes")
        );
        assert_eq!(
            typed_sentence(&typed(&[
                ("what", "to call mom"),
                ("when", "tomorrow at 9am")
            ]))
            .as_deref(),
            Some("remind me to call mom tomorrow at 9am")
        );
        assert_eq!(typed_sentence(&typed(&[("what", "stretch")])), None);
        // The rules read the sentence: a cut-short typed length does not win.
        let p = parse_request(
            &typed(&[
                ("text", "timer for 1 hour 30 minutes"),
                ("length", "1 hour"),
            ]),
            now(),
        )
        .unwrap();
        assert_eq!(p.due - now(), Duration::minutes(90));
        // A question the rules ask stays a question; the model's guess does not answer it.
        let e = parse_request(
            &typed(&[
                ("text", "remind me at 6 to call mom"),
                ("what", "call mom"),
                ("when", "6pm"),
            ]),
            now(),
        )
        .unwrap_err();
        assert!(e.to_string().starts_with("Which time did you mean"), "{e}");
        let db = temp_db("typed");
        let c = Reminders::new(db.clone()).with_now(now);
        let a = typed(&[
            ("text", "chai ke liye timer laga do"),
            ("length", "10 minutes"),
        ]);
        assert_eq!(
            c.execute("set", &a).unwrap().0["message"],
            "Timer set for 10 minutes."
        );
        let _ = std::fs::remove_dir_all(db.parent().unwrap());
    }

    #[test]
    fn repeating_reminders_parse_with_their_rule() {
        // now(): Sunday 8 Nov 2026, 14:00 local.
        let r = p("remind me every day at 9am to take vitamins");
        assert_eq!(r.repeat, Some(Repeat::Daily(9, 0)));
        assert_eq!(r.what, "Take vitamins");
        assert_eq!(hm(r.due), (9, 9, 0), "9am today has passed: tomorrow");

        let r = p("every Monday at 10 to send the report");
        assert_eq!(r.repeat, Some(Repeat::Weekly(Weekday::Mon, 10, 0)));
        assert_eq!(r.what, "Send the report");
        assert_eq!(hm(r.due), (9, 10, 0), "Monday 9 Nov");

        let r = p("remind me every 2 hours to drink water");
        assert_eq!(r.repeat, Some(Repeat::Every(120)));
        assert_eq!(r.due, now() + Duration::hours(2));
        assert_eq!(r.what, "Drink water");

        let r = p("remind me to stand up every weekday at 8:30am");
        assert_eq!(r.repeat, Some(Repeat::Weekdays(8, 30)));
        assert_eq!(r.what, "Stand up");

        let r = p("remind me to stretch every evening");
        assert_eq!(r.repeat, Some(Repeat::Daily(18, 0)));
    }

    #[test]
    fn a_repeat_under_five_minutes_is_refused() {
        let e = parse("remind me every 3 minutes to blink", now()).unwrap_err();
        assert!(e.contains("at least 5 minutes"), "{e}");
    }

    #[test]
    fn plain_reminders_do_not_repeat() {
        assert_eq!(p("Remind me to call mom at 6pm.").repeat, None);
        assert_eq!(p("Set a 10-minute timer.").repeat, None);
    }

    #[test]
    fn repeating_set_stores_the_rule_says_so_and_undo_deletes_the_series() {
        let db = temp_db("repeat");
        let c = Reminders::new(db.clone()).with_now(now);
        let out = c
            .execute("set", &args("remind me every day at 9am to take vitamins"))
            .unwrap();
        assert_eq!(
            out.0["message"],
            "Reminder set for 9:00 AM tomorrow: Take vitamins. Repeats every day at 9:00 AM."
        );
        let s = Store::open(&db, None).unwrap();
        let pending = s.pending_reminders().unwrap();
        assert_eq!(pending[0].repeat.as_deref(), Some("daily 09:00"));
        // The scheduler re-arms by keeping the same id, so Undo removes the series.
        s.reschedule_reminder(pending[0].id, "2099-01-01T09:00:00Z")
            .unwrap();
        c.undo("set", &out).unwrap().unwrap();
        assert!(s.pending_reminders().unwrap().is_empty());
        let _ = std::fs::remove_dir_all(db.parent().unwrap());
    }

    #[test]
    fn nothing_is_saved_when_the_time_is_unclear() {
        let db = temp_db("unclear");
        let c = Reminders::new(db.clone()).with_now(now);
        assert!(c.execute("set", &args("Remind me later.")).is_err());
        assert!(Store::open(&db, None)
            .unwrap()
            .pending_reminders()
            .unwrap()
            .is_empty());
        let _ = std::fs::remove_dir_all(db.parent().unwrap());
    }
}

#[cfg(test)]
mod alarm_tests {
    use super::*;
    use chrono::TimeZone;

    fn now() -> DateTime<Local> {
        Local.with_ymd_and_hms(2026, 11, 8, 14, 0, 0).unwrap()
    }

    #[test]
    fn an_alarm_for_a_length_is_a_timer() {
        for said in [
            "set alarm for 1min",
            "set alarm for 1 min",
            "alarm for 5 minutes",
            "set an alarm for 10 mins",
            "set alarm 30 sec",
        ] {
            let p = parse(said, now()).unwrap_or_else(|e| panic!("{said}: {e}"));
            assert!(p.timer, "{said}");
            assert!(
                p.due > now() && p.due < now() + Duration::minutes(11),
                "{said}"
            );
        }
    }

    #[test]
    fn a_bare_alarm_hour_is_asked_about_not_dropped() {
        // The English that "6 baje alarm lagao" and friends become, and nearby wordings.
        for (said, hour) in [
            ("at 6 alarm", "(6:00"),
            ("tomorrow at 6 alarm", "(6:00"),
            ("tomorrow 6 alarm", "(6:00"),
            ("6 tomorrow alarm", "(6:00"),
            ("alarm friday 6", "(6:00"),
            ("set an alarm for tomorrow 6", "(6:00"),
            ("tomorrow 6 30 alarm", "(6:30"),
            ("tomorrow at 6:30 alarm", "(6:30"),
            ("remind me tomorrow 6 to call mom", "(6:00"),
        ] {
            let e = parse(said, now()).expect_err(said);
            assert!(e.starts_with("Which time did you mean?"), "{said}: {e}");
            assert!(e.contains(hour), "{said}: {e}");
        }
    }

    #[test]
    fn an_alarm_uses_the_said_hour() {
        // now(): Sunday 8 Nov 2026, 14:00.
        for (said, day, hour, minute) in [
            ("tomorrow at 6am alarm", 9, 6, 0),
            ("tomorrow at 6pm alarm", 9, 18, 0),
            ("at 6pm alarm", 8, 18, 0),
            ("tomorrow morning 6 alarm", 9, 6, 0),
            ("alarm 6 tomorrow evening", 9, 18, 0),
            ("day after tomorrow at 7am alarm", 10, 7, 0),
            ("alarm tomorrow 18", 9, 18, 0),
            // A date's number is not an hour.
            ("alarm on 15 nov", 15, 9, 0),
        ] {
            let p = parse(said, now()).unwrap_or_else(|e| panic!("{said}: {e}"));
            assert_eq!(p.what, "Alarm", "{said}");
            let want = Local
                .with_ymd_and_hms(2026, 11, day, hour, minute, 0)
                .unwrap();
            assert_eq!(p.due, want, "{said}");
        }
    }

    #[test]
    fn a_number_beside_the_day_is_the_hour_unless_it_names_something() {
        for said in [
            "remind me tomorrow 6 gym",
            "remind me gym 6 tomorrow",
            "remind me friday 6 gym",
            "alarm for gym 6 tomorrow",
        ] {
            let e = parse(said, now()).expect_err(said);
            assert!(e.starts_with("Which time did you mean?"), "{said}: {e}");
        }
        for (said, what) in [
            ("remind me to review chapter 6 tomorrow", "Review chapter 6"),
            ("remind me tomorrow to review chapter 6", "Review chapter 6"),
            ("remind me to visit flat 4 tomorrow", "Visit flat 4"),
            (
                "remind me tomorrow 10 people are coming",
                "10 people are coming",
            ),
            ("remind me tomorrow 1 on 1 with Raj", "1 on 1 with Raj"),
            ("alarm for gate 5 tomorrow", "Alarm"),
            ("alarm for flight 22 tomorrow", "Alarm"),
        ] {
            let p = parse(said, now()).unwrap_or_else(|e| panic!("{said}: {e}"));
            assert_eq!(p.what, what, "{said}");
            let nine = Local.with_ymd_and_hms(2026, 11, 9, 9, 0, 0).unwrap();
            assert_eq!(p.due, nine, "{said}");
        }
    }

    #[test]
    fn an_alarm_for_a_time_rings_then() {
        let p = parse("set alarm for 7am", now()).unwrap();
        assert_eq!(p.what, "Alarm");
        assert!(!p.timer);
        // A bare hour is asked about, like any other.
        assert!(parse("set alarm for 7", now())
            .unwrap_err()
            .starts_with("Which time did you mean?"));
    }
}
