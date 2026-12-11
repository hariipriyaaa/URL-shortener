# URL Shortener

A Flask and Redis URL-shortening service deployed with Docker and Kubernetes. It creates short links, supports custom aliases, stores mappings in Redis, and demonstrates containerization, persistent storage, load balancing, autoscaling, automated testing, and GitHub Actions CI.

**Repository:** [hariipriyaaa/URL-shortener](https://github.com/hariipriyaaa/URL-shortener)

---

## 1. New here? Start with this

| If you are… | Read this first | What you will learn |
|---|---|---|
| New to the project | [Project overview](#2-project-overview) | What the application does and why it exists |
| Trying to understand the design | [Architecture](#4-how-it-works) | How the client, Kubernetes, Flask, and Redis interact |
| Looking to try the API | [API reference](#5-api-reference) | Available endpoints and example requests |
| Planning to run it locally | [Run locally](#7-run-locally) | Prerequisites and setup steps |
| Exploring the deployment | [Docker and Kubernetes](#8-docker-and-kubernetes) | How the app is containerized and deployed |
| Reviewing the engineering work | [Testing and performance](#9-testing-and-performance) | Automated tests, benchmark results, and autoscaling observations |
| Looking for implementation details | [Repository files](#3-repository-guide) | Where to find application code, tests, and manifests |

## 2. Project overview

| Item | Description |
|---|---|
| Project | URL Shortener |
| Purpose | Turn a long HTTP/HTTPS URL into a shorter link that redirects to the original destination |
| Backend | Python and Flask |
| Data store | Redis |
| Application server | Gunicorn |
| Containerization | Docker |
| Orchestration | Kubernetes on Minikube |
| Persistence | Redis Append Only File (AOF) with a PersistentVolumeClaim |
| Autoscaling | Kubernetes Horizontal Pod Autoscaler (HPA) |
| Testing | pytest |
| Continuous integration | GitHub Actions |

### Main capabilities

| Feature | How it works |
|---|---|
| Short URL creation | Generates a random six-character alphanumeric ID for a valid URL |
| Custom aliases | Lets a caller request a readable alias |
| Collision handling | Uses Redis `SET NX` so an existing key is not overwritten; retries ID generation on collision |
| Expiration | Stores URL mappings with a default 30-day TTL |
| URL validation | Accepts HTTP/HTTPS URLs and validates the hostname and port syntax |
| Redirects | Returns an HTTP 302 redirect to the stored destination |
| Health endpoint | Checks Redis connectivity so Kubernetes can assess application readiness |
| Redis persistence | Enables AOF and stores Redis data on a Kubernetes persistent volume |

## 3. Repository guide

| File or directory | Purpose |
|---|---|
| `app.py` | Flask application, URL validation, short-link creation, redirects, and health endpoints |
| `test_app.py` | Automated pytest tests |
| `benchmark.py` | Concurrent HTTP load-testing script and latency/throughput reporting |
| `requirements.txt` | Python dependencies |
| `Dockerfile` | Builds the application image and starts Gunicorn |
| `redis-deployment.yaml` | Redis Deployment with AOF enabled and persistent storage mounted at `/data` |
| `redis-pvc.yaml` | PersistentVolumeClaim for Redis data |
| `redis-service.yaml` | Internal Kubernetes Service for Redis |
| `url-shortener-deployment.yaml` | Application Deployment, replicas, container settings, and health probes |
| `url-shortener-service.yaml` | Kubernetes Service that exposes the application |
| `url-shortener-hpa.yaml` | HPA configuration for CPU-based scaling |
| `.github/workflows/test.yml` | GitHub Actions workflow that runs the automated tests |
| `.gitignore` | Excludes generated files, local environments, and local Redis backup files |

## 4. How it works

```mermaid
flowchart TD
    C[Client] --> S[Kubernetes Service]
    S --> A[Flask application pods]
    A --> R[Redis Service]
    R --> V[PersistentVolumeClaim]
    H[Horizontal Pod Autoscaler] -->|Monitors CPU| D[Application Deployment]
    D --> A
```

| Component | Responsibility |
|---|---|
| Client | Sends a URL-shortening request or opens a short link |
| Kubernetes Service | Routes incoming requests to available application pods |
| Flask application | Validates URLs, creates IDs, stores mappings, and handles redirects |
| Redis | Stores the short-ID-to-original-URL mappings and their expiry |
| PersistentVolumeClaim | Provides persistent storage for Redis data |
| HPA | Adjusts the number of application pods according to CPU utilization |

### Short-link creation flow

1. The client sends a URL to the Flask API.
2. The application validates the URL.
3. It generates a random alphanumeric ID, or validates the requested custom alias.
4. It stores the mapping in Redis with an expiry.
5. The API returns the generated short link.

### Redirect flow

1. A client opens a short link.
2. Flask looks up the corresponding mapping in Redis.
3. If the mapping exists, Flask responds with an HTTP 302 redirect.
4. If the mapping is missing or expired, the application returns an error response.

## 5. API reference

The following table describes the application routes.

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/` | Basic application response |
| `GET` | `/healthz` | Checks application and Redis availability |
| `GET` | `/whoami` | Identifies the application pod serving the request |
| `POST` | `/shorten` | Creates a short link for a submitted URL |
| `POST` | `/shorten/custom` | Creates a short link using a requested alias |
| `GET` | `/<short_id>` | Redirects to the original URL |
| `GET` | `/custom/<alias>` | Redirects using a custom alias |

### Example: create a short URL

**Request**

```http
POST /shorten
Content-Type: application/json
```

```json
{
  "url": "https://example.com"
}
```

The successful response contains the generated short URL. Use that returned URL to test the redirect.

### Example: create a custom alias

**Request**

```http
POST /shorten/custom
Content-Type: application/json
```

```json
{
  "url": "https://example.com",
  "custom_alias": "my-link"
}
```

The custom alias must be 3–30 characters and contain only letters, numbers, underscores, or hyphens.

> The examples show request formats. Refer to `app.py` for the exact response fields and error messages implemented by the current version.

## 6. Configuration

| Environment variable | Purpose | Default |
|---|---|---|
| `REDIS_HOST` | Redis hostname used by the application | `localhost` |
| `REDIS_PORT` | Redis port | `6379` |
| `URL_TTL_SECONDS` | Lifetime of a stored URL mapping, in seconds | `2592000` (30 days) |

The Redis client uses connection and socket timeouts. Redis errors are handled by the application; if Redis is unavailable, the health endpoint reports the dependency failure.

## 7. Run locally

### Prerequisites

| Requirement | Why it is needed |
|---|---|
| Python 3.9 or compatible environment | Runs the application and tests |
| Redis | Stores short URL mappings |
| Git | Clones the repository |
| Docker (optional) | Builds and runs the container image |

### Setup

**1. Clone the repository**

```bash
git clone https://github.com/hariipriyaaa/URL-shortener.git
cd URL-shortener
```

**2. Install Python dependencies**

```bash
python -m pip install -r requirements.txt
```

**3. Start Redis**

If Docker is installed, one simple local Redis option is:

```bash
docker run -d --name url-shortener-redis -p 6379:6379 redis
```

If Redis is already running elsewhere, configure `REDIS_HOST` and `REDIS_PORT` accordingly.

**4. Start the Flask application with Gunicorn**

```bash
python -m gunicorn -w 3 -b 0.0.0.0:8080 app:app
```

The application listens on port `8080`.

**5. Check the health endpoint**

```bash
curl http://127.0.0.1:8080/healthz
```

The health endpoint should return HTTP 200 when the application can reach Redis.

## 8. Docker and Kubernetes

### Build the Docker image

```bash
docker build -t url-shortener:latest .
```

The Dockerfile installs the dependencies and runs the Flask application using Gunicorn on port `8080`. The application still needs a reachable Redis service.

### Deploy to Minikube

Make sure Minikube is running and the application image is available to its Kubernetes environment. For a local Minikube cluster, you can build the image in Minikube's Docker environment or load the image into Minikube.

```bash
minikube image load url-shortener:latest
```

Apply the manifests from the repository root:

```bash
kubectl apply -f redis-pvc.yaml
kubectl apply -f redis-deployment.yaml
kubectl apply -f redis-service.yaml
kubectl apply -f url-shortener-deployment.yaml
kubectl apply -f url-shortener-service.yaml
kubectl apply -f url-shortener-hpa.yaml
```

Check the resources:

```bash
kubectl get pods
kubectl get services
kubectl get pvc
kubectl get hpa
```

To access the application through the Minikube Service:

```bash
minikube service url-shortener-service --url
```

Keep the terminal running while using the URL if Minikube creates a local tunnel for the service.

### Kubernetes configuration and observed behavior

| Setting or component | Configuration / observed result |
|---|---|
| Application Deployment | Multiple Flask application pods |
| Application Service | Exposes the application and routes traffic to available pods |
| Gunicorn | 3 worker processes per application pod |
| Redis Deployment | One Redis replica |
| Redis persistence | AOF enabled; data directory backed by a 1 GiB PVC |
| HPA minimum replicas | 2 |
| HPA maximum replicas | 5 |
| HPA CPU target | 50% |
| Scale-up observation | HPA increased replicas from 2 to 4 and then 5 during load |
| Scale-down observation | HPA returned replicas to 2 after CPU utilization dropped |
| Traffic distribution | Requests were observed reaching all five application pods during scale-out testing |

## 9. Testing and performance

### Automated tests

Run the test suite:

```bash
python -m pip install pytest
python -m pytest -v
```

The project has **24 automated tests** covering URL shortening, validation, custom aliases, Redis interactions, and collision handling.

### Load testing

`benchmark.py` sends concurrent HTTP requests and reports throughput, average latency, percentile latency, response status codes, and errors.

One local Minikube test run used 15,000 requests with concurrency set to 100:

| Metric | Observed result |
|---|---:|
| Total requests | 15,000 |
| Concurrency | 100 |
| Throughput | 365.16 requests/second |
| Average latency | 271.76 ms |
| p50 latency | 290.86 ms |
| p95 latency | 497.96 ms |
| p99 latency | 607.80 ms |
| HTTP responses | 15,000 redirects |
| Errors | 0 |

**How to interpret these numbers:** The benchmark ran from the local machine through the Minikube service URL/tunnel. The measurements include that local access path and should not be interpreted as isolated production capacity or a cloud benchmark.

## 10. GitHub Actions CI

The workflow in `.github/workflows/test.yml` runs automatically on pushes and pull requests. It can also be started manually using the GitHub Actions interface.

| CI step | What it does |
|---|---|
| Checkout | Checks out the repository |
| Python setup | Configures Python 3.9 on Ubuntu 22.04 |
| Install dependencies | Installs `requirements.txt` and pytest |
| Run tests | Executes `python -m pytest -v` |

The workflow has completed successfully on this repository.

[View GitHub Actions runs](https://github.com/hariipriyaaa/URL-shortener/actions)

## 11. Current limitations and possible next steps

| Current limitation | Possible future improvement |
|---|---|
| Redis runs as a single replica | Introduce Redis high availability and failover |
| No authentication | Add authentication if the service is exposed to multiple users |
| No rate limiting | Add per-client rate limits to reduce abuse |
| CI runs tests but does not deploy | Add a deployment workflow after defining a target environment and release process |
| Local Minikube benchmark only | Benchmark in a controlled environment with documented infrastructure |

## 12. Project status

| Area | Status |
|---|---|
| Flask URL-shortening API | Implemented |
| Redis storage and expiry | Implemented |
| Collision-safe ID creation | Implemented |
| Custom aliases | Implemented |
| Docker image | Built and tested locally |
| Kubernetes deployment | Deployed and tested on Minikube |
| Redis AOF persistence with PVC | Configured and persistence verified across pod recreation |
| HPA scale-up and scale-down | Observed and verified |
| Automated pytest suite | 24 tests |
| GitHub Actions CI | Successful workflow run |

---

**Thanks for visiting!** If you are exploring the code, start with `app.py`, then review `test_app.py` and the Kubernetes manifests to see how the application is tested and deployed.
