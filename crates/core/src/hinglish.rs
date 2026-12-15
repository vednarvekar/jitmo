//! Hinglish (Hindi in Latin letters mixed with English) to the English the router and the
//! skills understand: "mujhe notepad open karo", "next gaana", "ek ghante ka timer",
//! "yaad dila do 6 baje mom ko call karna", "wifi band karo".
//!
//! Deliberately small and rule-based: a handful of very common words and sentence shapes
//! (verb last, "X ko Y karna", "N baje", times of day), and only when the sentence carries a
//! word that is clearly Hindi. Plain English is never touched.

/// Words that are clearly Hindi, never English: their presence says "translate this".
const STRONG: &[&str] = &[
    "mujhe", "karo", "kijiye", "kijiyega", "kholo", "bajao", "baja", "chalao", "chalu", "gaana",
    "gana", "ghante", "ghanta", "baje", "subah", "shaam", "raat", "yaad", "dilana", "dilao",
    "dila", "awaaz", "aawaz", "roko", "agla", "pichla", "karna", "batao", "dikhao", "dikha",
    "lagao", "laga", "kal", "parso", "aaj", "shuru", "mausam", "barish", "baarish", "kahan",
    "kaha", "naya", "nayi", "daalo", "dalo", "rakho", "rajdhani", "chand", "kab", "kaisa", "hogi",
    "mein", "dedh", "dhai", "aadha", "aadhe", "saade", "sava", "paune",
];

/// Whole-sentence shapes that word-by-word translation gets wrong.
fn shape(tokens: &[String]) -> Option<String> {
    let t: Vec<&str> = tokens.iter().map(String::as_str).collect();
    let pos = |w: &[&str]| t.iter().position(|x| w.contains(x));
    let join = |s: &[&str]| s.join(" ");
    // "pune mein barish hogi kya" / "mausam kaisa hai" / "delhi ka mausam"
    if let Some(m) = pos(&["mausam", "barish", "baarish"]) {
        let rain = t[m] != "mausam";
        let (when, used) = weather_when(tokens);
        let free = |i: usize| !used[i] && !WEATHER_STOP.contains(&t[i]);
        // "pune mein barish hogi", "delhi ka mausam"; or after it: "mausam batao pune mein".
        let mut place: Vec<&str> = (0..m).filter(|&i| free(i)).map(|i| t[i]).collect();
        if place.is_empty() {
            let after = &t[m + 1..];
            if let Some(end) = after.iter().position(|w| ["mein", "me", "ka"].contains(w)) {
                place = (0..end)
                    .filter(|&i| free(m + 1 + i))
                    .map(|i| after[i])
                    .collect();
            }
        }
        let what = if rain { "will it rain" } else { "weather" };
        let place = if place.is_empty() {
            String::new()
        } else {
            format!(" in {}", join(&place))
        };
        // The place regex of the weather code stops at "tomorrow" but not at "day after".
        return Some(if when == "day after tomorrow" {
            format!("{what} {when}{place}")
        } else if when.is_empty() {
            format!("{what}{place}")
        } else {
            format!("{what}{place} {when}")
        });
    }
    // "resume kahan hai" -> "find resume"
    if let Some(k) = pos(&["kahan", "kaha"]) {
        if k > 0 {
            return Some(format!("find {}", join(&t[..k])));
        }
    }
    // "mkbhd ka naya video" -> "open mkbhd's latest video"
    if let (Some(n), Some(v)) = (pos(&["naya", "nayi"]), pos(&["video", "vid", "videos"])) {
        let who: Vec<&str> = t[..n]
            .iter()
            .copied()
            .filter(|w| !["ka", "ki", "ke"].contains(w))
            .collect();
        if v > n && !who.is_empty() {
            return Some(format!("open {}'s latest video", join(&who)));
        }
    }
    // "report.pdf ko invoices mein daalo" -> "move report.pdf to invoices"
    if let (Some(ko), Some(mein), Some(_)) = (
        pos(&["ko"]),
        pos(&["mein", "me"]),
        pos(&["daalo", "dalo", "rakho", "daal", "rakh"]),
    ) {
        if ko > 0 && mein > ko + 1 {
            return Some(format!(
                "move {} to {}",
                join(&t[..ko]),
                join(&t[ko + 1..mein])
            ));
        }
    }
    // "bharat ki rajdhani kya hai" -> "what is the capital of bharat"
    if let Some(r) = pos(&["rajdhani"]) {
        let of: Vec<&str> = t[..r]
            .iter()
            .copied()
            .filter(|w| !["ki", "ka", "ke"].contains(w))
            .collect();
        if !of.is_empty() {
            let place = match join(&of).as_str() {
                "bharat" | "hindustan" => "india".to_string(),
                p => p.to_string(),
            };
            return Some(format!("what is the capital of {place}"));
        }
    }
    // "chand kab nikalega" -> "when is moonrise"
    if t.contains(&"chand") {
        return Some("when is moonrise today".to_string());
    }
    None
}

/// Words dropped because they only make the sentence polite or grammatical.
const FILLER: &[&str] = &[
    "mujhe", "karo", "kar", "kijiye", "kijiyega", "dena", "zara", "jaldi", "na", "ji", "hai",
    "hain", "ki", "ke", "liye", "lagao", "laga", "karna", "batao", "dikhao", "dikha", "ek", "ka",
];

/// Words after which a number word is a count ("ek ghante", "do minute").
const UNITS: &[&str] = &[
    "ghante", "ghanta", "minute", "min", "mint", "second", "sec", "din", "baar",
];

const VERBS: &[&str] = &[
    "open", "play", "pause", "resume", "skip", "search", "google", "lock", "mute", "unmute",
    "call", "send", "text", "message",
];

fn number(word: &str) -> Option<&'static str> {
    Some(match word {
        "ek" => "1",
        "do" => "2",
        "teen" => "3",
        "char" => "4",
        "paanch" | "panch" => "5",
        "chhe" | "che" => "6",
        "saat" => "7",
        "aath" => "8",
        "nau" => "9",
        "das" => "10",
        "gyarah" => "11",
        "barah" | "baarah" => "12",
        "pandrah" => "15",
        "bees" => "20",
        "tees" => "30",
        _ => return None,
    })
}

fn clean(w: &str) -> String {
    w.trim_matches(|c: char| !c.is_alphanumeric())
        .to_lowercase()
}

/// Words for the part of the day, which settle am or pm.
const PERIODS: &[&str] = &["subah", "shaam", "raat", "dopahar"];

/// A clock time said in Hindi, and the tokens (`start..end`) that said it.
struct Clock {
    start: usize,
    end: usize,
    /// "6", "6:30am".
    text: String,
}

/// "6 baje", "saade 6 baje", "dedh baje", "subah 6". The am or pm comes only from a
/// part-of-day word; with none, the reminder code asks which was meant.
fn clock_in(tokens: &[String]) -> Option<Clock> {
    let at = |i: usize| tokens.get(i).map_or("", String::as_str);
    let digits = |t: &str| !t.is_empty() && t.chars().all(|c| c.is_ascii_digit() || c == ':');
    let i = (0..tokens.len()).find(|&i| match at(i) {
        "dedh" | "dhai" => at(i + 1) == "baje",
        t if at(i + 1) == "baje" => number(t).is_some() || digits(t),
        // "subah 6": the part of the day marks the number as an hour.
        t => i > 0 && PERIODS.contains(&at(i - 1)) && digits(t),
    })?;
    let said = match at(i) {
        "dedh" => "1:30",
        "dhai" => "2:30",
        t => number(t).unwrap_or(t),
    };
    let (hour, minutes) = match said.split_once(':') {
        Some((h, m)) => (h.parse::<u32>().ok()?, Some(m.to_string())),
        None => (said.parse::<u32>().ok()?, None),
    };
    // "saade 6" is 6:30, "sava 6" is 6:15, "paune 6" is 5:45.
    let before = if i > 0 { at(i - 1) } else { "" };
    let (hour, minutes, start) = match before {
        "saade" | "sade" | "sadhe" => (hour, Some("30".to_string()), i - 1),
        "sava" | "sawa" => (hour, Some("15".to_string()), i - 1),
        "paune" | "pone" => {
            let earlier = if hour == 1 {
                12
            } else {
                hour.saturating_sub(1)
            };
            (earlier, Some("45".to_string()), i - 1)
        }
        _ => (hour, minutes, i),
    };
    let period = tokens.iter().find(|t| PERIODS.contains(&t.as_str()));
    let suffix = match period.map(String::as_str) {
        _ if !(1..=12).contains(&hour) => "",
        // "subah 12" and "dopahar 11" are around noon; "raat 2" is after midnight.
        Some("subah") if hour == 12 => "pm",
        Some("subah") => "am",
        Some("dopahar") if (9..=11).contains(&hour) => "am",
        Some("raat") if hour == 12 || hour <= 4 => "am",
        Some(_) => "pm",
        None => "",
    };
    let text = match minutes {
        Some(m) => format!("{hour}:{m}{suffix}"),
        None => format!("{hour}{suffix}"),
    };
    let end = if at(i + 1) == "baje" { i + 2 } else { i + 1 };
    Some(Clock { start, end, text })
}

/// The words that only say when ("9 baje", "kal", "subah"), with their numbers, removed.
fn without_time(tokens: &[String]) -> Vec<String> {
    let clock = clock_in(tokens);
    tokens
        .iter()
        .enumerate()
        .filter(|(i, t)| {
            !clock.as_ref().is_some_and(|c| (c.start..c.end).contains(i))
                && !["baje", "kal", "aaj", "parso"].contains(&t.as_str())
                && !PERIODS.contains(&t.as_str())
        })
        .map(|(_, t)| t.clone())
        .collect()
}

/// Words that only ask in the weather sentences, and "is" (this) before "weekend".
const WEATHER_STOP: &[&str] = &[
    "mein", "me", "ka", "ki", "ke", "ko", "kaisa", "kaisi", "kaise", "hai", "hain", "hoga", "hogi",
    "rahega", "rahegi", "kya", "batao", "bataiye", "dikhao", "mujhe", "please", "bahar", "aur",
    "mausam", "barish", "baarish", "abhi", "is", "iss", "aaj", "hafte", "weekend", "baad",
];

const WEEKDAYS: &[(&str, &str)] = &[
    ("somvar", "monday"),
    ("somwar", "monday"),
    ("mangalvar", "tuesday"),
    ("mangalwar", "tuesday"),
    ("budhvar", "wednesday"),
    ("budhwar", "wednesday"),
    ("guruvar", "thursday"),
    ("guruwar", "thursday"),
    ("veervar", "thursday"),
    ("shukravar", "friday"),
    ("shukrawar", "friday"),
    ("shanivar", "saturday"),
    ("shaniwar", "saturday"),
    ("ravivar", "sunday"),
    ("raviwar", "sunday"),
    ("itwar", "sunday"),
];

fn weekday_word(t: &str) -> Option<&'static str> {
    WEEKDAYS.iter().find(|(h, _)| *h == t).map(|(_, e)| *e)
}

/// "5", "paanch", "ek", "do" as digits.
fn count_word(t: &str) -> Option<String> {
    if !t.is_empty() && t.chars().all(|c| c.is_ascii_digit()) {
        return Some(t.to_string());
    }
    match t {
        "ek" => Some("1".into()),
        "do" => Some("2".into()),
        _ => number(t).map(str::to_string),
    }
}

/// "dedh ghante", "aadha minute", "saade teen minute", "paune do ghante" as (tokens used,
/// English): "90 minutes", "30 seconds", "210 seconds", "105 minutes". `None` unless a
/// unit of time follows.
fn fraction_at(tokens: &[String], i: usize) -> Option<(usize, String)> {
    let at = |j: usize| tokens.get(j).map_or("", String::as_str);
    let unit = |t: &str| match t {
        "ghante" | "ghanta" => Some(("hours", "minutes")),
        "minute" | "min" | "mint" => Some(("minutes", "seconds")),
        _ => None,
    };
    // In quarter and half units: (whole count, quarters of the unit to add or take away).
    let (whole, quarters, used) = match at(i) {
        "aadha" | "aadhe" => (0, 2, 1),
        "dedh" => (1, 2, 1),
        "dhai" => (2, 2, 1),
        "saade" | "sava" | "paune" => {
            let n = count_word(at(i + 1)).and_then(|n| n.parse::<i64>().ok());
            // "saade" is a half past, "sava" a quarter past, "paune" a quarter to.
            let q = match at(i) {
                "saade" => 2,
                "sava" => 1,
                _ => -1,
            };
            match n {
                Some(n) => (n, q, 2),
                None if q != 2 => (if q == 1 { 1 } else { 0 }, if q == 1 { 1 } else { 3 }, 1),
                None => return None,
            }
        }
        _ => return None,
    };
    let (_, small) = unit(at(i + used))?;
    // 1 hour is 60 minutes and 1 minute is 60 seconds: a quarter is 15 of the small unit.
    let amount = whole * 60 + quarters * 15;
    (amount > 0).then(|| (used + 1, format!("{amount} {small}")))
}

/// "2 din baad" and "aadhe ghante baad" as (tokens used, English): "in 2 days", "in 30 minutes".
fn relative_at(tokens: &[String], i: usize) -> Option<(usize, String)> {
    let at = |j: usize| tokens.get(j).map_or("", String::as_str);
    let unit = |t: &str| {
        Some(match t {
            "din" => "day",
            "hafte" | "hafta" => "week",
            "ghante" | "ghanta" => "hour",
            "minute" | "min" | "mint" => "minute",
            "second" | "sec" => "second",
            _ => return None,
        })
    };
    if at(i + 2) == "baad" {
        if let (Some(n), Some(u)) = (count_word(at(i)), unit(at(i + 1))) {
            let s = if n == "1" { "" } else { "s" };
            return Some((3, format!("in {n} {u}{s}")));
        }
    }
    if at(i + 1) == "ghante" && at(i + 2) == "baad" {
        let minutes = match at(i) {
            "aadha" | "aadhe" => 30,
            "dedh" => 90,
            "dhai" => 150,
            _ => return None,
        };
        return Some((3, format!("in {minutes} minutes")));
    }
    None
}

/// The day of a weather question, as English, and which tokens it used.
fn weather_when(tokens: &[String]) -> (String, Vec<bool>) {
    let mut used = vec![false; tokens.len()];
    let at = |j: usize| tokens.get(j).map_or("", String::as_str);
    let (mut day, mut period) = (String::new(), "");
    for i in 0..tokens.len() {
        if let Some((n, text)) = relative_at(tokens, i) {
            day = match text.as_str() {
                "in 1 day" => "tomorrow".into(),
                "in 2 days" => "day after tomorrow".into(),
                _ => text,
            };
            used[i..i + n].iter_mut().for_each(|u| *u = true);
            continue;
        }
        match at(i) {
            "kal" => (day, used[i]) = ("tomorrow".into(), true),
            "parso" => (day, used[i]) = ("day after tomorrow".into(), true),
            "aaj" => used[i] = true,
            "weekend" => {
                (day, used[i]) = ("this weekend".into(), true);
                if i > 0 && ["is", "iss"].contains(&at(i - 1)) {
                    used[i - 1] = true;
                }
            }
            "agle" | "agla" if ["hafte", "hafta"].contains(&at(i + 1)) => {
                day = "next week".into();
                used[i] = true;
                used[i + 1] = true;
            }
            "subah" | "shaam" | "raat" | "dopahar" => {
                (period, used[i]) = (tokens[i].as_str(), true)
            }
            _ => {}
        }
    }
    let part = match (day.as_str(), period) {
        (_, "") => String::new(),
        ("", "raat") => "tonight".into(),
        ("", p) => format!("this {}", period_word(p)),
        (d, p) => format!("{d} {}", period_word(p)),
    };
    // A part of the day already carries the day ("tomorrow morning", "this evening").
    (if part.is_empty() { day } else { part }, used)
}

fn period_word(p: &str) -> &'static str {
    match p {
        "subah" => "morning",
        "shaam" => "evening",
        "raat" => "night",
        _ => "afternoon",
    }
}

/// When a reminder is for, as English, and which tokens said it: "every day at 8am",
/// "on monday at 10", "in 2 days", "next week", "tomorrow at 6pm".
fn when_in(tokens: &[String]) -> (String, Vec<bool>) {
    let mut used = vec![false; tokens.len()];
    let at = |j: usize| tokens.get(j).map_or("", String::as_str);
    let (mut lead, mut day) = (String::new(), String::new());
    let mut i = 0;
    while i < tokens.len() {
        if let Some((n, text)) = relative_at(tokens, i) {
            lead = text;
            used[i..i + n].iter_mut().for_each(|u| *u = true);
            i += n;
            continue;
        }
        let t = at(i);
        match t {
            "har" if matches!(at(i + 1), "roz" | "din") => {
                lead = "every day".into();
                used[i] = true;
                used[i + 1] = true;
            }
            "roz" | "rozana" => (lead, used[i]) = ("every day".into(), true),
            "har" if weekday_word(at(i + 1)).is_some() => {
                lead = format!("every {}", weekday_word(at(i + 1)).unwrap_or(""));
                used[i] = true;
                used[i + 1] = true;
            }
            "agle" | "agla" if ["hafte", "hafta"].contains(&at(i + 1)) => {
                lead = "next week".into();
                used[i] = true;
                used[i + 1] = true;
            }
            "kal" => (day, used[i]) = ("tomorrow".into(), true),
            "aaj" => (day, used[i]) = ("today".into(), true),
            "parso" => (day, used[i]) = ("day after tomorrow".into(), true),
            w if weekday_word(w).is_some() && !used[i] => {
                day = format!("on {}", weekday_word(w).unwrap_or(""));
                used[i] = true;
                if at(i + 1) == "ko" {
                    used[i + 1] = true;
                }
            }
            _ => {}
        }
        i += 1;
    }
    let period = tokens
        .iter()
        .position(|t| PERIODS.contains(&t.as_str()))
        .inspect(|&p| used[p] = true)
        .map(|p| tokens[p].as_str());
    let mut clock = clock_in(tokens).map(|c| {
        used[c.start..c.end].iter_mut().for_each(|u| *u = true);
        format!("at {}", c.text)
    });
    // "kal 6 yaad dila do": a number beside the day or part of the day is the hour.
    if clock.is_none() {
        let near = |j: usize| {
            j < tokens.len()
                && (["kal", "aaj", "parso"].contains(&at(j)) || PERIODS.contains(&at(j)))
        };
        let counted = |j: usize| {
            ["log", "logon", "din", "minute", "ghante", "rupaye", "baar"].contains(&at(j + 1))
        };
        if let Some(j) = (0..tokens.len()).find(|&j| {
            !used[j]
                && !at(j).is_empty()
                && at(j).chars().all(|c| c.is_ascii_digit())
                && (j > 0 && near(j - 1) || near(j + 1))
                && !counted(j)
        }) {
            used[j] = true;
            clock = Some(format!("at {}", tokens[j]));
        }
    }
    let part = match (clock, period) {
        (Some(c), _) => c,
        (None, Some(p)) => {
            let repeating = lead.starts_with("every");
            match (p, day.as_str(), repeating) {
                ("subah", "", false) => "morning".into(),
                ("shaam", "", false) => "evening".into(),
                ("raat", "" | "today", false) => "tonight".into(),
                ("dopahar", "" | "today", false) => "this afternoon".into(),
                ("subah", _, false) => "morning".into(),
                ("shaam", _, false) => "evening".into(),
                (p, _, _) => format!(
                    "at {}",
                    match p {
                        "subah" => "9am",
                        "shaam" => "6pm",
                        "raat" => "8pm",
                        _ => "3pm",
                    }
                ),
            }
        }
        (None, None) => String::new(),
    };
    // "tonight" and "this afternoon" are whole phrases; "today tonight" is not.
    let day = if part == "tonight" || part.starts_with("this ") {
        String::new()
    } else {
        day
    };
    let words: Vec<String> = [lead, day, part]
        .into_iter()
        .filter(|w| !w.is_empty())
        .collect();
    (words.join(" "), used)
}

/// "rahul ko message karo ki main late aaunga" -> "message rahul saying main late aaunga".
/// The words to send are copied as said, never translated. `Some(Err(()))`: it is a message
/// but not one this can say safely, so the sentence is left as it is.
fn message_shape(tokens: &[String], said: &[String]) -> Option<Result<String, ()>> {
    let k = tokens.iter().position(|t| t == "ko")?;
    if !(1..=3).contains(&k) {
        return None;
    }
    let at = |j: usize| tokens.get(j).map_or("", String::as_str);
    let mut i = k + 1;
    let app = match at(i) {
        "whatsapp" => Some("whatsapp"),
        "message" | "msg" | "sms" | "text" => Some("message"),
        "mail" | "email" => Some("email"),
        _ => None,
    };
    if app.is_some() {
        i += 1;
        if matches!(at(i), "pe" | "par") {
            i += 1;
        }
    }
    let said_from = |from: usize, to: usize| {
        let from = if at(from) == "ki" { from + 1 } else { from };
        said.get(from..to.max(from))
            .map(|w| w.join(" "))
            .filter(|b| !b.is_empty())
    };
    let sends = matches!(at(i), "karo" | "bhejo" | "bhej" | "kar");
    let tells = matches!(at(i), "bolo" | "bol");
    let (app, body) = if (app.is_some() && (sends || tells)) || (app.is_none() && tells) {
        let mut j = i + 1;
        if matches!(at(j), "do" | "dena") {
            j += 1;
        }
        (app.unwrap_or("message"), said_from(j, tokens.len()))
    } else if matches!(at(tokens.len() - 1), "bolo" | "bol") && tokens.len() > k + 2 {
        ("message", said_from(k + 1, tokens.len() - 1))
    } else if at(tokens.len() - 2) == "bol" && at(tokens.len() - 1) == "do" {
        ("message", said_from(k + 1, tokens.len() - 2))
    } else {
        return None;
    };
    let who: Vec<&str> = tokens[..k]
        .iter()
        .map(String::as_str)
        .filter(|w| !matches!(*w, "mujhe" | "zara" | "please" | "na"))
        .collect();
    let timed = who.iter().any(|w| {
        w.chars().any(|c| c.is_ascii_digit())
            || ["kal", "aaj", "parso", "baje"].contains(w)
            || PERIODS.contains(w)
    });
    Some(match body {
        Some(b) if !who.is_empty() && !timed => Ok(format!("{app} {} saying {b}", who.join(" "))),
        _ => Err(()),
    })
}

/// "mom ko call karna" -> "call mom"; otherwise the words as they are, minus filler.
fn subject(tokens: &[String]) -> String {
    let tokens = without_time(tokens);
    let kept: Vec<&str> = tokens
        .iter()
        .map(String::as_str)
        // "dawai dena" (give the medicine) and "jaldi uthna" (get up early) say something.
        .filter(|t| !FILLER.contains(t) || matches!(*t, "dena" | "jaldi"))
        .collect();
    if let Some(i) = kept.iter().position(|t| *t == "ko") {
        let (who, what) = (&kept[..i], &kept[i + 1..]);
        if !who.is_empty() && what.len() == 1 && VERBS.contains(&what[0]) {
            return format!("{} {}", what[0], who.join(" "));
        }
    }
    kept.into_iter()
        .filter(|t| *t != "ko")
        .collect::<Vec<_>>()
        .join(" ")
}

/// The English for a Hinglish sentence, or `None` when it is not Hinglish.
pub fn to_english(text: &str) -> Option<String> {
    let tokens: Vec<String> = text
        .split_whitespace()
        .map(clean)
        .filter(|t| !t.is_empty())
        .collect();
    if !tokens
        .iter()
        .any(|t| STRONG.contains(&t.as_str()) || weekday_word(t).is_some())
    {
        return None;
    }
    let said: Vec<String> = text
        .split_whitespace()
        .filter(|w| !clean(w).is_empty())
        .map(str::to_string)
        .collect();
    let reminder = tokens.iter().position(|t| t == "yaad");

    // "rahul ko message karo ki main late aaunga": what is sent is never translated.
    if reminder.is_none() {
        if let Some(m) = message_shape(&tokens, &said) {
            return m.ok();
        }
    }
    // "mat" says not to: nothing here can do "do not", so the sentence is left as said.
    if tokens.iter().any(|t| t == "mat") {
        return None;
    }

    if let Some(s) = shape(&tokens) {
        return Some(s);
    }

    // "<time> yaad dila do <what>": a reminder.
    if let Some(p) = reminder {
        let mut skip = vec![false; tokens.len()];
        skip[p] = true;
        let mut j = p + 1;
        let mut did_do = false;
        while j < tokens.len() {
            let t = tokens[j].as_str();
            let is_do = t == "do" && !did_do;
            if !(is_do
                || [
                    "dila", "dilana", "dilao", "dilado", "dilaye", "dena", "karna",
                ]
                .contains(&t))
            {
                break;
            }
            did_do |= is_do;
            skip[j] = true;
            j += 1;
        }
        let rem: Vec<String> = tokens
            .iter()
            .zip(&skip)
            .filter(|(_, s)| !**s)
            .map(|(t, _)| t.clone())
            .collect();
        // The time can be said before or after "yaad dila do"; the rest is what to remember.
        let (when, used) = when_in(&rem);
        let left: Vec<String> = rem
            .iter()
            .zip(&used)
            .filter(|(_, u)| !**u)
            .map(|(t, _)| t.clone())
            .collect();
        let what = subject(&left);
        return Some(match (when.is_empty(), what.is_empty()) {
            (true, true) => "remind me".to_string(),
            (false, true) => format!("remind me {when}"),
            (true, false) => format!("remind me to {what}"),
            (false, false) => format!("remind me {when} to {what}"),
        });
    }

    // Everything else: translate word by word, then put the verb first.
    let mut words: Vec<String> = Vec::new();
    let mut verb_first: Option<&str> = None;
    let clock = clock_in(&tokens);
    let alarm = tokens.iter().any(|t| t == "alarm");
    let mut skip_to = 0;
    for (i, t) in tokens.iter().enumerate() {
        let t = t.as_str();
        if i < skip_to {
            continue;
        }
        // "dedh ghante" -> "90 minutes"
        if let Some((n, text)) = fraction_at(&tokens, i) {
            words.push(text);
            skip_to = i + n;
            continue;
        }
        if let Some(c) = &clock {
            // The time stays where it was said, as "at 6am".
            if i == c.start {
                if words.last().is_none_or(|w| w != "at") {
                    words.push("at".into());
                }
                words.push(c.text.clone());
            }
            if (c.start..c.end).contains(&i) || PERIODS.contains(&t) {
                continue;
            }
        }
        let next_is_unit = tokens
            .get(i + 1)
            .is_some_and(|n| UNITS.contains(&n.as_str()));
        match t {
            "kholo" | "khol" => verb_first = Some("open"),
            "bajao" | "baja" | "chalao" | "chala" => verb_first = Some("play"),
            "roko" | "ruko" => verb_first = Some("pause"),
            "dikhao" | "dikha" => verb_first = Some("show"),
            "gaana" | "gana" => words.push("song".into()),
            "ghante" | "ghanta" => words.push("hour".into()),
            "chalu" | "shuru" => words.push("on".into()),
            "band" => words.push("off".into()),
            "awaaz" | "aawaz" => words.push("volume".into()),
            "kam" => words.push("down".into()),
            "badhao" | "badha" | "zyada" | "tez" => words.push("up".into()),
            "agla" => words.push("next".into()),
            "pichla" | "pehle" => words.push("previous".into()),
            "kal" => words.push("tomorrow".into()),
            "aaj" => words.push("today".into()),
            "parso" => words.push("day after tomorrow".into()),
            // An alarm "kal shaam" with no hour still says which part of the day.
            "subah" if alarm => words.push("morning".into()),
            "shaam" if alarm => words.push("evening".into()),
            // "ek" and "do" are a count only right before a unit; elsewhere they are
            // filler ("do" also means "give": "timer laga do").
            "ek" | "do" => {
                if next_is_unit {
                    words.push(if t == "ek" { "1" } else { "2" }.into());
                }
            }
            _ => {
                if let Some(n) = number(t) {
                    words.push(n.into());
                } else if !FILLER.contains(&t) && t != "ko" && t != "baje" {
                    words.push(t.to_string());
                }
            }
        }
    }
    if let Some(v) = verb_first {
        words.insert(0, v.to_string());
    } else if let Some(last) = words.last().cloned() {
        // "notepad open" -> "open notepad"
        if VERBS.contains(&last.as_str()) && words.len() > 1 {
            words.pop();
            words.insert(0, last);
        }
    }
    let out = words.join(" ");
    (!out.is_empty() && out != text.trim().to_lowercase()).then_some(out)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn common_hinglish_requests_become_english() {
        for (said, want) in [
            ("mujhe notepad open karo", "open notepad"),
            ("notepad kholo", "open notepad"),
            ("kesariya bajao", "play kesariya"),
            ("next gaana", "next song"),
            ("agla gaana", "next song"),
            ("wifi band karo", "wifi off"),
            ("bluetooth chalu karo", "bluetooth on"),
            ("awaaz kam karo", "volume down"),
            ("awaaz badhao", "volume up"),
            ("ek ghante ka timer", "1 hour timer"),
            ("timer laga do 10 minute ka", "timer 10 minute"),
            (
                "mujhe kal subah 9 baje yaad dilana meeting hai",
                "remind me tomorrow at 9am to meeting",
            ),
            (
                "yaad dila do 6 baje mom ko call karna",
                "remind me at 6 to call mom",
            ),
            (
                "kal shaam 6 baje yaad dila do bijli ka bill",
                "remind me tomorrow at 6pm to bijli bill",
            ),
            ("pune mein barish hogi kya", "will it rain in pune"),
            ("mausam kaisa hai", "weather"),
            ("kal delhi ka mausam", "weather in delhi tomorrow"),
            ("resume kahan hai", "find resume"),
            ("mkbhd ka naya video", "open mkbhd's latest video"),
            (
                "report.pdf ko invoices mein daalo",
                "move report.pdf to invoices",
            ),
            ("bharat ki rajdhani kya hai", "what is the capital of india"),
            ("chand kab nikalega", "when is moonrise today"),
        ] {
            assert_eq!(to_english(said).as_deref(), Some(want), "{said}");
        }
    }

    #[test]
    fn the_said_hour_is_kept() {
        for (said, want) in [
            ("6 baje alarm lagao", "at 6 alarm"),
            ("kal 6 baje alarm lagao", "tomorrow at 6 alarm"),
            ("kal subah 6 baje alarm lagao", "tomorrow at 6am alarm"),
            ("shaam 6 baje alarm lagao", "at 6pm alarm"),
            ("kal subah 6 alarm lagao", "tomorrow at 6am alarm"),
            ("alarm lagao 6 baje kal", "alarm at 6 tomorrow"),
            ("parso 6 baje alarm", "day after tomorrow at 6 alarm"),
            ("do baje alarm lagao", "at 2 alarm"),
            ("barah baje alarm", "at 12 alarm"),
            ("raat 12 baje alarm", "at 12am alarm"),
            ("raat 2 baje alarm", "at 2am alarm"),
            ("raat 9 baje alarm", "at 9pm alarm"),
            ("dopahar 11 baje alarm", "at 11am alarm"),
            ("saade 6 baje alarm", "at 6:30 alarm"),
            ("sava 6 baje alarm", "at 6:15 alarm"),
            ("subah paune 6 baje alarm", "at 5:45am alarm"),
            ("dedh baje alarm", "at 1:30 alarm"),
            ("kal shaam alarm lagao", "tomorrow evening alarm"),
            (
                "kal saade 6 baje yaad dila do mom ko call karna",
                "remind me tomorrow at 6:30 to call mom",
            ),
            (
                "kal yaad dila do 6 baje mom ko call karna",
                "remind me tomorrow at 6 to call mom",
            ),
        ] {
            assert_eq!(to_english(said).as_deref(), Some(want), "{said}");
        }
    }

    #[test]
    fn reminders_keep_when_how_often_and_what() {
        for (said, want) in [
            (
                "yaad dilana 2 din baad bill bharna hai",
                "remind me in 2 days to bill bharna",
            ),
            (
                "mujhe 10 minute baad yaad dilana",
                "remind me in 10 minutes",
            ),
            (
                "aadhe ghante baad yaad dilao paani peena",
                "remind me in 30 minutes to paani peena",
            ),
            (
                "har roz subah 8 baje yaad dilana yoga",
                "remind me every day at 8am to yoga",
            ),
            (
                "somvar ko 10 baje yaad dilana meeting",
                "remind me on monday at 10 to meeting",
            ),
            (
                "agle hafte yaad dilana rent dena hai",
                "remind me next week to rent dena",
            ),
            (
                "raat ko yaad dilana phone charge karna",
                "remind me tonight to phone charge",
            ),
            (
                "kal raat yaad dilana phone charge karna",
                "remind me tomorrow at 8pm to phone charge",
            ),
            (
                "kal yaad dila do mummy ko dawai dena",
                "remind me tomorrow to mummy dawai dena",
            ),
            (
                "mummy ko dawai dena yaad dilana",
                "remind me to mummy dawai dena",
            ),
        ] {
            assert_eq!(to_english(said).as_deref(), Some(want), "{said}");
        }
    }

    #[test]
    fn messages_are_sent_as_said() {
        for (said, want) in [
            (
                "mom ko message karo ki khana kha liya",
                "message mom saying khana kha liya",
            ),
            (
                "amit ko message karo kal nahi aa paunga",
                "message amit saying kal nahi aa paunga",
            ),
            (
                "team ko bolo ki kal subah 10 baje milenge",
                "message team saying kal subah 10 baje milenge",
            ),
            (
                "rohit ko do baje aane ko bolo",
                "message rohit saying do baje aane ko",
            ),
            (
                "papa ko whatsapp karo ki main ghar pahunch gaya",
                "whatsapp papa saying main ghar pahunch gaya",
            ),
            (
                "sir ko mail karo ki aaj chutti chahiye",
                "email sir saying aaj chutti chahiye",
            ),
        ] {
            assert_eq!(to_english(said).as_deref(), Some(want), "{said}");
        }
    }

    #[test]
    fn half_and_quarter_lengths_become_whole_ones() {
        for (said, want) in [
            ("dedh ghante ka timer", "90 minutes timer"),
            ("dhai ghante ka timer lagao", "150 minutes timer"),
            ("aadhe ghante ka timer laga do", "30 minutes timer"),
            ("aadha ghanta ka timer", "30 minutes timer"),
            ("aadha minute ka timer", "30 seconds timer"),
            ("dedh minute ka timer", "90 seconds timer"),
            ("saade teen minute ka timer", "210 seconds timer"),
            ("saade 3 ghante ka timer", "210 minutes timer"),
            ("sava ghante ka timer", "75 minutes timer"),
            ("sava do ghante ka timer", "135 minutes timer"),
            ("paune ghante ka timer", "45 minutes timer"),
            ("paune do ghante ka timer", "105 minutes timer"),
            ("chai ke liye dedh minute ka timer", "chai 90 seconds timer"),
        ] {
            assert_eq!(to_english(said).as_deref(), Some(want), "{said}");
        }
    }

    #[test]
    fn a_no_is_left_for_the_app_to_read() {
        for said in [
            "yaad mat dilana",
            "volume kam mat karo",
            "mute mat karo",
            "kal subah alarm mat lagao",
        ] {
            assert_eq!(to_english(said), None, "{said}");
        }
    }

    #[test]
    fn weather_keeps_the_day_and_the_place() {
        for (said, want) in [
            (
                "parso delhi ka mausam kaisa rahega",
                "weather day after tomorrow in delhi",
            ),
            ("do din baad ka mausam", "weather day after tomorrow"),
            ("teen din baad ka mausam", "weather in 3 days"),
            ("shaam ko barish hogi kya", "will it rain this evening"),
            (
                "kal shaam pune mein barish hogi kya",
                "will it rain in pune tomorrow evening",
            ),
            ("is weekend goa ka mausam", "weather in goa this weekend"),
            ("mausam kaisa hai delhi mein", "weather in delhi"),
            ("aaj raat barish hogi", "will it rain tonight"),
        ] {
            assert_eq!(to_english(said).as_deref(), Some(want), "{said}");
        }
    }

    #[test]
    fn plain_english_is_never_touched() {
        for said in [
            "open spotify",
            "do it now",
            "turn the volume up",
            "play band of horses",
            "set a 10 minute timer",
            "remind me to call mom at 6pm",
            "what is the weather",
            "",
        ] {
            assert_eq!(to_english(said), None, "{said}");
        }
    }
}
