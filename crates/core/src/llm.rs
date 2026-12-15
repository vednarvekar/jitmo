//! The seam for a local language model. The engine stays what it was (rules and the router
//! first, then policy, confirms and checks); a model plugs in behind it for what rules cannot
//! do:
//!
//! 1. **Pick a tool** for a request the router is unsure about or declined, from the router's
//!    best few (open set: a new skill needs no retraining).
//! 2. **Fill typed arguments** for that tool (who, what to say, when), as schema-constrained
//!    values. The engine turns them into the skill's canonical sentence and runs it through the
//!    normal pipeline, so guards, slot resolution, policy, confirms and checks all still apply.
//!
//! The model never runs anything, and text it reads (a mail, a page) is never a command.
//! Free-text answers from a model's memory are not shown: they are guesses (the grounded
//! writer, step 6 of the low-memory brief, will answer only from retrieved text).

use std::collections::BTreeMap;

/// One typed argument as the model sees it.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ArgBrief {
    pub name: String,
    pub description: String,
    pub required: bool,
}

/// One tool as the model sees it.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ToolBrief {
    pub id: String,
    pub title: String,
    pub examples: Vec<String>,
    /// Empty for skills that have no typed arguments yet.
    pub args: Vec<ArgBrief>,
}

/// What the model decided for a request.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Pick {
    /// Run this skill on the request as worded (the engine still checks and confirms).
    Tool(String),
    /// Run this skill with these typed values (the engine builds the sentence and checks).
    Call {
        tool: String,
        args: BTreeMap<String, String>,
    },
    /// An answer from the model's own memory. Never shown until it is grounded.
    Answer(String),
    /// Nothing to do: fall back to "I can't do that yet".
    Nothing,
}

/// What a model that reads requests on its own took from one request. `what` and `details`
/// are the model's words and may be invented: the engine uses only what the request itself says.
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct Reading {
    /// The skill it named.
    pub skill: String,
    /// The thing it acts on.
    pub what: String,
    /// Everything else that was said.
    pub details: String,
}

pub trait Llm: Send {
    /// Pick a tool (and its arguments when it has them). `recent` is the last request that
    /// worked, for follow-ups.
    fn route(&mut self, request: &str, tools: &[ToolBrief], recent: Option<&str>) -> Pick;

    /// The typed values of one tool, copied from the words of the request: only the tool's own
    /// names, non-empty values only. `None` when the model could not answer. The engine checks
    /// every value (contacts, files and apps are resolved, times are parsed) before anything runs.
    fn fill(&mut self, _request: &str, _tool: &ToolBrief) -> Option<BTreeMap<String, String>> {
        None
    }

    /// Write an answer to `question` using ONLY `passage` (retrieved text), or `None`. The
    /// engine shows it only if [`crate::grounding::supported`] agrees.
    fn answer_from(&mut self, _question: &str, _passage: &str) -> Option<String> {
        None
    }

    /// The model's own reading of which skill the request wants, from the words alone:
    /// `Some(Some(id))`, `Some(None)` for "no skill fits", `None` when this model gives no
    /// second opinion. The engine runs a route without asking only when it agrees.
    fn second_opinion(&mut self, _request: &str) -> Option<Option<String>> {
        None
    }

    /// The values behind [`Llm::second_opinion`], to fill what the rules did not find. The same
    /// reading of the same request: it must not cost a second model call.
    fn reading(&mut self, _request: &str) -> Option<Reading> {
        None
    }

    /// `true` once after a call was cancelled by the user (Esc, or the bar was put away), then
    /// `false` until the next cancel. The call itself answered `Nothing` / `None`; the engine
    /// then ends the request as cancelled instead of falling back to its rules, so nothing
    /// runs and no answer is made for it.
    fn take_cancelled(&mut self) -> bool {
        false
    }
}
