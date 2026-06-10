// k6 load test: 1000 QPS feature-vector reads, asserting p99 < 100ms.
//   k6 run scripts/load_test.js
import http from "k6/http";
import { check } from "k6";

export const options = {
  scenarios: {
    feature_vector_reads: {
      executor: "constant-arrival-rate",
      rate: 1000, // iterations per second
      timeUnit: "1s",
      duration: "2m",
      preAllocatedVUs: 200,
      maxVUs: 500,
    },
  },
  thresholds: {
    http_req_duration: ["p(99)<100"], // p99 < 100ms (SLO)
    checks: ["rate>0.99"],
  },
};

const ENDPOINT = __ENV.FS_ENDPOINT || "http://localhost:8000/graphql";
const API_KEY = __ENV.FS_API_KEY || "local-dev-key";

const QUERY = `query($rows:[EntityRowInput!]!,$f:[String!]!){
  featureVector(entityRows:$rows, features:$f){ entityKey values }
}`;

export default function () {
  const userId = `user_${Math.floor(Math.random() * 1000)}`;
  const payload = JSON.stringify({
    query: QUERY,
    variables: {
      rows: [{ entity: "user", key: userId }],
      f: ["user_7d_spend:spend_7d"],
    },
  });
  const res = http.post(ENDPOINT, payload, {
    headers: { "Content-Type": "application/json", "X-API-Key": API_KEY },
  });
  check(res, {
    "status 200": (r) => r.status === 200,
    "no graphql errors": (r) => !JSON.parse(r.body).errors,
  });
}
