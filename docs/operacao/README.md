# Operação

Guias para quem mantém o ALVORVIA no ar. Os comandos AWS usam `<amb>` para `dev`, `staging` ou `prod`.

| Documento | Quando usar |
|---|---|
| [monitoramento.md](monitoramento.md) | Chegou um alarme, ou é preciso saber se o sistema está bem |
| [incidentes.md](incidentes.md) | Algo parou, está lento ou houve suspeita de vazamento |
| [backup-e-restauracao.md](backup-e-restauracao.md) | Recuperar dados, ou fazer o teste trimestral |
| [rotacao-de-chaves.md](rotacao-de-chaves.md) | Trocar uma chave, por rotina ou por suspeita de exposição |
| [testes-ponta-a-ponta.md](testes-ponta-a-ponta.md) | Conferir os fluxos críticos em um navegador real antes de publicar |
| [implantacao-em-producao.md](implantacao-em-producao.md) | Criar o ambiente, publicar ou voltar uma versão |
| [implantacao-hostinger.md](implantacao-hostinger.md) | Publicar o ambiente de homologação e demonstração em um único servidor |
| [implantacao-dokploy.md](implantacao-dokploy.md) | Publicar a homologação e demonstração no servidor com Dokploy |
| [migracao-do-legado.md](migracao-do-legado.md) | Trazer os dados de uma escola e conferir se fecham |
| [virada-e-acompanhamento.md](virada-e-acompanhamento.md) | Decidir o go-live, conduzir o dia da virada e as semanas seguintes |
| [aceite-do-piloto.md](aceite-do-piloto.md) | Conduzir a sessão de aceite com a escola piloto e assinar o termo |

## Gravidade

| Nível | Situação | Primeira resposta | Quem é avisado |
|---|---|---|---|
| **S1** | Sistema fora para todas as escolas, perda de dados ou suspeita de vazamento | 15 min | Plantão, liderança técnica e, em vazamento, DPO e Jurídico |
| **S2** | Uma escola parada, ou uma função essencial fora (login, chamada, cobrança) | 1 h | Plantão |
| **S3** | Função secundária com falha ou lentidão com alternativa | Próximo dia útil | Equipe responsável |

Prazos, escala de plantão e contatos são **A VALIDAR** com o Product Owner antes do go-live. Os nomes e telefones ficam fora do repositório.

## Papéis no incidente

- **Coordenação:** decide, registra a linha do tempo e define o próximo aviso.
- **Execução:** investiga e aplica a correção. Uma pessoa altera o ambiente por vez.
- **Comunicação:** avisa as escolas. Diz o que não funciona e quando sai o próximo aviso, sem supor a causa.

Em equipe pequena, uma pessoa pode acumular papéis. A coordenação sempre tem um nome definido.

## Depois do incidente

Em até cinco dias úteis, registre: linha do tempo, impacto (escolas e duração), causa, o que ajudou, o que atrasou e as ações com responsável e prazo. O texto trata do sistema, não de culpados.
