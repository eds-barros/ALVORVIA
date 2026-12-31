# ADR-0058: Homologar e demonstrar em um único servidor com Docker Compose, só com dados fictícios

| Campo | Valor |
|---|---|
| Status | Aceito (2026-12-31) |
| Data | 2026-12-30 |
| Decisores | Product Owner, Arquitetura, Infraestrutura |
| Requisitos relacionados | RNF-SEG-02, RNF-DIS-01; ADR-0008, ADR-0012, ADR-0017, ADR-0018, ADR-0051 |

## Contexto

Falta um endereço público para demonstrar o sistema e receber os avisos da ZapSign e do Asaas. O staging projetado na AWS custa de US$ 800 a 1.200 por mês (estimativa), alto demais para isso. O Product Owner propôs a Hostinger e, em 2026-12-30, pediu a publicação no servidor que já tem, administrado pelo Dokploy.

## Decisão

1. **O servidor com Dokploy que o Product Owner já tem** (`infra/dokploy`), com Docker Compose e as mesmas imagens da produção. O ADR-0008 continua valendo para a produção. A Hostinger (`infra/hostinger`) fica como reserva, já testada.
2. **Somente dados fictícios.** Não há disponibilidade garantida, antivírus nos arquivos nem cópia fora do servidor.
3. **Configuração própria** (`config.settings.homologation`): herda a de produção, com segunda etapa obrigatória no login, e guarda os arquivos no disco. Assinatura e cobrança de verdade ficam desligadas no código, sem variável que as ligue.
4. **Certificado HTTPS por escola.** No Dokploy, o Traefik o emite para cada domínio cadastrado no painel. Na Hostinger, o Caddy o emite na primeira visita, depois de perguntar à API se o endereço existe.
5. **Só o proxy tem porta pública.** No Dokploy, só a entrada e a caixa de e-mails participam da rede dividida com os outros sistemas. A API pública se limita a `/api/v1/webhooks/`. Banco e filas ficam em uma rede sem internet.
6. **E-mails retidos no Mailpit** (no Dokploy, com usuário e senha), para nenhuma mensagem de teste chegar a alguém.
7. **Publicação na ordem do ADR-0051:** construir, copiar, migrar e trocar. No Dokploy, a ordem está nas dependências do Compose; na Hostinger, em um script.

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| **Servidor existente com Dokploy (escolhida)** | Sem custo novo; publicação pelo navegador | Recursos divididos com outros sistemas; cada escola exige um cadastro no painel |
| Servidor próprio na Hostinger | Custo baixo e em reais; isolado; escolas novas sem cadastro de domínio | Mais uma máquina para contratar e manter |
| Amazon Lightsail | Mesmo fornecedor da produção | Mais caro, em dólar |
| Staging completo na AWS | Igual à produção | Custo alto nesta fase |
| Certificado curinga por DNS | Não expõe o nome das escolas no registro público de certificados | Exige chave do DNS no servidor e imagem própria do Caddy |

## Consequências

**Positivas**

- O CI sobe a pilha inteira a cada commit e testa cópia, restauração e volta de versão.
- Mudar de fornecedor é repetir o guia em outro servidor.

**Negativas / custos**

- No Dokploy, uma construção pesada pode afetar os outros sistemas da máquina.
- **A VALIDAR:** capacidade do servidor e país onde ele está.
- A publicação tira o sistema do ar por alguns instantes.
- **Não substitui o staging da AWS** para teste de carga, RPO/RTO e pentest.
- O endereço de cada escola aparece no registro público de certificados.

## Referências

- `infra/dokploy/`, `.github/workflows/dokploy.yml`
- `infra/hostinger/`, `.github/workflows/hostinger.yml`
- [Publicação no Dokploy](../operacao/implantacao-dokploy.md)
- [Publicação na Hostinger](../operacao/implantacao-hostinger.md)
