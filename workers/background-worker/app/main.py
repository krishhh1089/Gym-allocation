import time, json, httpx, os
from pathlib import Path
from redis import Redis

cache = Redis(host="redis", password=os.environ["CACHE_PASSWORD"], socket_timeout=4)
client = httpx.Client(
    headers={"x-service": "worker." + os.environ["PEER_TOKEN"]}, timeout=50
)
while True:
    Path("/tmp/heartbeat").touch()
    for service in "identity student slot attendance allocation complaint notification report".split():
        for job in ["deliver"] + (
            ["tick"]
            if service
            in ("identity", "attendance", "allocation", "notification", "report")
            else []
        ):
            key = f"{service}:{job}"
            if not cache.set(
                key,
                1,
                nx=True,
                ex=300 if service == "allocation" and job == "tick" else 30,
            ):
                continue
            for attempt in range(3):
                try:
                    client.post(
                        f"http://{service}:8000/internal/{job}"
                    ).raise_for_status()
                    break
                except httpx.HTTPError as exc:
                    print(
                        json.dumps(
                            dict(job=key, error=type(exc).__name__, attempt=attempt + 1)
                        )
                    )
                    cache.hincrby("failures", key)
                    time.sleep(2**attempt)
    time.sleep(10)
