# ADR-0058: Homologar e demonstrar em um único servidor com Docker Compose, só com dados fictícios

| Campo | Valor |
|---|---|
| Status | Proposto |
| Data | 2026-12-30 |
| Decisores | Product Owner, Arquitetura, Infraestrutura |
| Requisitos relacionados | RNF-SEG-02, RNF-DIS-01; ADR-0008, ADR-0012, ADR-0017, ADR-0018, ADR-0051 |

## Contexto

Falta um endereço público para demonstrar o sistema e receber os avisos da ZapSign e do Asaas. O staging projetado na AWS custa de US$ 800 a 1.200 por mês (estimativa), alto demais para isso. O Product Owner propôs a Hostinger.

## Decisão

1. **Um servidor virtual na Hostinger, no Brasil,** com Docker Compose e as mesmas imagens da produção. O ADR-0008 continua valendo para a produção.
2. **Somente dados fictícios.** Não há disponibilidade garantida, antivírus nos arquivos nem cópia fora do servidor.
3. **Configuração própria** (`config.settings.homologation`): herda a de produção, com segunda etapa obrigatória no login, e guarda os arquivos no disco. Assinatura e cobrança de verdade ficam desligadas no código, sem variável que as ligue.
4. **Certificado HTTPS por escola, emitido na primeira visita** pelo Caddy, que antes pergunta à API se o endereço existe.
5. **Só o Caddy tem porta pública.** A API pública se limita a `/api/v1/webhooks/`. Banco e filas ficam em uma rede sem internet.
6. **E-mails retidos no Mailpit** por padrão, para nenhuma mensagem de teste chegar a alguém.
7. **Publicação por um script no servidor,** na ordem do ADR-0051: construir, copiar, migrar, trocar e conferir.

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| **Servidor único na Hostinger (recomendada)** | Custo baixo e em reais; portável para qualquer servidor com Docker | Tudo depende de uma máquina; manutenção nossa |
| Amazon Lightsail | Mesmo fornecedor da produção | Mais caro, em dólar |
| Staging completo na AWS | Igual à produção | Custo alto nesta fase |
| Certificado curinga por DNS | Não expõe o nome das escolas no registro público de certificados | Exige chave do DNS no servidor e imagem própria do Caddy |

## Consequências

**Positivas**

- O CI sobe a pilha inteira a cada commit e testa cópia, restauração e volta de versão.
- Mudar de fornecedor é repetir o guia em outro servidor.

**Negativas / custos**

- A publicação tira o sistema do ar por alguns instantes.
- **Não substitui o staging da AWS** para teste de carga, RPO/RTO e pentest.
- O endereço de cada escola aparece no registro público de certificados.

## Referências

- `infra/hostinger/`, `.github/workflows/hostinger.yml`
- [Publicação na Hostinger](../operacao/implantacao-hostinger.md)
