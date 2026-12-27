# ADR-0048: Guardar a segunda cópia de segurança em outra conta AWS, na mesma região do Brasil

| Campo | Valor |
|---|---|
| Status | Proposto |
| Data | 2026-12-27 |
| Decisores | Arquitetura, Segurança, Encarregado de dados (DPO), Product Owner |
| Requisitos relacionados | RNF-DIS-02, RNF-DIS-03, RNF-LGPD-*, ADR-0008, ADR-0013, ADR-0021 |

## Contexto

O RNF-DIS-03 pede 35 dias de retenção e cópia em "conta/região secundária". A recuperação pontual do RDS atende o RPO de 15 minutos, mas mora na mesma conta: quem apagar a conta, ou a invadir como administrador, leva junto o banco e as cópias.

A AWS tem uma só região no Brasil (sa-east-1). Copiar para outra região tira do país dados de crianças e adolescentes, inclusive de saúde. Isso é transferência internacional (LGPD, art. 33), e o ADR-0008 fixou os dados no Brasil.

## Decisão

1. **AWS Backup diário** do banco e do bucket de arquivos, com 35 dias de retenção, em cofre próprio cifrado.
2. **Trava no cofre** em modo de governança: recusa apagar cópias com menos de 7 dias.
3. **Segunda cópia em outra conta AWS, em sa-east-1,** sem acesso da equipe do dia a dia. O Terraform recusa um cofre de outra região.
4. **A recuperação pontual do RDS continua** como caminho principal de restauração.
5. **Teste trimestral** com `ops.restore_drill`.

## Alternativas consideradas

| Alternativa | Prós | Contras |
|---|---|---|
| **Outra conta, mesma região (recomendada)** | Resiste a conta invadida ou apagada; dados no Brasil | Não cobre a perda da região inteira |
| Outra região (ex.: us-east-1) | Cobre a perda da região | Transferência internacional de dados de menores: base legal e contrato **A VALIDAR** |
| Só a recuperação pontual do RDS | Sem custo novo | Some com a conta; não atende o RNF-DIS-03 |
| Outro provedor no Brasil | Independe da AWS | Mais um operador de dados, outro contrato e ferramenta própria de cópia |

## Consequências

**Positivas**

- A invasão da conta principal não destrói as cópias.
- Não há transferência internacional.

**Negativas / custos**

- Uma falha longa de toda a região deixa o sistema fora até ela voltar. O RTO de 4 h **não** está garantido nesse caso.
- Custo do armazenamento em dobro, **A VALIDAR**.
- As chaves dos campos cifrados precisam de guarda separada: sem elas, a cópia não abre por completo.

**Ações decorrentes**

- Criar a conta secundária e o cofre, com política que aceite cópias da conta principal (C9.4).
- O DPO confirma se a leitura de "conta/região secundária" do RNF-DIS-03 é aceita.

## Referências

- [Backup e restauração](../operacao/backup-e-restauracao.md)
- `infra/terraform/modules/backup`
