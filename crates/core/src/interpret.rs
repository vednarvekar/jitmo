//! The interpreter (doc 19): a small model, fine-tuned to say what the user wants as
//! `{"action", "what", "details"}`, reads the request first. Its action names one skill (the
//! list below is 1:1), and the engine runs that skill only when the tool encoder, reading the
//! request on its own, agrees. When the two disagree the user chooses between them; when the
//! interpreter says "none" the engine declines. Two independent readers that must agree cut
//! wrong runs on the held-out set from 14 to 2 (offline replay, 8 Dec 2026).

/// Each action the interpreter may answer, and the skill it means. Same order and wording as
/// the training data (`training/gen_structured_pairs.py`, `tools/rewrite_probe/rewrite.py`).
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

/// What the interpreter's action means for routing.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Reading {
    /// No tool fits.
    None,
    /// This skill.
    Skill(&'static str),
}

/// The skill an action names, `None` for "none", nothing for an unknown action.
pub fn reading(action: &str) -> Option<Reading> {
    let a = action.trim().to_lowercase();
    if a == "none" {
        return Some(Reading::None);
    }
    ACTIONS
        .iter()
        .find(|(name, _)| *name == a)
        .map(|(_, s)| Reading::Skill(s))
}

/// The system prompt the interpreter was trained with (word for word).
pub fn system() -> String {
    let mut names = vec!["none"];
    names.extend(ACTIONS.iter().map(|(a, _)| *a));
    format!(
        "Say what the user wants from a Windows desktop assistant as JSON: {{\"action\": one of the \
         actions, or \"none\" if nothing fits, \"what\": the thing it acts on, \"details\": everything \
         else they gave}}. Fix spelling, translate Hindi or Hinglish, keep names, files, apps, places, \
         times, numbers and message text exactly. Actions: {}.",
        names.join(", ")
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn every_action_names_one_skill_and_none_declines() {
        assert_eq!(ACTIONS.len(), 50);
        assert_eq!(reading("check inbox"), Some(Reading::Skill("mail.inbox")));
        assert_eq!(reading(" None "), Some(Reading::None));
        assert_eq!(reading("make coffee"), None);
    }

    #[test]
    fn the_prompt_is_the_training_prompt() {
        let s = system();
        assert!(s.starts_with(
            "Say what the user wants from a Windows desktop assistant as JSON: {\"action\": one of"
        ));
        assert!(s.ends_with("Actions: none, open app, open website, search the web, latest youtube video, calculate, moon phase, time in place, accept invite, decline invite, add event, show agenda, block time, meeting prep, find free time, invite to meeting, move meeting, post in teams, email file, find file, move file, open file, recent files, share folder, archive newsletters, draft reply, find email, check inbox, send email, summarize email, unanswered emails, urgent emails, control music, play music, set reminder, set timer, set my city, do not disturb, lock pc, wifi or bluetooth, screenshot, volume, answer question, weather, whatsapp file, whatsapp message, email to event, forward attachment, morning brief, save attachments, weekly report."));
    }
}
