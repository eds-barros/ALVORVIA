# Documentação da aplicação

O que o ALVORVIA faz, como funciona e o que é preciso para usar.

> **Situação em dezembro de 2026.** As funções da educação básica descritas aqui estão implementadas e testadas em ambiente de desenvolvimento. O sistema ainda não está em produção. O que falta para o uso real está na seção 9.

## 1. O que é

O ALVORVIA é um sistema de gestão escolar que funciona no navegador. Ele reúne, em um só lugar, secretaria, sala de aula, financeiro, comunicação e portal da família. Uma mantenedora pode ter várias unidades no mesmo ambiente, com regras próprias em cada uma.

![Tela de início da Direção](imagens/dir-inicio.jpg)

## 2. Quem usa

| Perfil | O que faz no sistema |
|---|---|
| Administrador | Prepara a escola, define regras e controla os acessos |
| Direção e Coordenação | Acompanha pendências, aprova exceções e fecha o ano |
| Supervisão escolar | Marca provas e acompanha os diários |
| Secretaria | Cadastra pessoas, matricula, movimenta e emite documentos |
| Financeiro | Cria planos, recebe, cobra e acompanha a inadimplência |
| Professor | Registra aulas, chamada e notas |
| Orientação | Cuida da ficha de saúde e das adaptações |
| Encarregado de dados | Atende os pedidos de privacidade |
| Aluno e responsável | Usam o portal, no celular ou no computador |

A escola pode criar perfis próprios. Cada acesso pode valer para todas as unidades ou só para uma.

## 3. Módulos

### Cadastro de pessoas

- Cadastro único: a mesma pessoa pode ser aluno, responsável, professor e funcionário.
- Alerta de duplicidade por CPF ou por nome, nascimento e mãe.
- Responsáveis com papéis legal, pedagógico e financeiro, e registro de restrição judicial.
- Documentos com versões e validade, foto e autorizados a buscar o aluno.
- Ficha de saúde cifrada, com registro de cada consulta.
- Importação por planilha, com validação antes de gravar.

### Matrícula

- Controle de vagas por turma, com reserva enquanto a matrícula está pendente.
- Documentos exigidos e contrato com o texto da própria escola.
- Lista única dos documentos que faltam, venceram ou esperam conferência.
- Pré-matrícula em página pública e rematrícula pelo portal.
- Transferência, trancamento, reingresso e cancelamento, com declaração em PDF.

![Campanha de rematrícula](imagens/remat-det.jpg)

### Sala de aula

- Diário por turma e disciplina, com chamada no celular.
- Frequência em horas-aula e alertas de faltas em 50% e 80% do limite, ajustáveis.
- Avaliação por nota, conceito ou parecer, com regras de média e recuperação por série.
- Fechamento de etapa com lista do que falta.
- Calendário de provas publicado para as famílias.
- Quadro de horários por turma, com aviso de professor ou sala em dois lugares e consulta pelo professor e pela família.
- Ocorrências com análise da Direção ou Orientação e ciência do responsável no portal.
- Resultado final, conselho de classe com ata, boletim e histórico escolar.

![Lançamento de notas pelo professor](imagens/prof-notas.jpg)

### Financeiro

- Planos por série, com opções que a família escolhe na rematrícula.
- Parcelas geradas na matrícula e ajustadas nas movimentações.
- Descontos e bolsas com aprovação da Direção acima do limite.
- Multa, juros, baixa manual e estorno com motivo.
- PIX e boleto com baixa automática, por gateway (ver a seção 9).
- Inadimplência por responsável e lembretes automáticos, no horário definido pela escola.
- Contas a pagar com aprovação da Direção acima do limite, e fluxo de caixa de seis meses.

![Inadimplência](imagens/fin-inad.jpg)

### Almoxarifado (módulo opcional)

- Saldo de cada item por local, com estoque mínimo e lista do que repor.
- Entradas, saídas, transferências e contagens, com autor e histórico que não se altera.
- Pedido de material pela equipe, com entrega total ou parcial pela Secretaria.

### Comunicação

- Comunicados por unidade e perfil, com confirmação de leitura.
- Envio por e-mail e notificação no celular.
- Cada pessoa escolhe os avisos que quer receber.

### Portal da família e do aluno

<div class="celulares">

![Início](imagens/p-inicio.jpg)

![Financeiro](imagens/p-fin.jpg)

![Avisos](imagens/p-avisos.jpg)

</div>

O portal abre no navegador e pode ser adicionado à tela de início do celular. Não é preciso baixar em loja de aplicativos.

### Relatórios

Lista de alunos, frequência por turma, ata de notas, inadimplência, parcelas e contas a pagar, em Excel ou PDF.

### Privacidade

Fila de pedidos dos titulares com prazo, relatório dos dados em PDF, eliminação com verificação de impedimentos e termos de autorização por finalidade.

## 4. Como a escola trabalha com o sistema

| Momento | O que acontece no ALVORVIA |
|---|---|
| Antes do ano letivo | A escola cria o período, as turmas e os planos de pagamento |
| Rematrícula | A família pede pelo portal; a Secretaria confere e efetiva |
| Matrícula efetivada | O aluno entra nos diários e as parcelas são geradas |
| Durante o ano | O professor faz a chamada e lança as notas; a família acompanha |
| Fim de cada etapa | O professor fecha a etapa e o boletim aparece no portal |
| Fim do ano | A turma é apurada, o conselho decide e o resultado é publicado |

## 5. Regras que a escola ajusta

As regras do regimento ficam em **Parâmetros**, por instituição ou por unidade. Exemplos: frequência mínima, alertas de faltas, dias letivos mínimos, limite de desconto, horário dos lembretes, exigência de documentos e de contrato, página de pré-matrícula e cor da escola.

Os valores que vêm preenchidos são sugestões. A escola confere cada um com o seu regimento e com as normas da sua rede.

## 6. Segurança e privacidade

| Tema | Como funciona |
|---|---|
| Separação entre escolas | Cada instituição tem a sua própria área no banco de dados |
| Senhas | Guardadas com Argon2id, sem possibilidade de leitura |
| Duas etapas | Obrigatória para os perfis com dados mais sensíveis |
| Permissões | Definidas por perfil e por unidade |
| Dados sensíveis | Saúde e chaves de integração cifradas no banco |
| Auditoria | Quem fez o quê e quando; os registros não podem ser alterados |
| Suporte | Só entra com autorização da escola, por até 72 horas, somente leitura |
| Cópias de segurança | Previstas em produção: contínua, com guarda de 35 dias. A restauração foi testada com dados fictícios, sem diferença entre a origem e a cópia |
| Titulares | Pedidos de acesso, correção, portabilidade e eliminação com prazo |

O sistema oferece recursos para a escola atender à LGPD. A conformidade depende também dos processos, dos contratos e das decisões da escola. A avaliação jurídica desses pontos ainda está em andamento.

## 7. Tecnologia

| Parte | Escolha |
|---|---|
| Telas | Next.js e React, em português, com temas claro e escuro |
| Servidor | Python, com Django e API documentada em OpenAPI |
| Banco de dados | PostgreSQL, com um schema por instituição |
| Tarefas em segundo plano | Celery e Redis |
| Hospedagem prevista | AWS, na região de São Paulo |

Cada alteração do código passa por testes automáticos, verificação de tipos e análise de estilo antes de ser aceita.

### Desempenho medido

A medição usou uma base fictícia de 4.500 alunos em três unidades, com uma requisição por vez, no computador de desenvolvimento. Das 135 consultas medidas, 131 responderam em até 300 milissegundos em 95% das vezes. As demais ficaram abaixo de meio segundo. A capacidade com muitos usuários ao mesmo tempo ainda será medida no ambiente de homologação.

## 8. O que é preciso para usar

- Internet. A chamada e as demais telas não funcionam sem conexão.
- Um navegador atual, no computador ou no celular.
- E-mail para cada pessoa que vai entrar no sistema.
- Aplicativo autenticador no celular, para os perfis com duas etapas.
- Para receber por PIX e boleto: conta da escola no gateway de pagamento.
- Para assinatura eletrônica: contrato com o provedor escolhido.

## 9. O que falta e o que não está incluído

### Antes do uso real

| Item | Situação |
|---|---|
| Ambiente de produção | Pronto em código, com publicação e volta de versão; ainda não contratado |
| PIX e boleto | Integração com o Asaas escrita; falta homologar com uma conta de teste |
| Assinatura eletrônica | Fluxo pronto; falta escolher e integrar o provedor. Até lá, contrato em papel |
| Alarmes e cópias de segurança | Prontos em código; entram em uso com o ambiente de produção |
| Teste de segurança externo | Planejado |
| Validação jurídica | Em andamento |

### Fora desta versão

- Importação de notas, faltas e histórico de anos anteriores.
- Geração automática do quadro de horários e uso sem internet.
- Matrícula e regras acadêmicas do ensino superior.
- Nota fiscal de serviço, cartão recorrente, conciliação bancária e DRE.
- WhatsApp e SMS.
- Biblioteca, portaria e recursos humanos.

Esses itens estão no planejamento do produto. As datas dependem de priorização.

## 10. Implantação

1. **Levantamento:** unidades, séries, regras de avaliação e planos de pagamento.
2. **Preparação:** cadastro da estrutura e dos parâmetros.
3. **Importação:** alunos, responsáveis, matrículas em vigor e saldos do sistema anterior. O relatório de conferência compara os totais dos dois sistemas.
4. **Treinamento:** por perfil, com exercícios em uma escola fictícia e os manuais desta pasta.
5. **Uso acompanhado:** início por uma unidade ou por um módulo.

O prazo é definido depois do levantamento.
