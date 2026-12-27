# Contrato de tratamento de dados (minuta)

!!! danger "Minuta técnica: não assinar como está"
    Escrita pela equipe técnica para o Jurídico e o DPO trabalharem sobre fatos do sistema. **Nenhum advogado a revisou.** Todo prazo, multa e interpretação legal está entre colchetes ou marcado **A VALIDAR** (AV-01, AV-05, AV-09). O item 7 do go/no-go só fecha com o contrato revisado e assinado.

## Como usar

1. Jurídico e DPO revisam as cláusulas e resolvem os pontos da [lista final](#pontos-a-resolver).
2. O fornecedor preenche os colchetes e confere os anexos com o ambiente de produção real.
3. A escola confere o Anexo I: módulos contratados e categorias de dados.
4. As partes assinam antes de qualquer dado real entrar no sistema, inclusive no primeiro ensaio de migração.

---

## Partes

**CONTROLADORA:** [razão social da escola], CNPJ [número], representada por [nome e cargo].

**OPERADORA:** [razão social do fornecedor do ALVORVIA], CNPJ [número], representada por [nome e cargo].

Este instrumento integra o contrato de prestação de serviços nº [número], de [data]. Se houver conflito sobre dados pessoais, vale este instrumento.

## 1. Objeto e papéis

1.1. A OPERADORA trata dados pessoais em nome da CONTROLADORA para fornecer o sistema ALVORVIA, conforme o Anexo I.

1.2. A CONTROLADORA decide as finalidades e os elementos essenciais do tratamento. A OPERADORA segue essas decisões (Lei nº 13.709/2018, art. 5º, VI e VII, e art. 39). **A VALIDAR:** enquadramento da conta global de acesso, que pode servir a mais de uma escola (ADR-0004).

1.3. A OPERADORA não usa os dados para finalidade própria, não os vende, não faz publicidade com eles e não os usa para treinar modelos de inteligência artificial.

## 2. Instruções

2.1. São instruções da CONTROLADORA: este contrato, a configuração feita por seus usuários no sistema e os pedidos escritos de [cargo autorizado].

2.2. Se a OPERADORA entender que uma instrução viola a lei, avisa a CONTROLADORA e pode suspender só essa instrução até a resposta.

2.3. Cabe à CONTROLADORA definir a base legal de cada tratamento, informar os titulares, manter corretos os perfis de acesso e desligar quem sai da equipe.

## 3. Crianças, adolescentes e dados sensíveis

3.1. O tratamento observa o melhor interesse da criança e do adolescente (art. 14). **A VALIDAR:** quais tratamentos dependem de consentimento.

3.2. Dados de saúde só são acessíveis a quem tem permissão própria. Toda leitura fica registrada.

3.3. O portal mostra dados do menor somente a responsável com vínculo vigente e sem restrição de acesso. A CONTROLADORA registra no sistema, sem demora, as decisões judiciais que restrinjam acesso.

## 4. Segurança e sigilo

4.1. A OPERADORA mantém, no mínimo, as medidas do Anexo II e não reduz o nível de proteção durante o contrato.

4.2. Só acessam os dados as pessoas da OPERADORA que precisam deles, sujeitas a compromisso de sigilo que continua depois do vínculo.

4.3. O suporte só entra no ambiente da escola com autorização registrada, com motivo e prazo. O acesso fica na trilha de auditoria.

4.4. Dados reais não são usados em desenvolvimento, teste ou demonstração.

## 5. Suboperadores

5.1. A CONTROLADORA autoriza os suboperadores do Anexo III.

5.2. Inclusão ou troca é avisada com [prazo] de antecedência. A CONTROLADORA pode se opor por motivo fundamentado; sem acordo, pode encerrar o serviço afetado sem multa. **A VALIDAR.**

5.3. A OPERADORA impõe aos suboperadores obrigações equivalentes e responde por eles perante a CONTROLADORA, nos limites da lei e deste contrato.

5.4. Os provedores de pagamento e de assinatura eletrônica são contratados pela própria escola, em conta própria. **A VALIDAR:** papel desses provedores (operador da escola ou controlador independente).

## 6. Local dos dados

6.1. Banco, arquivos e cópias de segurança ficam no Brasil (AWS, região sa-east-1, São Paulo).

6.2. O Anexo III indica os serviços que podem envolver tratamento fora do Brasil. **A VALIDAR:** instrumento de transferência internacional aplicável.

## 7. Direitos dos titulares

7.1. A CONTROLADORA responde aos titulares. O sistema oferece registro do pedido, relatório de acesso e portabilidade, eliminação e histórico.

7.2. Pedido recebido diretamente pela OPERADORA é encaminhado à CONTROLADORA em até [prazo], sem resposta de mérito ao titular.

7.3. O que o sistema não atender sozinho, a OPERADORA apoia em até [prazo].

## 8. Incidentes

8.1. A OPERADORA avisa a CONTROLADORA em até [prazo em horas] depois de tomar conhecimento de incidente com dados dela, mesmo que a apuração não tenha terminado, no contato do Anexo IV.

8.2. O aviso traz, conforme conhecido: o que ocorreu, dados e titulares afetados, medidas tomadas, riscos e contato. A OPERADORA complementa conforme apura.

8.3. A comunicação à ANPD e aos titulares é decisão da CONTROLADORA (art. 48). A OPERADORA fornece as informações e preserva as provas. **A VALIDAR:** prazos e conteúdo na regulamentação vigente.

## 9. Registros e auditoria

9.1. As partes mantêm registro das operações de tratamento (art. 37).

9.2. A OPERADORA entrega, mediante pedido, o resumo do último teste de intrusão, o resultado do último teste de restauração e a descrição atualizada das medidas do Anexo II.

9.3. A CONTROLADORA pode auditar o cumprimento [uma vez por ano] e depois de incidente, com aviso de [prazo], sem acesso a dados de outras escolas.

## 10. Prazo, devolução e eliminação

10.1. Este instrumento vale enquanto a OPERADORA tratar dados da CONTROLADORA.

10.2. No encerramento, a OPERADORA entrega os dados em formato estruturado em até [prazo] e mantém o acesso de leitura por [prazo].

10.3. Depois da confirmação da entrega, elimina os dados em até [prazo] e emite termo de eliminação. As cópias de segurança expiram sozinhas em até 35 dias, e as versões antigas de arquivos, em até 90.

10.4. A OPERADORA conserva só o que a lei exigir, informando o quê e por quanto tempo. **A VALIDAR** (AV-09): guarda do histórico escolar e dos registros financeiros, e de quem é essa obrigação depois da devolução.

!!! warning "Fato do sistema"
    A exportação e a eliminação dos dados de uma escola inteira (RN-LGPD-005) **não existem como função pronta**. Hoje exigiriam trabalho manual da equipe técnica. Não prometa prazo curto nas cláusulas 10.2 e 10.3 antes de essa função ser entregue.

## 11. Responsabilidade

11.1. Cada parte responde pelo dano que causar ao descumprir a lei ou este contrato (art. 42). **A VALIDAR:** limites, regresso, multa e seguro.

## 12. Disposições finais

12.1. Mudança na lei ou na orientação da ANPD que afete este contrato obriga as partes a revisá-lo.

12.2. Foro: [comarca].

[Local e data]

| CONTROLADORA | OPERADORA |
|---|---|
| Nome, cargo e assinatura | Nome, cargo e assinatura |

---

## Anexo I: descrição do tratamento

| Titulares | Dados | Finalidade | Observação |
|---|---|---|---|
| Alunos, inclusive menores | Identificação, contato, filiação, documentos, foto | Cadastro e matrícula | CPF exibido mascarado |
| Alunos | Saúde, deficiência, adaptações pedagógicas, cor ou raça | Segurança do aluno, inclusão e obrigações da escola | Sensíveis. Base legal de cor ou raça: **A VALIDAR** |
| Alunos | Notas, frequência, conteúdo, resultado | Vida escolar | |
| Responsáveis | Identificação, contato, vínculo, restrição de guarda | Representação do aluno e comunicação | |
| Pagadores | CPF, plano, parcelas, pagamentos e atrasos | Cobrança | Dados de cartão não são guardados |
| Equipe | Identificação, contato, função, disciplinas | Gestão e acesso | Sem folha de pagamento |
| Candidatos à matrícula | Dados do formulário e documentos | Pré-matrícula | |
| Todos os usuários | Conta, sessões, endereço IP, navegador, ações | Segurança e auditoria | |

**Módulos contratados:** [preencher]. Módulo não contratado não trata dados.

**Duração:** a do contrato principal, mais os prazos da cláusula 10. **Trilha de auditoria:** 5 anos por padrão (**A VALIDAR**, AV-01).

## Anexo II: medidas de segurança

A coluna "Situação" diz o que já tem prova e o que depende do ambiente de produção. **Atualize-a antes de assinar.**

| Medida | Situação em 2026-12-27 |
|---|---|
| Dados de cada escola em schema próprio; sessão de uma escola recusada em outra | Testada em todas as rotas |
| Permissão por perfil, unidade, turma ou família | Testada em todas as rotas |
| Segunda etapa de login (TOTP) e bloqueio por tentativas | Testada. Obrigatoriedade varia por perfil |
| Saúde e segredos cifrados no campo, com troca de chave | Testada |
| Trilha de auditoria de alterações e de leituras sensíveis | Testada |
| Arquivos privados, com endereço temporário | Testada; antimalware só pode ser exercitado na AWS |
| Tráfego cifrado e discos cifrados | Escrito em Terraform; falta o ambiente |
| Cópia contínua, retenção de 35 dias e segunda cópia em outra conta | Escrito em Terraform; falta o ambiente |
| Teste de intrusão interno | Feito; [relatório](pentest-interno.md) |
| Teste de intrusão independente | **Pendente** |

## Anexo III: suboperadores e serviços externos

| Serviço | O que recebe | Local | Contratado por |
|---|---|---|---|
| Amazon Web Services | Todos os dados do sistema | sa-east-1, Brasil | Fornecedor |
| Amazon SES | Endereço e texto dos e-mails | sa-east-1, Brasil | Fornecedor |
| Serviços de notificação dos navegadores (Google, Apple, Mozilla, Microsoft) | Endereço do aparelho e aviso cifrado, só para quem ativa | Pode ser fora do Brasil (**A VALIDAR**) | Fornecedor |
| ViaCEP | Só o CEP digitado, sem identificar a pessoa | **A VALIDAR** | Consulta pública |
| Asaas (PIX e boleto) | Nome, CPF, contato do pagador e valor | **A VALIDAR** com o provedor | Escola |
| Clicksign ou ZapSign (assinatura) | Contrato, nome, e-mail e dados do signatário | **A VALIDAR** com o provedor | Escola |

Asaas e assinatura eletrônica ainda não estão homologados. O GitHub guarda só código e dados fictícios.

## Anexo IV: contatos

| Papel | CONTROLADORA | OPERADORA |
|---|---|---|
| Encarregado de dados | [nome, e-mail, telefone] | [nome, e-mail, telefone] |
| Aviso de incidente, 24 horas | [contato] | [contato] |
| Instruções e suporte | [contato] | [contato] |

---

## Pontos a resolver

| # | Ponto | Quem |
|---|---|---|
| 1 | Papéis das partes e da conta global (cláusula 1.2) | Jurídico e DPO |
| 2 | Base legal por categoria; consentimento de menores; cor ou raça | DPO e escola |
| 3 | Prazos das cláusulas 5.2, 7.2, 7.3, 8.1, 9.3, 10.2 e 10.3 | Jurídico e Product Owner |
| 4 | Papel e local dos provedores de pagamento e assinatura | Jurídico |
| 5 | Transferência internacional nas notificações dos navegadores | DPO |
| 6 | Guarda de documentos escolares e da trilha de auditoria | Jurídico e Regulatório |
| 7 | Limite de responsabilidade, multa e seguro | Jurídico |
| 8 | Quando entregar a exportação e a eliminação de uma escola inteira | Product Owner |
