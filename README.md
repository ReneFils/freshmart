# FreshMart – Integrated DevOps practical

A learning prototype for the nine tasks in the FreshMart assignment. Three fictional Kigali branches, POS, inventory, supplier orders, loyalty and daily reporting. Separate Nginx frontend, Flask REST API and PostgreSQL 16. Prices use integer RWF. No authentication, TLS or production hardening; use fictional data and localhost only.

## 0. Requirements (Windows PowerShell)

Install/start Docker Desktop (Linux containers), Git, Jenkins with Pipeline/Git/Credentials Binding plugins, Minikube, kubectl and Helm. Open this folder in VS Code. Verify `docker version`, `docker compose version`, `git --version`, `minikube version`, `kubectl version --client`, `helm version`. Keep Docker Desktop running. Jenkins must run on a Windows agent/account that can access Git and Docker Desktop. The commands below assume PowerShell, not Git Bash.

## 1. Docker without Compose

From the project root:

```powershell
docker build -t freshmart-backend:local ./backend
docker build -t freshmart-frontend:local ./frontend
$env:POSTGRES_PASSWORD = [guid]::NewGuid().ToString('N')
docker network create fm-net
docker run -d --name fm-db --network fm-net --network-alias db -e POSTGRES_DB=freshmart -e POSTGRES_USER=freshmart -e POSTGRES_PASSWORD postgres:16-alpine
docker run -d --name fm-backend --network fm-net --network-alias backend -e POSTGRES_PASSWORD -p 127.0.0.1:8092:8000 freshmart-backend:local
docker logs fm-backend
```

Once logs show Gunicorn listening on 8000:

```powershell
Invoke-RestMethod http://127.0.0.1:8092/health
docker run -d --name fm-frontend --network fm-net -p 127.0.0.1:8090:80 freshmart-frontend:local
docker ps
```

Open http://127.0.0.1:8090. Take screenshots of images, running containers, health and dashboard. This manual Docker exercise uses a disposable database; remove it before Compose:

```powershell
docker rm -f fm-frontend fm-backend fm-db
docker network rm fm-net
```

## 2. Docker Compose

Create the password file once. Do not regenerate it when reusing the Compose database volume.

```powershell
if (!(Test-Path .env)) { "POSTGRES_PASSWORD=$([guid]::NewGuid().ToString('N'))" | Set-Content -Encoding ascii .env }
Remove-Item Env:POSTGRES_PASSWORD -ErrorAction SilentlyContinue
docker compose up -d --build --wait
docker compose ps
Invoke-RestMethod http://127.0.0.1:8090/health
```

Open http://127.0.0.1:8090. Add a fictional product, sell 2 units, verify stock and loyalty points, create a supplier order and switch branches. Run:

```powershell
docker compose exec db psql -U freshmart -d freshmart -c 'SELECT * FROM sales;'
docker compose down
docker compose up -d --wait
```

Verify the sale still exists. `down` preserves the named volume; `down -v` deletes database data. Check logs with `docker compose logs backend` or `docker compose logs db`. For a port conflict, add `APP_PORT=8093` to .env and use that port.

## 3. Jenkins declarative build

Create an empty GitHub repository named `freshmart`, then:

```powershell
git init
git add .
git commit -m "Implement FreshMart DevOps project"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/freshmart.git
git push -u origin main
```

If the repository is private, configure Jenkins SCM credentials. In Jenkins (usually http://localhost:8080): New Item > FreshMart-CI > Pipeline > OK. Under Pipeline select Pipeline script from SCM, Git, your repository URL, branch `*/main`, script path `Jenkinsfile`. Save and Build Now. Leave DEPLOY unchecked (default). The full pipeline intentionally includes activities 3–5. Build creates separate runtime and test images; Jenkins uses a unique CI Compose project and tags per build.

## 4. Unit and integration tests

Jenkins automatically runs both stages. To reproduce locally using a disposable test project (never test against your live data):

```powershell
docker compose -p freshmart-test build test backend
docker compose -p freshmart-test run --rm --no-deps test pytest -q tests/test_unit.py
docker compose -p freshmart-test up -d --wait db backend
docker compose -p freshmart-test run --rm --no-deps test pytest -q tests/test_integration.py
```

Expected: six unit cases and three integration cases. Tests verify sale arithmetic, invalid quantities, branches, API/database health, stock reduction, loyalty, reporting, over-selling and supplier orders. Test data stays in the test project's own database volume. No host port is published by these test services.

## 5. SAST

```powershell
docker compose -p freshmart-test run --rm --no-deps test bandit app.py init_db.py -ll -ii
docker compose -p freshmart-test down -v
```

Bandit scans Python source without executing it; the pipeline fails for medium/high severity findings of medium/high confidence. This does not replace dependency scanning, frontend security testing, access control or manual review. The Jenkins stage runs the identical command.

## 6. GitHub Actions release

The included `.github/workflows/release.yml` triggers when a `v*` tag is pushed. It independently builds, tests, scans, publishes backend/frontend images to GHCR and creates a GitHub Release. From the same commit that passed Jenkins:

```powershell
git tag v1.0.0
git push origin v1.0.0
```

In GitHub open Actions > FreshMart release, then Releases and Packages. Expected image paths (lowercase): `ghcr.io/YOUR-USERNAME/freshmart/backend:v1.0.0` and `ghcr.io/YOUR-USERNAME/freshmart/frontend:v1.0.0`. Repository/organization settings must allow Actions and GITHUB_TOKEN write access to contents/packages. For private packages, authenticate to GHCR with a read-packages credential before pulling. If retrying a tag whose release already exists, inspect the workflow and use a new version for a new release.

## 7. Jenkins continuous deployment

Jenkins > Manage Jenkins > Credentials > System > Global credentials > Add Credentials. Kind: Secret text. Secret: generate a random password using `[guid]::NewGuid().ToString('N')`. ID: `freshmart-db-password`. Keep this password stable for the live PostgreSQL volume. Build with Parameters > select DEPLOY > Build. Jenkins deploys the tested images from that build to a separate Compose project `freshmart-live`, host port 8091. For an exact released source revision, configure the SCM branch specifier as `refs/tags/v1.0.0` before building. This lab deploys locally rebuilt images; GHCR release images are published separately, not pulled by Jenkins by default.

```powershell
docker ps --filter label=com.docker.compose.project=freshmart-live
Invoke-RestMethod http://127.0.0.1:8091/health
```

Open http://127.0.0.1:8091. Rebuild with DEPLOY selected after a source change to demonstrate deployment. Live DB data is preserved. Compose recreation can briefly interrupt requests; Kubernetes addresses application rollout availability in activity 8. Do not use the CI project's destructive cleanup on the live project.

## 8. Minikube Kubernetes deployment

```powershell
minikube start --driver=docker --cpus=2 --memory=4096
kubectl config current-context
docker build -t freshmart-backend:local ./backend
docker build -t freshmart-frontend:local ./frontend
minikube image load freshmart-backend:local
minikube image load freshmart-frontend:local
kubectl create namespace freshmart
$pw = [guid]::NewGuid().ToString('N')
kubectl -n freshmart create secret generic freshmart-db --from-literal="password=$pw"
kubectl -n freshmart apply -f k8s/freshmart.yaml
kubectl -n freshmart rollout status deployment/db --timeout=180s
kubectl -n freshmart rollout status deployment/backend --timeout=300s
kubectl -n freshmart rollout status deployment/frontend --timeout=180s
kubectl -n freshmart get pods,svc,pvc
kubectl -n freshmart port-forward svc/frontend 8094:80
```

The last command stays running. Open http://127.0.0.1:8094; use another terminal for kubectl commands and health checks. The YAML has 2 backend pods, 2 frontend pods, one PostgreSQL pod, a persistent volume claim, secret, service discovery, readiness/startup checks and rolling update strategy. Keep the secret unchanged when reusing the PVC.

Scale and demonstrate rolling updates:

```powershell
kubectl -n freshmart scale deployment/backend --replicas=3
kubectl -n freshmart rollout status deployment/backend
kubectl -n freshmart get pods
kubectl -n freshmart rollout restart deployment/backend
kubectl -n freshmart rollout status deployment/backend
Invoke-RestMethod http://127.0.0.1:8094/health
```

For a real new image: edit the backend source, `docker build -t freshmart-backend:v2 ./backend`, `minikube image load freshmart-backend:v2`, `kubectl -n freshmart set image deployment/backend backend=freshmart-backend:v2`, then `kubectl -n freshmart rollout status deployment/backend`. To revert: `kubectl -n freshmart rollout undo deployment/backend`. For availability evidence, issue repeated health requests from a second PowerShell window during a backend rollout. A one-node local cluster with a single DB cannot guarantee zero downtime or branch-wide high availability.

## 9. Helm packaging and deployment

This chart is intended for one release per namespace. Use a different namespace to avoid conflicts with raw manifests. The DB uses a separate volume and separate data.

```powershell
helm lint ./helm/freshmart
helm template freshmart ./helm/freshmart
helm package ./helm/freshmart
kubectl create namespace freshmart-helm
$pw = [guid]::NewGuid().ToString('N')
kubectl -n freshmart-helm create secret generic freshmart-db --from-literal="password=$pw"
helm upgrade --install freshmart ./freshmart-0.1.0.tgz -n freshmart-helm --wait --timeout 5m
helm list -n freshmart-helm
kubectl -n freshmart-helm get pods,svc,pvc
kubectl -n freshmart-helm port-forward svc/frontend 8095:80
```

Open http://127.0.0.1:8095. In another terminal demonstrate a Helm upgrade and rollback:

```powershell
helm upgrade freshmart ./freshmart-0.1.0.tgz -n freshmart-helm --set backend.replicas=3 --wait --timeout 5m
helm history freshmart -n freshmart-helm
kubectl -n freshmart-helm get pods
helm rollback freshmart 1 -n freshmart-helm --wait --timeout 5m
```

Chart.yaml describes package metadata; values.yaml holds customizable settings; templates/resources.yaml creates the objects. The existing secret is deliberately not in Git or the chart. Helm uninstall/namespace deletion may delete the database PVC/data. Avoid destructive cleanup until evidence is captured.

## Evidence to submit

1. Docker images, `docker ps`, dashboard and health response.
2. Compose services and sales surviving down/up; SQL result.
3. Jenkins build green stage and console log.
4. Unit and integration test output.
5. Bandit scan output.
6. GitHub Actions green run, release and package version.
7. Jenkins deploy green stage and dashboard/health on port 8091.
8. Minikube pods/services/PVC, 3 backend replicas, rollout results.
9. Helm lint/package, release list and upgrade history.

Record actual screenshots and outcomes, not invented results. This project is a lab demonstration and is not suitable for real cashier/customer data.
