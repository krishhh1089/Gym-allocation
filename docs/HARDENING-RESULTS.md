# Security and load-test addendum

## Results

QA used a separate Compose project without public ports. HTTPX ran 1,000 simultaneous logical booking tasks against the gateway. Each task used a distinct pre-provisioned synthetic user and idempotency key. The window offered three seats. Times cover booking requests only. Throughput includes unsuccessful requests on the unsuccessful run.

|Run|Active|Waiting|Errors|Mean seconds|P95 seconds|Requests/s|Overbookings|Order violations|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|Initial 1,000|3|997|0|30.907|43.666|20.85|0|0|
|Intermediate hardening|3|992|5|31.405|51.321|18.31|0|0|
|After connection changes|3|997|0|33.924|59.313|16.36|0|0|

The intermediate test failed its no-errors assertion. Only 995 new membership records reached PostgreSQL. The original exception messages were empty and the precise transport cause remains unknown. Increased gateway keep-alive and backlog, allowed one idempotent booking retry on transport errors, and reused the live authenticated student identity during the initial eligibility check. Promotions and QR validation still independently verify eligibility. **Zero retries were used** in the successful repeat. Both successful runs also passed the downstream workflow assertions. The final timed run preceded the dependency-only upgrades. No sustained throughput, lock-wait histogram, 1,000-client browser test or production capacity guarantee is implied. Local tail latency is still high. Measure on target hardware against an approved response-time objective before opening university registration.

## External integration boundaries

* Signed QA OpenID Connect fixture passed PKCE, valid consent-code exchange logic, seven rejected cases, refreshed session, replay prevention, CSRF, suspension, logout and wrong internal scope. Signing and provider responses were isolated to the test process. Live Google credentials were absent.
* Both implicit TLS and STARTTLS mail tests passed against a local certificate-verified SMTP sink. The client authenticated, sent a message and the sink checked the message body and stable identifier. No external message was sent.
* A browser rendered a generated QR with qrcode.react and used a canvas MediaStream as the video input for the same ZXing scanner used by the trainer page. Confirmed decoding, format rejection and track shutdown. Windows listed the Integrated Webcam as healthy. Physical capture and a trainer scanning a live phone remain unverified.
* Nine contract, policy, scope, mail and upload tests passed. The isolated Redis server rejected a PING without authentication. All migration role checks passed. [Security notes](SECURITY.md) cover residual risks.
* To reproduce deployment checks or supply provider credentials, see [GO-LIVE.md](GO-LIVE.md).

## Final dependency build

Updated React Router, PyJWT, pytest, FastAPI and Starlette after advisory checks. Pinned resolved Python packages. The final image set completed a separate signed OIDC test and a 20-applicant smoke test through the gateway, including attendance and logout. Observed three active, 17 waiting and zero errors, retries or ordering violations. The tested PostgreSQL migration task exited successfully and all eight API services became healthy.
