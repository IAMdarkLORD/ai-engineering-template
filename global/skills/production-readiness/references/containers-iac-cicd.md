# Containers, Terraform and CI/CD

## Dockerfile (Spring Boot, layered, non-root)
```dockerfile
# syntax=docker/dockerfile:1
FROM eclipse-temurin:21-jdk AS build      # pin by digest in real projects
WORKDIR /src
COPY .mvn .mvn
COPY mvnw pom.xml ./
RUN ./mvnw -B -q dependency:go-offline
COPY src src
RUN ./mvnw -B -q package -DskipTests && \
    java -Djarmode=tools -jar target/*.jar extract --layers --launcher --destination /out

FROM eclipse-temurin:21-jre
RUN useradd --system --uid 10001 app
WORKDIR /app
COPY --from=build /out/dependencies/ ./
COPY --from=build /out/spring-boot-loader/ ./
COPY --from=build /out/snapshot-dependencies/ ./
COPY --from=build /out/application/ ./
USER 10001
EXPOSE 8080
ENTRYPOINT ["java", "-XX:MaxRAMPercentage=75", "org.springframework.boot.loader.launch.JarLauncher"]
```
Tests run in CI before the image build (`-DskipTests` here only avoids running them twice).
Verify the layertools/`-Djarmode=tools` syntax against your Spring Boot version.
Scan: `trivy image <img>` or `grype`. Add `.dockerignore` (target/, .git, .env*).

## Terraform conventions
```
infra/
├── modules/        (network, ecs-service, rds-postgres, …)
└── envs/
    ├── staging/    (backend "s3" with lockfile/DynamoDB, provider pins, module calls)
    └── prod/
```
- Pin provider versions; `terraform fmt -check`, `validate`, `tflint`, `checkov`/`tfsec`/`trivy config`.
- No secrets in `.tfvars` committed; use data sources from Secrets Manager or CI OIDC.
- `plan` output reviewed in PR; `apply` gated by approval and environment protection rules.
Docs: https://developer.hashicorp.com/terraform/docs

## GitHub Actions practices
- Pin third-party actions by commit SHA; minimal `permissions:` per job; OIDC to AWS
  (`aws-actions/configure-aws-credentials` with role ARN) instead of access keys.
- Cache dependencies; fail fast on lint/unit; upload test reports as artifacts.
- Environments with required reviewers for production.
- Stack-specific starter workflows live in the project template under `.github/workflow-templates/`.

## Release strategies
| Strategy | Use | Needs |
|---|---|---|
| Rolling | Default, stateless services | Readiness probes, backward-compatible changes |
| Blue/green | Fast full rollback | Double capacity during switch; DB compatibility |
| Canary | Risky changes at scale | Traffic splitting, automated metric analysis (error rate, p99) |
| Feature flags | Decouple deploy from release | Flag hygiene, kill switches |

Rollback must not require a DB rollback: use expand/contract migrations so N-1 code runs on the new schema.
