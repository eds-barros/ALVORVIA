# Gerada por Django 5.2 e ajustada manualmente: a tabela é particionada por mês, o que o
# Django não cria. O estado do model vem de ``state_operations``; o banco, do SQL abaixo.
# Decisões: ADR-0010 (auditoria append-only) e ADR-0015 (chave primária composta).

import apps.core.models.base
import django.contrib.postgres.fields
from django.db import migrations, models

CREATE_SQL = """
CREATE TABLE audit_entry (
    id uuid NOT NULL,
    occurred_at timestamp with time zone NOT NULL,
    actor_id uuid NULL,
    actor_type varchar(10) NOT NULL,
    active_role varchar(60) NOT NULL,
    action varchar(30) NOT NULL,
    outcome varchar(10) NOT NULL,
    entity_type varchar(120) NOT NULL,
    entity_id uuid NULL,
    unit_id uuid NULL,
    changes jsonb NULL,
    fields_viewed varchar(80)[] NULL,
    reason text NOT NULL,
    ip_address inet NULL,
    user_agent varchar(300) NOT NULL,
    request_id varchar(64) NOT NULL,
    correlation_id varchar(64) NOT NULL,
    CONSTRAINT audit_entry_pkey PRIMARY KEY (id, occurred_at)
) PARTITION BY RANGE (occurred_at);

COMMENT ON TABLE audit_entry IS 'Trilha de auditoria append-only, particionada por mês (ADR-0010)';
COMMENT ON COLUMN audit_entry.occurred_at IS 'Instante do evento (UTC); chave de partição';
COMMENT ON COLUMN audit_entry.actor_id IS 'identity.User; nulo para sistema';
COMMENT ON COLUMN audit_entry.entity_type IS 'app_label.Model';
COMMENT ON COLUMN audit_entry.unit_id IS 'Unidade relacionada, para escopo de consulta';
COMMENT ON COLUMN audit_entry.changes IS 'Diferença de campos, mascarada por classe de dado';
COMMENT ON COLUMN audit_entry.reason IS 'Justificativa informada pelo usuário';

-- Partição padrão: recebe linhas apenas se a manutenção mensal falhar (alerta operacional).
CREATE TABLE audit_entry_default PARTITION OF audit_entry DEFAULT;

CREATE INDEX audit_entity_idx ON audit_entry (entity_type, entity_id, occurred_at);
CREATE INDEX audit_actor_idx ON audit_entry (actor_id, occurred_at);
CREATE INDEX audit_action_idx ON audit_entry (action, occurred_at);

-- Append-only: bloqueia UPDATE e DELETE em todas as partições.
CREATE FUNCTION audit_entry_block_mutation() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'audit_entry é somente inserção (ADR-0010)' USING ERRCODE = 'insufficient_privilege';
END
$$;

CREATE TRIGGER audit_entry_append_only
    BEFORE UPDATE OR DELETE ON audit_entry
    FOR EACH ROW EXECUTE FUNCTION audit_entry_block_mutation();
"""

DROP_SQL = """
DROP TABLE IF EXISTS audit_entry CASCADE;
DROP FUNCTION IF EXISTS audit_entry_block_mutation();
"""


def create_initial_partitions(apps, schema_editor):
    from django.conf import settings

    from apps.audit.partitions import ensure_partitions

    ensure_partitions(schema_editor.connection, settings.AUDIT_PARTITION_MONTHS_AHEAD)


class Migration(migrations.Migration):

    initial = True

    dependencies = []

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[
                migrations.RunSQL(CREATE_SQL, reverse_sql=DROP_SQL),
                migrations.RunPython(create_initial_partitions, migrations.RunPython.noop),
            ],
            state_operations=[
                migrations.CreateModel(
                    name='AuditEntry',
                    fields=[
                        ('pk', models.CompositePrimaryKey('id', 'occurred_at', blank=True, editable=False, primary_key=True, serialize=False)),
                        ('id', models.UUIDField(default=apps.core.models.base.new_uuid, editable=False)),
                        ('occurred_at', models.DateTimeField(db_comment='Instante do evento (UTC); chave de partição')),
                        ('actor_id', models.UUIDField(blank=True, db_comment='identity.User; nulo para sistema', null=True)),
                        ('actor_type', models.CharField(choices=[('user', 'Usuário'), ('system', 'Sistema'), ('support', 'Suporte da plataforma'), ('anonymous', 'Anônimo')], max_length=10)),
                        ('active_role', models.CharField(blank=True, max_length=60)),
                        ('action', models.CharField(choices=[('create', 'Criação'), ('update', 'Alteração'), ('delete', 'Exclusão'), ('view_sensitive', 'Consulta a dado sensível'), ('export', 'Exportação'), ('login', 'Login'), ('login_failed', 'Falha de login'), ('logout', 'Logout'), ('mfa', 'Evento de MFA'), ('password_change', 'Troca de senha'), ('permission_denied', 'Acesso negado'), ('permission_change', 'Alteração de permissões')], max_length=30)),
                        ('outcome', models.CharField(choices=[('success', 'Sucesso'), ('denied', 'Negado'), ('failure', 'Falha')], default='success', max_length=10)),
                        ('entity_type', models.CharField(blank=True, db_comment='app_label.Model', max_length=120)),
                        ('entity_id', models.UUIDField(blank=True, null=True)),
                        ('unit_id', models.UUIDField(blank=True, db_comment='Unidade relacionada, para escopo de consulta', null=True)),
                        ('changes', models.JSONField(blank=True, db_comment='Diferença de campos, mascarada por classe de dado', null=True)),
                        ('fields_viewed', django.contrib.postgres.fields.ArrayField(base_field=models.CharField(max_length=80), blank=True, null=True, size=None)),
                        ('reason', models.TextField(blank=True, db_comment='Justificativa informada pelo usuário')),
                        ('ip_address', models.GenericIPAddressField(blank=True, null=True)),
                        ('user_agent', models.CharField(blank=True, max_length=300)),
                        ('request_id', models.CharField(blank=True, max_length=64)),
                        ('correlation_id', models.CharField(blank=True, max_length=64)),
                    ],
                    options={
                        'db_table': 'audit_entry',
                        'db_table_comment': 'Trilha de auditoria append-only, particionada por mês (ADR-0010)',
                        'indexes': [models.Index(fields=['entity_type', 'entity_id', 'occurred_at'], name='audit_entity_idx'), models.Index(fields=['actor_id', 'occurred_at'], name='audit_actor_idx'), models.Index(fields=['action', 'occurred_at'], name='audit_action_idx')],
                    },
                ),
            ],
        ),
    ]
