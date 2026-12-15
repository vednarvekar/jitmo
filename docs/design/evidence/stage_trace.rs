// Throwaway tool for docs/design/design-review.md. NOT part of the app.
// To build: copy this file to crates/testset-runner/src/bin/stage_trace.rs in a SCRATCH copy of
// the repo (never in the repo), add
//   [[bin]] name = "stage_trace" path = "src/bin/stage_trace.rs"
// to that copy's crates/testset-runner/Cargo.toml, then `cargo build --release -p jitmo-testset-runner`.
//
// For every line of a corpus (audit format) it prints one JSON line with what each early layer
// of the real engine does to the request, so a failure can be blamed on the FIRST layer that
// went wrong:
//   said -> hinglish::to_english -> normalize::normalize -> direct_skill (keyword rule)
//   -> MiniLM tool encoder on the cleaned text AND on the raw text -> decide() -> spans
// and the time each stage took (microseconds).
use jitmo_core::known::Known;
use jitmo_core::router::{decide, RouteDecision, Router};
use jitmo_model_worker::{WorkerClient, WorkerLauncher};
use jitmo_testset_runner::audit::{load_corpus, load_skills, APPS};
use std::time::{Duration, Instant};

fn esc(s: &str) -> String {
    serde_json::to_string(s).unwrap()
}

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let get = |k: &str| a.iter().position(|x| x == k).and_then(|i| a.get(i + 1)).cloned();
    let worker = get("--worker").expect("--worker");
    let models = get("--models").expect("--models");
    let corpus = get("--corpus").expect("--corpus");
    let skills_dir = get("--skills").unwrap_or_else(|| "skills".into());
    let skills = load_skills(std::path::Path::new(&skills_dir)).expect("skills");
    let launcher = WorkerLauncher {
        program: worker.into(),
        args: vec!["--models".into(), models, "--idle-secs".into(), "0".into()],
    };
    let stub = Router::new(skills.clone());
    let router = Router::new(skills.clone()).with_worker(WorkerClient::new(launcher, Duration::from_secs(30)));
    let note = Known { apps: APPS.iter().map(|s| s.to_string()).collect(), contacts: Vec::new() }.note();
    let cases = load_corpus(&std::fs::read_to_string(&corpus).expect("corpus"));
    let top = |u: &jitmo_ipc::Understanding| -> String {
        let v: Vec<String> = u.tasks.iter().take(3).map(|t| format!("[{},{:.3}]", esc(&t.id), t.score)).collect();
        format!("[{}]", v.join(","))
    };
    let dec = |u: &jitmo_ipc::Understanding| match decide(u) {
        RouteDecision::Run { .. } => "RUN",
        RouteDecision::ConfirmTask { .. } => "CONFIRM",
        RouteDecision::Ask { .. } => "ASK",
        RouteDecision::Decline => "DECLINE",
        RouteDecision::Chained => "CHAINED",
    };
    // warm the worker once (model load is not a per-request cost)
    let _ = router.route_with("open notepad", &note);
    for c in &cases {
        let said = c.input.split(" && ").last().unwrap_or("").to_string();
        let t0 = Instant::now();
        let heng = jitmo_core::hinglish::to_english(&said);
        let t1 = Instant::now();
        let after_h = heng.clone().unwrap_or_else(|| said.clone());
        let norm = jitmo_core::normalize::normalize(&after_h);
        let t2 = Instant::now();
        let direct = jitmo_core::normalize::direct_skill(&after_h, &norm);
        let t3 = Instant::now();
        let t3b = Instant::now();
        let _ = stub.route_with(&norm, &note);
        let t3c = Instant::now();
        let u = router.route_with(&norm, &note);
        let t4 = Instant::now();
        let raw = router.route_with(&said, &note);
        let spans: Vec<String> = u.spans.iter().map(|s| format!("{}={}", s.kind, s.text)).collect();
        println!(
            "{{\"line\":{},\"skill\":{},\"kind\":{},\"said\":{},\"hinglish\":{},\"norm\":{},\"direct\":{},\"top3\":{},\"decision\":\"{}\",\"oos\":{:.3},\"raw_top3\":{},\"raw_decision\":\"{}\",\"spans\":{},\"us\":{{\"hinglish\":{},\"normalize\":{},\"direct\":{},\"minilm_plus_extract\":{},\"stub_router_only\":{}}}}}",
            c.line, esc(&c.skill), esc(&c.kind), esc(&said),
            heng.as_deref().map_or("null".to_string(), esc), esc(&norm),
            direct.map_or("null".to_string(), esc), top(&u), dec(&u), u.out_of_scope, top(&raw), dec(&raw),
            serde_json::to_string(&spans).unwrap(),
            (t1 - t0).as_micros(), (t2 - t1).as_micros(), (t3 - t2).as_micros(), (t4 - t3c).as_micros(), (t3c - t3b).as_micros()
        );
    }
}
