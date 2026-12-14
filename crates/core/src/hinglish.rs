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
    "mein",
];

/// Whole-sentence shapes that word-by-word translation gets wrong.
fn shape(tokens: &[String]) -> Option<String> {
    let t: Vec<&str> = tokens.iter().map(String::as_str).collect();
    let pos = |w: &[&str]| t.iter().position(|x| w.contains(x));
    let join = |s: &[&str]| s.join(" ");
    // "pune mein barish hogi kya" / "mausam kaisa hai" / "delhi ka mausam"
    if let Some(m) = pos(&["mausam", "barish", "baarish"]) {
        let rain = t[m] != "mausam";
        let place: Vec<&str> = t[..m]
            .iter()
            .copied()
            .filter(|w| !["mein", "me", "ka", "ki", "ke", "aaj", "kal"].contains(w))
            .collect();
        let when = if t.contains(&"kal") { " tomorrow" } else { "" };
        let what = if rain { "will it rain" } else { "weather" };
        return Some(if place.is_empty() {
            format!("{what}{when}")
        } else {
            format!("{what} in {}{when}", join(&place))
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

/// "kal subah 9 baje" -> "tomorrow at 9am".
fn time_phrase(tokens: &[String]) -> String {
    let mut day = "";
    let mut period = "";
    let mut hour = String::new();
    for t in tokens {
        match t.as_str() {
            "kal" => day = "tomorrow",
            "aaj" => day = "today",
            "parso" => day = "day after tomorrow",
            "subah" => period = "morning",
            "shaam" | "raat" | "dopahar" => period = "evening",
            t if t.chars().all(|c| c.is_ascii_digit()) => hour = t.to_string(),
            _ => {}
        }
    }
    if let Some(c) = clock_in(tokens) {
        hour = c.text;
    }
    let mut out: Vec<String> = Vec::new();
    if !day.is_empty() {
        out.push(day.to_string());
    }
    if !hour.is_empty() {
        out.push(format!("at {hour}"));
    } else if !period.is_empty() {
        out.push(period.to_string());
    }
    out.join(" ")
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

/// "mom ko call karna" -> "call mom"; otherwise the words as they are, minus filler.
fn subject(tokens: &[String]) -> String {
    let tokens = without_time(tokens);
    let kept: Vec<&str> = tokens
        .iter()
        .map(String::as_str)
        .filter(|t| !FILLER.contains(t))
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
    if !tokens.iter().any(|t| STRONG.contains(&t.as_str())) {
        return None;
    }

    if let Some(s) = shape(&tokens) {
        return Some(s);
    }

    // "<time> yaad dila do <what>": a reminder.
    if let Some(p) = tokens.iter().position(|t| t == "yaad") {
        let after = &tokens[p + 1..];
        let rest: Vec<String> = after
            .iter()
            .skip_while(|t| {
                [
                    "dila", "dilana", "dilao", "dilado", "dilaye", "do", "dena", "karna",
                ]
                .contains(&t.as_str())
            })
            .cloned()
            .collect();
        let when = time_phrase(&tokens[..p]);
        let what = subject(&rest);
        let when_after = if when.is_empty() {
            time_phrase(&rest)
        } else {
            String::new()
        };
        let when = if when.is_empty() { when_after } else { when };
        // "kal yaad dila do 6 baje …": the day is before "yaad" and the hour after it.
        let when = if clock_in(&tokens[..p]).is_none() && clock_in(&rest).is_some() {
            time_phrase(&tokens)
        } else {
            when
        };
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
    for (i, t) in tokens.iter().enumerate() {
        let t = t.as_str();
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
