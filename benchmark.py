import argparse
import http.client
import math
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit


def percentile(values, p):
    values = sorted(values)
    index = max(0, math.ceil(p * len(values)) - 1)
    return values[index]


def make_request(url):
    parsed = urlsplit(url)
    path = parsed.path or "/"
    start = time.perf_counter()
    connection = http.client.HTTPConnection(
        parsed.hostname, parsed.port, timeout=10
    )

    try:
        connection.request("GET", path, headers={"Connection": "close"})
        response = connection.getresponse()
        status = response.status
        response.read()
        latency = (time.perf_counter() - start) * 1000
        return status, latency, None
    except Exception as exc:
        latency = (time.perf_counter() - start) * 1000
        return None, latency, str(exc)
    finally:
        connection.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--requests", type=int, default=1000)
    parser.add_argument("--concurrency", type=int, default=20)
    parser.add_argument(
        "--url", default="http://127.0.0.1:61896/vGKZUR"
    )
    args = parser.parse_args()

    print(f"URL: {args.url}")
    print(f"Total requests: {args.requests}")
    print(f"Concurrency: {args.concurrency}")
    print("Running benchmark...\n")

    start = time.perf_counter()

    with ThreadPoolExecutor(max_workers=args.concurrency) as executor:
        results = list(
            executor.map(
                make_request,
                [args.url] * args.requests
            )
        )

    elapsed = time.perf_counter() - start

    statuses = Counter(
        status for status, _, error in results if status is not None
    )
    errors = [error for _, _, error in results if error]
    latencies = [latency for _, latency, _ in results]

    print("========== BENCHMARK RESULTS ==========")
    print(f"Total time:       {elapsed:.3f} seconds")
    print(f"Total requests:   {len(results)}")
    print(f"Requests/sec:     {len(results) / elapsed:.2f}")
    print(f"Average latency:  {sum(latencies) / len(latencies):.2f} ms")
    print(f"p50 latency:      {percentile(latencies, 0.50):.2f} ms")
    print(f"p95 latency:      {percentile(latencies, 0.95):.2f} ms")
    print(f"p99 latency:      {percentile(latencies, 0.99):.2f} ms")
    print(f"HTTP statuses:    {dict(statuses)}")
    print(f"Errors:           {len(errors)}")

    if errors:
        print(f"First error:      {errors[0]}")

    print("=======================================")


if __name__ == "__main__":
    main()
