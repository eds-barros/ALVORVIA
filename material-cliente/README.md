# Material para clientes

Apresentação, documentação e manuais do ALVORVIA. As telas usam uma escola fictícia, o "Colégio Horizonte". Nenhum nome, documento ou valor é real.

| Pasta | Conteúdo | Para quem |
|---|---|---|
| `1-apresentacao/` | Dez slides em PowerPoint, com notas para quem apresenta, e a versão em PDF | Futuros clientes |
| `2-documentacao/` | O que o sistema faz, segurança, tecnologia, o que falta e implantação | Direção, mantenedora e TI da escola |
| `3-manuais/` | Um manual por perfil, em PDF | Usuários da escola |
| `4-treinamento/` | Plano de treinamento com exercícios por perfil e planilhas de treino | Direção e quem conduz as turmas |
| `fontes/` | Textos, imagens e geradores | Equipe do ALVORVIA |

## Antes de apresentar

- Inclua o seu contato no último slide. A apresentação não traz preço, contato nem prazo.
- O slide 9 mostra o que falta para o uso real. Atualize-o quando um item for concluído.
- Não prometa conformidade legal automática. Os pontos jurídicos ainda estão em validação.

## Como atualizar

1. Edite os textos em `fontes/documentacao.md`, `fontes/treinamento.md` e `fontes/manuais/`.
2. Gere os PDFs, com o pacote `markdown` e o Google Chrome instalados:

    ```bash
    python material-cliente/fontes/gerar_pdfs.py            # todos
    python material-cliente/fontes/gerar_pdfs.py financeiro # só um
    ```

3. Gere a apresentação, em uma pasta com `pptxgenjs` e `jszip` instalados:

    ```bash
    NODE_PATH=./node_modules node material-cliente/fontes/apresentacao/gerar.cjs saida.pptx
    ```

    A versão em PDF sai do próprio PowerPoint.

4. Para refazer as telas, crie a escola fictícia com `fontes/dados_demo.py` e capture as páginas. O script usa só o banco `alvorvia_demo_perf`.
