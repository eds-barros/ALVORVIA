"""Gera os PDFs da documentação e dos manuais a partir dos arquivos Markdown desta pasta.

Precisa do pacote ``markdown`` e do Google Chrome:

    python material-cliente/fontes/gerar_pdfs.py [parte-do-nome]
"""

from __future__ import annotations

import html
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import markdown

HERE = Path(__file__).resolve().parent
OUT = HERE.parent
CHROME = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
EDITION = "Edição de dezembro de 2026 · Telas com dados fictícios"
PHONE = re.compile(r"/(p-|prof-aula-cel)")
WHOLE = re.compile(r"/(inicio|dir-inicio|prof-hoje)\.")  # tela inteira, com o menu


def figure(match: re.Match[str]) -> str:
    alt, src = match["alt"], match["src"]
    if not (HERE / src).exists():
        raise FileNotFoundError(src)
    kind = ' class="cel"' if PHONE.search(src) else ' class="inteira"' if WHOLE.search(src) else ""
    return f'<figure{kind}><img alt="{alt}" src="{(HERE / src).as_uri()}"><figcaption>{alt}</figcaption></figure>'


def page(source: Path) -> str:
    text = source.read_text(encoding="utf-8")
    title, _, rest = text.partition("\n")
    title = title.removeprefix("# ").strip()
    subtitle, _, body = rest.strip().partition("\n")
    engine = markdown.Markdown(
        extensions=["tables", "toc", "md_in_html"], extension_configs={"toc": {"toc_depth": "2"}}
    )
    body = body.replace('<div class="celulares">', '<div class="celulares" markdown="1">')
    content = engine.convert(body)
    content = re.sub(r'(?:<p>)?<img alt="(?P<alt>[^"]*)" src="(?P<src>[^"]*)" ?/?>(?:</p>)?', figure, content)
    items = "".join(
        f'<li><a href="#{t["id"]}">{html.escape(html.unescape(t["name"]))}</a></li>'
        for t in engine.toc_tokens  # type: ignore[attr-defined]
    )
    return f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><title>{title} | ALVORVIA</title>
<link rel="stylesheet" href="{(HERE / "estilo.css").as_uri()}"></head><body>
<section class="capa"><div class="marca">ALVORVIA</div><h1>{title}</h1><p>{subtitle}</p>
<div class="rodape">{EDITION}</div></section>
<nav class="sumario"><h2>Neste documento</h2><ol>{items}</ol></nav><main>{content}</main></body></html>"""


def build(source: Path, target: Path) -> str:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        temp = Path(folder) / "pagina.html"
        temp.write_text(page(source), encoding="utf-8")
        target.parent.mkdir(exist_ok=True)
        subprocess.run(  # noqa: S603
            [CHROME, "--headless=new", "--disable-gpu", f"--user-data-dir={folder}/perfil", "--no-pdf-header-footer",
             "--generate-pdf-document-outline", f"--print-to-pdf={target}", temp.as_uri()],
            check=True, capture_output=True, timeout=120,
        )  # fmt: skip
    return f"{target.relative_to(OUT)} ({target.stat().st_size // 1024} KB)"


def main() -> None:
    wanted = sys.argv[1] if len(sys.argv) > 1 else ""
    jobs = [(HERE / "documentacao.md", OUT / "2-documentacao" / "documentacao-da-aplicacao.pdf")]
    jobs += [(f, OUT / "3-manuais" / f"{f.stem}.pdf") for f in sorted((HERE / "manuais").glob("*.md"))]
    jobs.append((HERE / "treinamento.md", OUT / "4-treinamento" / "plano-de-treinamento.pdf"))
    jobs = [job for job in jobs if wanted in job[0].stem]
    with ThreadPoolExecutor(max_workers=3) as pool:
        for line in pool.map(lambda job: build(*job), jobs):
            print(line)  # noqa: T201


if __name__ == "__main__":
    main()
