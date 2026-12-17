// Usage: node attestation_decode.mjs <sha256 hex>  -- prints who built the release file (GitHub build provenance, read via the API)
import { execFileSync } from "node:child_process";
const d = process.argv[2];
const out = JSON.parse(execFileSync("gh", ["api", `repos/walidboulanouar/freefall/attestations/sha256:${d}`], { encoding: "utf8", maxBuffer: 1 << 26 }));
const st = JSON.parse(Buffer.from(out.attestations[0].bundle.dsseEnvelope.payload, "base64").toString());
const p = st.predicate;
console.log(JSON.stringify({ predicateType: st.predicateType,
  workflow: p.buildDefinition.externalParameters.workflow, buildType: p.buildDefinition.buildType,
  source: p.buildDefinition.resolvedDependencies?.map(r => [r.uri, r.digest]), runner: p.runDetails?.builder?.id,
  invocation: p.runDetails?.metadata?.invocationId }, null, 1));
