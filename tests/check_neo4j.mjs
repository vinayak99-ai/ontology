// Checks the graph model with Neo4j's own validator and Cypher with Neo4j's own parser.
// Usage: node check_neo4j.mjs model.yaml statements.json
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import * as spec from "@neo4j/ontology-graph-spec";

const { lintCypherQuery } = createRequire(import.meta.url)("@neo4j-cypher/language-support");
let failed = false;

const model = spec.GraphSpec.Yaml.decodeFromString(readFileSync(process.argv[2], "utf8"));
for (const rules of ["core", "labelled", "consistentSchema", "wellConstrained"]) {
  for (const issue of spec.GraphModel.validate(model, spec.Validations[rules]).asJsReadonlyArrayView()) {
    console.log(`${rules}: ${issue.code}: ${issue.message} (${issue.path})`);
    failed = true;
  }
}
const statements = JSON.parse(readFileSync(process.argv[3], "utf8"));
for (const statement of statements) {
  const result = lintCypherQuery(statement, {});
  for (const d of (result.diagnostics ?? result).filter((d) => d.severity === 1)) {
    console.log(`${d.message}\n  in: ${statement}`);
    failed = true;
  }
}
console.log(`Checked the model and ${statements.length} statements`);
process.exit(failed ? 1 : 0);
