"""Deploy no ECS (DT-14, ADR-0051), contra um ECS falso que guarda estado."""

from __future__ import annotations

from typing import Any

import boto3
import pytest

from ops.deploy import REGISTRABLE, Deploy, DeployError, main

ENV, REGISTRY, NEW, OLD = "alvorvia-test", "123.dkr.ecr.sa-east-1.amazonaws.com", "b" * 40, "a" * 40
SERVICES = ("pgbouncer", "api", "worker", "beat", "web", "migrate")


class FakeEcs:
    """``broken``: serviços que o disjuntor do ECS devolve à versão anterior."""

    def __init__(self, *, exit_code: int | None = 0, broken: tuple[str, ...] = (), stuck: tuple[str, ...] = ()) -> None:
        self.exit_code, self.broken, self.stuck = exit_code, broken, stuck
        self.calls: list[tuple[str, str]] = []
        self.families: dict[str, list[dict[str, Any]]] = {}
        for name in SERVICES:
            repository = {"web": "web", "pgbouncer": "pgbouncer"}.get(name, "api")
            self._add(name, f"{REGISTRY}/{ENV}/{repository}:{OLD}")
        self.current = {name: self._latest(name)["taskDefinitionArn"] for name in SERVICES}

    def _add(self, name: str, image: str) -> dict[str, Any]:
        revisions = self.families.setdefault(f"{ENV}-{name}", [])
        definition = {
            "family": f"{ENV}-{name}", "taskDefinitionArn": f"{name}:{len(revisions) + 1}", "revision": 1,
            "status": "ACTIVE", "cpu": "512",
            "containerDefinitions": [{"name": name, "image": image, "secrets": [{"name": "X", "valueFrom": "arn"}]}],
        }  # fmt: skip
        revisions.append(definition)
        return definition

    def _latest(self, name: str) -> dict[str, Any]:
        return self.families[f"{ENV}-{name}"][-1]

    def image(self, name: str) -> str:
        arn = self.current[name]
        return str(self.families[f"{ENV}-{name}"][int(arn.split(":")[1]) - 1]["containerDefinitions"][0]["image"])

    def describe_task_definition(self, taskDefinition: str) -> dict[str, Any]:  # noqa: N803
        return {"taskDefinition": self.families[taskDefinition][-1]}

    def register_task_definition(self, **definition: Any) -> dict[str, Any]:
        assert set(definition) <= set(REGISTRABLE)
        (container,) = definition["containerDefinitions"]
        assert container["secrets"]  # só a imagem muda
        self.calls.append(("register", container["name"]))
        return {"taskDefinition": self._add(container["name"], container["image"])}

    def describe_services(self, cluster: str, services: list[str]) -> dict[str, Any]:
        assert cluster == ENV
        rows = []
        for name in services:
            if name in self.broken and self.image(name).endswith(NEW):
                self.current[name] = f"{name}:1"
            state = "IN_PROGRESS" if name in self.stuck else "COMPLETED"
            rows.append(
                {
                    "serviceName": name, "status": "ACTIVE", "taskDefinition": self.current[name],
                    "networkConfiguration": {"awsvpcConfiguration": {"subnets": ["s"]}},
                    "deployments": [
                        {"status": "ACTIVE", "taskDefinition": "outra", "rolloutState": "COMPLETED"},
                        {"status": "PRIMARY", "taskDefinition": self.current[name], "rolloutState": state},
                    ],
                }
            )  # fmt: skip
        return {"services": rows}

    def update_service(self, cluster: str, service: str, taskDefinition: str) -> None:  # noqa: N803
        self.calls.append(("update", service))
        self.current[service] = taskDefinition

    def run_task(self, **kwargs: Any) -> dict[str, Any]:
        assert kwargs["networkConfiguration"]
        assert len(kwargs["startedBy"]) <= 36
        self.calls.append(("migrate", kwargs["taskDefinition"]))
        return {"tasks": [{"taskArn": "t"}]}

    def describe_tasks(self, **_kwargs: Any) -> dict[str, Any]:
        container = {} if self.exit_code is None else {"exitCode": self.exit_code}
        return {"tasks": [{"lastStatus": "STOPPED", "containers": [container], "stoppedReason": "motivo"}]}


def _deploy(ecs: FakeEcs, tag: str = NEW) -> Deploy:
    clock = iter(range(0, 10**6, 60))
    return Deploy(ecs, ENV, REGISTRY, tag, sleep=lambda _s: None, now=lambda: next(clock), say=lambda _m: None)


def test_migra_antes_e_publica_na_ordem() -> None:
    ecs = FakeEcs()
    _deploy(ecs).run()
    steps = [c for c in ecs.calls if c[0] != "register"]
    assert steps[0] == ("migrate", "migrate:2")  # já com a imagem nova
    assert [s for _, s in steps[1:]] == ["api", "worker", "beat", "web"]
    assert ecs.image("web") == f"{REGISTRY}/{ENV}/web:{NEW}"
    assert ecs.image("beat") == f"{REGISTRY}/{ENV}/api:{NEW}"
    assert ecs.image("pgbouncer").endswith(OLD)

    # Repetir o mesmo deploy não cria revisão nem reinicia serviço.
    ecs.calls.clear()
    _deploy(ecs).run()
    assert ecs.calls == [("migrate", "migrate:2")]


def test_mudanca_do_terraform_chega_no_deploy_seguinte() -> None:
    ecs = FakeEcs()
    ecs._add("pgbouncer", "pgbouncer:novo")
    _deploy(ecs).run()
    assert ecs.image("pgbouncer") == "pgbouncer:novo"


@pytest.mark.parametrize("exit_code", [1, None])
def test_migracao_com_falha_nao_troca_servico(exit_code: int | None) -> None:
    ecs = FakeEcs(exit_code=exit_code)
    with pytest.raises(DeployError, match="Nenhum serviço mudou"):
        _deploy(ecs).run()
    assert not [c for c in ecs.calls if c[0] == "update"]


def test_volta_automatica_do_ecs_e_erro_e_para_antes_do_site() -> None:
    ecs = FakeEcs(broken=("api",))
    with pytest.raises(DeployError, match=r"api não ficou saudável.*Já na versão nova: pgbouncer"):
        _deploy(ecs).run()
    assert ("update", "web") not in ecs.calls


def test_servico_que_nao_termina_esgota_o_prazo() -> None:
    with pytest.raises(DeployError, match="Não terminaram em 20 min: worker"):
        _deploy(FakeEcs(stuck=("worker",))).run()


def test_voltar_versao_nao_migra(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    ecs = FakeEcs()
    monkeypatch.setattr(boto3, "client", lambda *_a, **_k: ecs)
    args = ["--environment", ENV, "--registry", REGISTRY, "--tag"]
    assert main([*args, NEW, "--skip-migrations"]) == 0
    assert "migrate" not in {c[0] for c in ecs.calls}
    assert "no ar" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        main([*args, "main"])  # etiqueta que muda de conteúdo não serve para voltar
    ecs.broken = ("web",)
    assert main([*args, "c" * 40]) == 0
