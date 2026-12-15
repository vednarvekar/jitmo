//! The structured reader: a small model tuned to say what a request wants as
//! `{"action": .., "what": .., "details": ..}`. The engine uses its action as a second opinion
//! on the router's tool. The names and their order are what the model was trained on, so do
//! not reword them without training it again.

use jitmo_core::llm::Reading;

/// Action name the model writes, and the skill it means.
pub const ACTIONS: &[(&str, &str)] = &[
    ("open app", "apps.open"),
    ("open website", "browser.site"),
    ("search the web", "browser.search"),
    ("latest youtube video", "browser.youtube_latest"),
    ("calculate", "calc.math"),
    ("moon phase", "calc.moon"),
    ("time in place", "calc.time_in"),
    ("accept invite", "calendar.accept"),
    ("decline invite", "calendar.decline"),
    ("add event", "calendar.add"),
    ("show agenda", "calendar.agenda"),
    ("block time", "calendar.block"),
    ("meeting prep", "calendar.context"),
    ("find free time", "calendar.free"),
    ("invite to meeting", "calendar.invite"),
    ("move meeting", "calendar.move"),
    ("post in teams", "chat.post"),
    ("email file", "files.email"),
    ("find file", "files.find"),
    ("move file", "files.move"),
    ("open file", "files.open"),
    ("recent files", "files.recent"),
    ("share folder", "files.share"),
    ("archive newsletters", "mail.archive_newsletters"),
    ("draft reply", "mail.draft"),
    ("find email", "mail.find"),
    ("check inbox", "mail.inbox"),
    ("send email", "mail.send"),
    ("summarize email", "mail.summarize"),
    ("unanswered emails", "mail.unanswered"),
    ("urgent emails", "mail.urgent"),
    ("control music", "music.control"),
    ("play music", "music.play"),
    ("set reminder", "reminders.remind"),
    ("set timer", "reminders.timer"),
    ("set my city", "settings.place"),
    ("do not disturb", "system.dnd"),
    ("lock pc", "system.lock"),
    ("wifi or bluetooth", "system.radio"),
    ("screenshot", "system.screenshot"),
    ("volume", "system.volume"),
    ("answer question", "web.fact"),
    ("weather", "web.weather"),
    ("whatsapp file", "whatsapp.send_file"),
    ("whatsapp message", "whatsapp.send_message"),
    ("email to event", "work.event_from_email"),
    ("forward attachment", "work.forward_attachment"),
    ("morning brief", "work.morning_brief"),
    ("save attachments", "work.save_attachments"),
    ("weekly report", "work.send_report"),
];

/// The system prompt, word for word as in the training data.
pub fn system() -> String {
    let names: Vec<&str> = ACTIONS.iter().map(|(a, _)| *a).collect();
    format!(
        "Say what the user wants from a Windows desktop assistant as JSON: {{\"action\": one of \
         the actions, or \"none\" if nothing fits, \"what\": the thing it acts on, \"details\": \
         everything else they gave}}. Fix spelling, translate Hindi or Hinglish, keep names, \
         files, apps, places, times, numbers and message text exactly. Actions: none, {}.",
        names.join(", ")
    )
}

/// The reply's action: `Some(Some(skill))`, `Some(None)` for "none", `None` when the reply is
/// not usable.
pub fn skill_of(reply: &str) -> Option<Option<String>> {
    let v: serde_json::Value = serde_json::from_str(reply).ok()?;
    let action = v["action"].as_str()?;
    if action == "none" {
        return Some(None);
    }
    ACTIONS
        .iter()
        .find(|(a, _)| *a == action)
        .map(|(_, skill)| Some(skill.to_string()))
}

/// The whole reply: the action's skill with `what` and `details`. `None` when the reply is not
/// usable or names no skill.
pub fn reading_of(reply: &str) -> Option<Reading> {
    let skill = skill_of(reply)??;
    let v: serde_json::Value = serde_json::from_str(reply).ok()?;
    let text = |k: &str| v[k].as_str().unwrap_or_default().trim().to_string();
    Some(Reading {
        skill,
        what: text("what"),
        details: text("details"),
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reads_what_and_details() {
        let r = reading_of(r#"{"action":"send email","what":" vikram ","details":"hi"}"#).unwrap();
        assert_eq!(
            (r.skill.as_str(), r.what.as_str(), r.details.as_str()),
            ("mail.send", "vikram", "hi")
        );
        assert_eq!(reading_of(r#"{"action":"none","what":"x"}"#), None);
        assert_eq!(reading_of("vikram"), None);
    }

    #[test]
    fn reads_the_action() {
        assert_eq!(
            skill_of(r#"{"action":"open app","what":"spotify","details":""}"#),
            Some(Some("apps.open".into()))
        );
        assert_eq!(skill_of(r#"{"action":"none"}"#), Some(None));
        assert_eq!(skill_of(r#"{"action":"dance"}"#), None);
        assert_eq!(skill_of("open app"), None);
    }

    #[test]
    fn every_action_names_a_shipped_skill() {
        let dir = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../../skills");
        for (action, skill) in ACTIONS {
            assert!(
                dir.join(format!("{skill}.yaml")).exists(),
                "{action}: {skill}"
            );
        }
    }
}
