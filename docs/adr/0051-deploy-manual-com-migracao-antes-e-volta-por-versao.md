# ADR-0051: Publicar por acionamento manual, migrar antes e voltar republicando a versão anterior

| Campo | Valor |
|---|---|
| Status | Proposto |
| Data | 2026-12-27 |
| Decisores | Arquitetura, Infraestrutura, Product Owner |
| Requisitos relacionados | RNF-DIS-01, RNF-SEG-07; ADR-0008, ADR-0021; DT-14 |

## Contexto

O Terraform cria os serviços, mas nada publicava uma versão nova. O `migrate` roda em todos os schemas das escolas, e o código novo depende dele. O roadmap prevê uma equipe pequena, sem plantão definido.

## Decisão

1. **Acionamento manual** no GitHub Actions, por ambiente. O workflow só aceita commits da `main`.
2. **Sem chave da AWS guardada:** a função de deploy é assumida por OIDC e só vale para o ambiente do GitHub correspondente.
3. **Ordem fixa:** imagens, migração, PgBouncer (se mudou), API com workers e agendador, site. Se a migração falhar, nenhum serviço muda.
4. **Migrações compatíveis com a versão anterior.** Durante a troca, as duas versões atendem ao mesmo tempo. Remover ou renomear coluna leva dois deploys: primeiro o código deixa de usar, depois a migração remove.
5. **Voltar é publicar a versão anterior sem migrar.** O banco não volta. As imagens são imutáveis e continuam no ECR.
6. **O Terraform cria a definição da tarefa, e o deploy troca a imagem dela.** Uma mudança de variável feita no Terraform chega ao serviço no deploy seguinte.
7. **O disjuntor do ECS desfaz sozinho** uma versão que não fica saudável, e o deploy termina com erro.

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| **Manual, com troca gradual do ECS (recomendada)** | Simples; sem recurso novo; alguém acompanha | Depende de uma pessoa |
| Automático a cada commit na `main` | Entrega rápida | Risco alto sem plantão e sem histórico de estabilidade |
| Azul/verde com CodeDeploy | Volta instantânea | Dobro de tarefas durante a troca; mais peças para manter |
| `terraform apply` com a nova imagem | Uma só ferramenta | O deploy passaria a poder alterar toda a infraestrutura |

## Consequências

**Positivas**

- A função de deploy não altera rede, banco nem segredos.
- Repetir um deploy interrompido é seguro.

**Negativas / custos**

- A imagem é construída uma vez em cada ambiente, a partir do mesmo commit. O conteúdo é equivalente, mas não é o mesmo arquivo.
- O agendador fica parado por alguns instantes em cada deploy, para nunca haver dois. As tarefas atrasadas rodam na varredura seguinte.
- Revisores obrigatórios do ambiente `prod` dependem do plano do GitHub para repositórios privados: **A VALIDAR**.

**Situação**

- Testado contra um ECS simulado. **Ainda não executado na AWS,** que não foi contratada.

## Referências

- `backend/ops/deploy.py`, `.github/workflows/deploy.yml`
- [Implantação em produção](../operacao/implantacao-em-producao.md)
