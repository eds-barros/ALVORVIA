// Gera a apresentação comercial. Uso, em uma pasta com pptxgenjs e jszip instalados:
//   NODE_PATH=./node_modules node <caminho>/gerar.cjs <saida.pptx>
const fs = require("node:fs");
const path = require("node:path");
const JSZip = require("jszip");
const pptxgen = require("pptxgenjs");

const [, , OUT] = process.argv;
const IMG = path.join(__dirname, "..", "imagens");
const THEME = {
  name: "ALVORVIA",
  headFontFace: "Cambria",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "1C2422", lt1: "FFFFFF", dk2: "17352C", lt2: "E9F0ED",
    accent1: "1F5B4A", accent2: "8DB8A6", accent3: "D9A32B", accent4: "B4552D", accent5: "4D5754", accent6: "C9D9D2",
    hlink: "1F5B4A", folHlink: "4D5754",
  },
};
const pres = new pptxgen();
const C = pres.SchemeColor;
pres.layout = "LAYOUT_WIDE";
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "ALVORVIA: apresentação para escolas";
pres.author = "ALVORVIA";
pres.lang = "pt-BR";

const footer = (color) => [
  { text: { text: "ALVORVIA", options: { x: 0.6, y: 6.98, w: 3, h: 0.3, margin: 0, fontSize: 11, color, isTextBox: true } } },
];
const number = (color) => ({ x: 12.1, y: 6.98, w: 0.63, h: 0.3, align: "right", fontSize: 11, color });
const field = (name, type, x, y, w, h, options) => ({
  placeholder: { options: { name, type, x, y, w, h, margin: 0, ...options }, text: "" },
});

pres.defineSlideMaster({
  title: "Capa",
  background: { color: C.accent1 },
  objects: [
    field("title", "title", 0.6, 2.35, 5.3, 1.9, { fontSize: 44, bold: true, color: C.background1, align: "left", valign: "top" }),
    field("body", "body", 0.6, 4.45, 5.0, 1.2, { fontSize: 20, color: C.background1, align: "left", valign: "top" }),
  ],
});
pres.defineSlideMaster({
  title: "Titulo",
  background: { color: C.background1 },
  objects: [...footer(C.accent5), field("title", "title", 0.6, 0.45, 12.1, 0.8, { fontSize: 36, bold: true, color: C.accent1, align: "left", valign: "top" })],
  slideNumber: number(C.accent5),
});
pres.defineSlideMaster({
  title: "Titulo e texto",
  background: { color: C.background1 },
  objects: [
    ...footer(C.accent5),
    field("title", "title", 0.6, 0.45, 12.1, 0.8, { fontSize: 36, bold: true, color: C.accent1, align: "left", valign: "top" }),
    field("body", "body", 0.6, 1.75, 4.1, 4.8, { fontSize: 18, color: C.text1, align: "left", valign: "top", paraSpaceAfter: 14 }),
  ],
  slideNumber: number(C.accent5),
});
pres.defineSlideMaster({
  title: "Fechamento",
  background: { color: C.accent1 },
  objects: [...footer(C.background1), field("title", "title", 0.6, 0.45, 12.1, 0.8, { fontSize: 36, bold: true, color: C.background1, align: "left", valign: "top" })],
  slideNumber: number(C.background1),
});

const add = (masterName, sectionTitle, title, notes) => {
  const slide = pres.addSlide({ masterName, sectionTitle });
  slide.addText(title, { placeholder: "title" });
  slide.addNotes(notes);
  return slide;
};
const text = (slide, value, x, y, w, h, options = {}) =>
  slide.addText(value, { x, y, w, h, margin: 0, isTextBox: true, fontSize: 16, color: C.text1, valign: "top", align: "left", ...options });
// Tela sobre fundo claro: a sombra separa a imagem do slide.
const screen = (slide, file, alt, x, y, w, ratio) =>
  slide.addImage({
    path: path.join(IMG, file), x, y, w, h: w / ratio, altText: alt, objectName: alt,
    shadow: { type: "outer", color: "1C2422", opacity: 0.28, blur: 10, offset: 3, angle: 90 },
  });
const points = (slide, items) =>
  slide.addText(
    items.flatMap(([head, body], i) => [
      { text: head, options: { bold: true, breakLine: true, paraSpaceAfter: 2 } },
      { text: body, options: { color: C.accent5, fontSize: 16, breakLine: i < items.length - 1 } },
    ]),
    { placeholder: "body" },
  );
const WHOLE = 1180 / 760;
const PHONE = 390 / 800;

pres.addSection({ title: "Abertura" });
let s = add("Capa", "Abertura", "A escola inteira em um só sistema",
  "Apresente-se e diga o objetivo: mostrar como o ALVORVIA liga secretaria, sala de aula, financeiro e família. As telas usam uma escola fictícia, o Colégio Horizonte.");
s.addText("Secretaria, sala de aula, financeiro e família trabalham com a mesma informação.", { placeholder: "body" });
text(s, "ALVORVIA", 0.6, 0.6, 4, 0.5, { fontSize: 22, bold: true, color: C.background1, fontFace: "Cambria" });
screen(s, "dir-inicio.jpg", "Tela de início da Direção", 6.2, 1.65, 6.53, WHOLE);

s = add("Titulo", "Abertura", "Uma matrícula atualiza todas as áreas",
  "Este é o ponto central. Hoje, muitas escolas digitam o mesmo aluno na secretaria, no diário e no financeiro. Pergunte como é na escola do cliente. No ALVORVIA, a efetivação da matrícula coloca o aluno no diário, gera as parcelas e mostra o aluno no portal da família.");
s.addShape(pres.ShapeType.roundRect, { x: 0.6, y: 2.45, w: 3.5, h: 2.7, rectRadius: 0.12, fill: { color: C.accent1 }, objectName: "Matrícula" });
text(s, "Matrícula efetivada", 0.9, 2.8, 2.9, 0.9, { fontSize: 24, bold: true, color: C.background1, fontFace: "Cambria" });
text(s, "Documentos conferidos, contrato assinado e vaga garantida", 0.9, 3.75, 2.9, 1.1, { color: C.background1 });
[["Sala de aula", "O aluno entra na chamada e nas notas da turma"],
 ["Financeiro", "As parcelas são geradas pelo plano da série"],
 ["Portal da família", "Notas, faltas, provas e pagamentos ficam visíveis"]].forEach(([head, body], i) => {
  const y = 1.75 + i * 1.5;
  s.addShape(pres.ShapeType.line, { x: 4.1, y: i === 0 ? y + 0.6 : 3.8, w: 1.6, h: i === 1 ? 0 : i === 0 ? 3.8 - y - 0.6 : y + 0.6 - 3.8, flipV: i === 0,
    line: { color: C.accent2, width: 2.25, endArrowType: "triangle" }, objectName: `Seta para ${head}` });
  s.addShape(pres.ShapeType.roundRect, { x: 5.8, y, w: 6.9, h: 1.2, rectRadius: 0.1, fill: { color: C.background2 }, objectName: head });
  text(s, head, 6.1, y + 0.17, 6.3, 0.4, { fontSize: 20, bold: true, color: C.accent1 });
  text(s, body, 6.1, y + 0.62, 6.3, 0.4);
});

pres.addSection({ title: "Como funciona" });
s = add("Titulo e texto", "Como funciona", "A Direção começa o dia sabendo o que fazer",
  "Mostre a lista 'O que precisa da sua atenção'. Cada item leva à tela em que o problema é resolvido. As pendências mudam conforme o perfil de quem entra.");
points(s, [["Pendências em ordem de urgência", "Faltas, matrículas, descontos e atrasos"], ["Um atalho em cada item", "A Direção abre e resolve"], ["Várias unidades", "Cada pessoa vê só as suas"]]);
screen(s, "dir-inicio.jpg", "Início da Direção, com pendências e próximos eventos", 5.2, 1.65, 7.5, WHOLE);

s = add("Titulo", "Como funciona", "A família pede a rematrícula pelo celular",
  "A família escolhe a turma e o plano de pagamento e envia documentos. A Secretaria acompanha quem não iniciou, quem pediu e quem foi efetivado. A matrícula só vale depois da conferência da Secretaria.");
screen(s, "p-remat.jpg", "Pedido de rematrícula no celular", 0.75, 1.65, 2.45, PHONE);
screen(s, "remat-det.jpg", "Campanha de rematrícula acompanhada pela Secretaria", 3.95, 1.65, 5.1, 940 / 583);
text(s, "A Secretaria acompanha a campanha e efetiva cada pedido", 3.95, 5.1, 5.1, 0.7, { color: C.accent5 });
text(s, [["Vaga", "controlada por turma"], ["Documentos", "exigidos pela escola"], ["Contrato", "com o texto da escola"], ["Plano", "escolhido pela família"]].flatMap(([a, b], i) => [
  { text: a, options: { bold: true, fontSize: 20, color: C.accent1, breakLine: true } },
  { text: b, options: { fontSize: 16, breakLine: i < 3, paraSpaceAfter: 14 } },
]), 9.65, 1.65, 3.05, 4.6);

s = add("Titulo", "Como funciona", "O professor faz a chamada em poucos toques",
  "Todos começam presentes; o professor toca só em quem faltou. As notas usam a regra de cada série: nota, conceito ou parecer. O sistema avisa o que falta antes de fechar a etapa. A chamada precisa de internet.");
screen(s, "prof-aula-cel.jpg", "Chamada no celular", 0.75, 1.65, 2.45, PHONE);
screen(s, "prof-notas.jpg", "Lançamento de notas da etapa", 3.95, 1.65, 5.1, 940 / 683);
text(s, "A média segue a regra definida pela escola", 3.95, 5.65, 5.1, 0.5, { color: C.accent5 });
text(s, [["Chamada", "no celular ou no computador"], ["Alertas", "quando as faltas se aproximam do limite"], ["Provas", "publicadas para as famílias"], ["Boletim e histórico", "gerados em PDF"]].flatMap(([a, b], i) => [
  { text: a, options: { bold: true, fontSize: 20, color: C.accent1, breakLine: true } },
  { text: b, options: { fontSize: 16, breakLine: i < 3, paraSpaceAfter: 14 } },
]), 9.65, 1.65, 3.05, 4.8);

s = add("Titulo e texto", "Como funciona", "O Financeiro vê quem deve e há quanto tempo",
  "Os valores da tela são fictícios. Destaque as faixas de atraso e o lembrete com um toque. PIX e boleto com baixa automática dependem da homologação do gateway e da conta da escola.");
points(s, [["Parcelas geradas na matrícula", "E ajustadas quando o aluno sai ou volta"], ["Descontos com aprovação", "Acima do limite, a Direção decide"], ["Lembretes no horário certo", "A escola define os dias e os textos"]]);
screen(s, "fin-inad.jpg", "Inadimplência por responsável e tempo de atraso", 5.2, 1.65, 7.3, 940 / 643);

s = add("Titulo", "Como funciona", "A família acompanha tudo em um só lugar",
  "O portal abre no navegador e pode ser colocado na tela de início do celular. Tem modo claro e escuro. O responsável com mais de um filho troca de aluno no alto da tela.");
[["p-inicio.jpg", "Resumo do aluno"], ["p-acad.jpg", "Provas e notas"], ["p-fin.jpg", "Parcelas"], ["p-avisos.jpg", "Avisos da escola"]].forEach(([file, label], i) => {
  const x = 0.95 + i * 3.02;
  screen(s, file, label, x, 1.5, 2.35, PHONE);
  text(s, label, x, 6.42, 2.35, 0.35, { align: "center", bold: true, color: C.accent1 });
});

pres.addSection({ title: "Confiança e próximos passos" });
s = add("Titulo", "Confiança e próximos passos", "Os dados dos alunos são tratados com cuidado",
  "O sistema oferece recursos para a escola atender à LGPD. A conformidade depende também dos processos e contratos da escola, e a avaliação jurídica está em andamento. Não prometa conformidade automática.");
[["Cada escola separada", "Área própria no banco de dados para cada instituição"],
 ["Acesso por perfil", "Cada pessoa vê só o que precisa, por unidade"],
 ["Duas etapas", "Código do celular para quem lida com dados sensíveis"],
 ["Saúde cifrada", "Cada consulta à ficha de saúde fica registrada"],
 ["Auditoria", "Quem fez o quê e quando, sem possibilidade de alterar"],
 ["Pedidos de privacidade", "Fila com prazo para cópia, correção e eliminação"]].forEach(([head, body], i) => {
  const x = 0.6 + (i % 3) * 4.12, y = 1.75 + Math.floor(i / 3) * 2.45;
  s.addShape(pres.ShapeType.roundRect, { x, y, w: 3.85, h: 2.15, rectRadius: 0.1, fill: { color: C.background2 }, objectName: head });
  text(s, head, x + 0.3, y + 0.3, 3.25, 0.45, { fontSize: 20, bold: true, color: C.accent1 });
  text(s, body, x + 0.3, y + 0.85, 3.25, 1.0);
});

s = add("Titulo", "Confiança e próximos passos", "O que já funciona e o que vem antes do uso real",
  "Seja direto neste slide. As funções estão prontas e testadas em desenvolvimento. O uso real depende dos itens da direita. Não assuma datas sem confirmar com a equipe.");
const column = (x, head, items, fill, headColor, color) => {
  s.addShape(pres.ShapeType.roundRect, { x, y: 1.75, w: 5.9, h: 4.75, rectRadius: 0.1, fill: { color: fill }, objectName: head });
  text(s, head, x + 0.35, 2.05, 5.2, 0.5, { fontSize: 22, bold: true, color: headColor });
  text(s, items.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < items.length - 1, paraSpaceAfter: 9 } })), x + 0.35, 2.75, 5.2, 3.5, { fontSize: 18, color });
};
column(0.6, "Pronto e testado em desenvolvimento", ["Cadastro, matrícula e rematrícula", "Diário, notas, boletim e histórico", "Parcelas, descontos e inadimplência", "Comunicados e portal da família", "Relatórios em Excel e PDF", "Importação de dados por planilha"], C.accent1, C.background1, C.background1);
column(6.83, "Antes de começar com alunos reais", ["Ambiente de produção", "Homologação de PIX e boleto", "Provedor de assinatura eletrônica; até lá, contrato em papel", "Teste de segurança externo", "Validação jurídica"], C.background2, C.accent1, C.text1);

s = add("Fechamento", "Confiança e próximos passos", "Como começar",
  "Feche com um convite: marcar uma demonstração com as regras de uma série da escola. O prazo da implantação só é definido depois do levantamento.");
[["Levantamento", "Unidades, séries, avaliação e planos"], ["Preparação", "Estrutura e regras no sistema"], ["Importação", "Alunos e saldos, com conferência"], ["Treinamento", "Por perfil, com manuais"], ["Uso acompanhado", "Uma unidade ou um módulo primeiro"]].forEach(([head, body], i) => {
  const x = 0.6 + i * 2.46;
  s.addShape(pres.ShapeType.ellipse, { x, y: 1.95, w: 0.75, h: 0.75, fill: { color: C.background1 }, objectName: `Passo ${i + 1}` });
  text(s, String(i + 1), x, 1.95, 0.75, 0.75, { fontSize: 22, bold: true, color: C.accent1, align: "center", valign: "middle" });
  text(s, head, x, 2.95, 2.25, 0.45, { fontSize: 19, bold: true, color: C.background1 });
  text(s, body, x, 3.45, 2.15, 1.0, { color: C.background1 });
});
s.addShape(pres.ShapeType.roundRect, { x: 0.6, y: 4.95, w: 12.1, h: 1.45, rectRadius: 0.1, fill: { color: C.background1 }, objectName: "Convite" });
text(s, "Próximo passo: uma demonstração com as regras da sua escola", 0.95, 5.2, 11.4, 0.5, { fontSize: 24, bold: true, color: C.accent1, fontFace: "Cambria" });
text(s, "Traga uma série, a regra de avaliação e um plano de pagamento. Montamos o exemplo com você.", 0.95, 5.77, 11.4, 0.4, { fontSize: 16 });

// O pptxgenjs não grava as cores do tema: troca as do Office pelas do ALVORVIA dentro do arquivo.
async function applyColors(file) {
  const zip = await JSZip.loadAsync(fs.readFileSync(file));
  for (const name of Object.keys(zip.files)) if (zip.files[name].dir) delete zip.files[name];
  for (const name of Object.keys(zip.files).filter((n) => /^ppt\/theme\/theme\d+\.xml$/.test(n))) {
    let xml = await zip.file(name).async("string");
    for (const [slot, hex] of Object.entries(THEME.colors)) {
      xml = xml.replace(new RegExp(`<a:${slot}>.*?</a:${slot}>`, "s"), `<a:${slot}><a:srgbClr val="${hex}"/></a:${slot}>`);
    }
    zip.file(name, xml, { createFolders: false });
  }
  fs.writeFileSync(file, await zip.generateAsync({ type: "nodebuffer", compression: "DEFLATE" }));
}

pres
  .writeFile({ fileName: OUT })
  .then(() => applyColors(OUT))
  .catch((error) => {
    console.error(error);
    process.exit(1);
  });
