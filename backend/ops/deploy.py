"""Publica uma versão no ECS (DT-14, ADR-0051, docs/operacao/implantacao-em-producao.md).

    python -m ops.deploy --environment alvorvia-staging --tag <sha> --registry <conta>.dkr.ecr.sa-east-1.amazonaws.com
        [--skip-migrations]

Parte da última revisão de cada família de tarefa, a mesma que o Terraform escreve, e troca só a imagem.
Migra o banco antes; se a migração falhar, nenhum serviço muda. Depois troca a API, os workers e, por último,
o site, e confere se o ECS não voltou sozinho à versão anterior.

Voltar versão é publicar a tag anterior com ``--skip-migrations``. Sai com código 1 se algo não terminar bem.
"""

from __future__ import annotations

import argparse
import re
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import boto3

BACKEND = ("api", "worker", "beat")
#: Ordem de publicação. O PgBouncer só muda quando o Terraform muda; o site espera a API que ele consome.
STAGES: tuple[tuple[str, ...], ...] = (("pgbouncer",), BACKEND, ("web",))
#: O que ``register_task_definition`` aceita de volta do que ``describe_task_definition`` devolve.
REGISTRABLE = (
    "family", "taskRoleArn", "executionRoleArn", "networkMode", "containerDefinitions", "volumes",
    "placementConstraints", "requiresCompatibilities", "cpu", "memory", "pidMode", "ipcMode",
    "proxyConfiguration", "inferenceAccelerators", "ephemeralStorage", "runtimePlatform",
)  # fmt: skip
POLL_SECONDS = 10
MIGRATION_TIMEOUT = 3600
ROLLOUT_TIMEOUT = 1200


class DeployError(Exception):
    """O deploy parou. A mensagem diz o que já mudou."""


@dataclass(slots=True)
class Deploy:
    ecs: Any
    environment: str
    registry: str
    tag: str
    sleep: Callable[[float], None] = time.sleep
    now: Callable[[], float] = time.monotonic
    say: Callable[[str], None] = field(default=print)

    def image(self, service: str) -> str | None:
        """Imagem da versão. ``None``: o serviço mantém a dele (PgBouncer)."""
        if service == "pgbouncer":
            return None
        repository = "web" if service == "web" else "api"
        return f"{self.registry}/{self.environment}/{repository}:{self.tag}"

    def revision(self, service: str) -> str:
        """Revisão com a imagem da versão. Repetir o deploy reaproveita a que já existe."""
        family = f"{self.environment}-{service}"
        latest = self.ecs.describe_task_definition(taskDefinition=family)["taskDefinition"]
        image = self.image(service)
        if image is None or all(c["image"] == image for c in latest["containerDefinitions"]):
            return str(latest["taskDefinitionArn"])
        definition = {k: latest[k] for k in REGISTRABLE if k in latest}
        definition["containerDefinitions"] = [{**c, "image": image} for c in latest["containerDefinitions"]]
        return str(self.ecs.register_task_definition(**definition)["taskDefinition"]["taskDefinitionArn"])

    def services(self, names: tuple[str, ...]) -> dict[str, Any]:
        found = self.ecs.describe_services(cluster=self.environment, services=list(names))["services"]
        by_name = {s["serviceName"]: s for s in found if s["status"] == "ACTIVE"}
        if missing := sorted(set(names) - set(by_name)):
            raise DeployError(f"Serviços inexistentes em {self.environment}: {', '.join(missing)}.")
        return by_name

    def migrate(self) -> None:
        """Roda ``migrate_schemas`` em tarefa avulsa, na rede do serviço ``migrate``."""
        network = self.services(("migrate",))["migrate"]["networkConfiguration"]
        response = self.ecs.run_task(
            cluster=self.environment, taskDefinition=self.revision("migrate"), launchType="FARGATE",
            networkConfiguration=network, startedBy=f"deploy-{self.tag}"[:36], count=1,
        )  # fmt: skip
        if not response["tasks"]:
            reasons = ", ".join(f.get("reason", "?") for f in response.get("failures", []))
            raise DeployError(f"A migração não começou ({reasons}). Nenhum serviço mudou.")
        arn, limit = response["tasks"][0]["taskArn"], self.now() + MIGRATION_TIMEOUT
        while True:
            task = self.ecs.describe_tasks(cluster=self.environment, tasks=[arn])["tasks"][0]
            if task["lastStatus"] == "STOPPED":
                break
            if self.now() > limit:
                raise DeployError(f"A migração passou de {MIGRATION_TIMEOUT // 60} min e segue rodando: {arn}.")
            self.sleep(POLL_SECONDS)
        # Sem exitCode, o contêiner nem subiu (imagem ou segredo ausente).
        code = task["containers"][0].get("exitCode")
        if code != 0:
            detail = task.get("stoppedReason", "sem motivo informado")
            raise DeployError(
                f"A migração falhou (saída {code}: {detail}). Nenhum serviço mudou. "
                f"Veja o log /alvorvia/{self.environment}/migrate."
            )

    def update(self, names: tuple[str, ...]) -> None:
        targets = {name: self.revision(name) for name in names}
        current = self.services(names)
        for name, revision in targets.items():
            if current[name]["taskDefinition"] != revision:
                self.ecs.update_service(cluster=self.environment, service=name, taskDefinition=revision)
        self.wait(targets)

    def wait(self, targets: dict[str, str]) -> None:
        limit = self.now() + ROLLOUT_TIMEOUT
        while True:
            pending = []
            for name, service in self.services(tuple(targets)).items():
                primary = next(d for d in service["deployments"] if d["status"] == "PRIMARY")
                # Na volta automática, o disjuntor do ECS troca a implantação principal pela anterior.
                if primary["taskDefinition"] != targets[name] or primary.get("rolloutState") == "FAILED":
                    raise DeployError(f"{name} não ficou saudável, e o ECS voltou à versão anterior.")
                if primary.get("rolloutState") != "COMPLETED":
                    pending.append(name)
            if not pending:
                return
            if self.now() > limit:
                raise DeployError(f"Não terminaram em {ROLLOUT_TIMEOUT // 60} min: {', '.join(pending)}.")
            self.sleep(POLL_SECONDS)

    def run(self, *, migrations: bool = True) -> None:
        if migrations:
            self.say("Migrando o banco…")
            self.migrate()
        done: list[str] = []
        for stage in STAGES:
            self.say(f"Publicando {', '.join(stage)}…")
            try:
                self.update(stage)
            except DeployError as exc:
                changed = f" Já na versão nova: {', '.join(done)}." if done else ""
                raise DeployError(f"{exc}{changed} Para voltar, publique a tag anterior sem migrar.") from exc
            done += stage
        self.say(f"Versão {self.tag} no ar em {self.environment}.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--environment", required=True, help="nome do cluster, ex.: alvorvia-staging")
    parser.add_argument("--tag", required=True, help="SHA completo do commit")
    parser.add_argument("--registry", required=True)
    parser.add_argument("--region", default="sa-east-1")
    parser.add_argument("--skip-migrations", action="store_true", help="para voltar à versão anterior")
    args = parser.parse_args(argv)
    if not re.fullmatch(r"[0-9a-f]{40}", args.tag):
        parser.error("--tag deve ser o SHA completo do commit (40 caracteres).")
    deploy = Deploy(boto3.client("ecs", region_name=args.region), args.environment, args.registry, args.tag)
    try:
        deploy.run(migrations=not args.skip_migrations)
    except DeployError as exc:
        print(f"ERRO: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
