"""Sonda: o que a CVM entrega quando um fato relevante ou comunicado não é um PDF.

Baixa uma amostra dos documentos do IPE das companhias do piloto e, para os que
não começam com a assinatura de PDF, registra o tipo de arquivo, o cabeçalho da
resposta e o início do conteúdo. Serve para decidir como o coletor deve tratá-los.
"""

from __future__ import annotations

import csv
import io
import sys
import time
import urllib.request
import zipfile
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "discovery"))
from data_discovery import BASE_CVM, USER_AGENT, baixar  # noqa: E402

ANO = 2025
MAXIMO_DE_DOWNLOADS = 450
MAXIMO_DE_AMOSTRAS = 45
CATEGORIAS = ("Fato Relevante", "Comunicado ao Mercado")
SAIDA = Path("docs/documentos/sonda_nao_pdf.md")
csv.field_size_limit(10**9)


def classificar(corpo: bytes) -> str:
    inicio = corpo[:8]
    if inicio.startswith(b"%PDF"):
        return "PDF"
    if b"%PDF" in corpo[:2048]:
        return f"PDF com {corpo.find(b'%PDF')} bytes antes da assinatura"
    if inicio.startswith(b"PK\x03\x04"):
        try:
            with zipfile.ZipFile(io.BytesIO(corpo)) as pacote:
                nomes = [m.filename for m in pacote.infolist()]
            if any(n.startswith("word/") for n in nomes):
                return "DOCX (Word)"
            if any(n.startswith("xl/") for n in nomes):
                return "XLSX (Excel)"
            if any(n.startswith("ppt/") for n in nomes):
                return "PPTX (PowerPoint)"
            extensoes = sorted({Path(n).suffix.lower() or "(sem extensão)" for n in nomes})
            return f"ZIP com {len(nomes)} arquivos: {', '.join(extensoes)}"
        except zipfile.BadZipFile:
            return "ZIP ilegível"
    if inicio.startswith(b"\xd0\xcf\x11\xe0"):
        return "Office antigo (DOC, XLS ou PPT)"
    if inicio.startswith(b"{\\rtf"):
        return "RTF"
    if inicio.startswith(b"Rar!"):
        return "RAR"
    if inicio[:3] in (b"\xff\xd8\xff",) or inicio.startswith(b"\x89PNG") or inicio.startswith(b"GIF8"):
        return "Imagem"
    cabeca = corpo[:400].lstrip(b"\xef\xbb\xbf \r\n\t").lower()
    if cabeca.startswith(b"<!doctype html") or cabeca.startswith(b"<html") or b"<html" in cabeca:
        return "Página HTML"
    if cabeca.startswith(b"<?xml") or cabeca.startswith(b"<"):
        return "XML ou marcação"
    return "Outro"


def obter(url: str) -> dict:
    inicio = time.monotonic()
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=120) as resp:
            corpo = resp.read()
            return {
                "tipo": resp.headers.get("Content-Type"), "disposicao": resp.headers.get("Content-Disposition"),
                "corpo": corpo, "segundos": round(time.monotonic() - inicio, 1), "url_final": resp.geturl(),
            }
    except Exception as erro:  # noqa: BLE001
        return {"erro": f"{type(erro).__name__}: {erro}"}


def main() -> int:
    with open("docs/documentos/piloto.csv", encoding="utf-8", newline="") as arquivo:
        piloto = {l["cnpj"]: l["denominacao"] for l in csv.DictReader(arquivo, delimiter=";")}

    destino = Path("data/raw/documentos") / f"ipe_cia_aberta_{ANO}.zip"
    baixar(f"{BASE_CVM}/DOC/IPE/DADOS/ipe_cia_aberta_{ANO}.zip", destino)
    with zipfile.ZipFile(destino) as pacote:
        membro = pacote.infolist()[0].filename
        linhas = list(csv.DictReader(io.TextIOWrapper(pacote.open(membro), encoding="latin-1", newline=""), delimiter=";"))

    def cnpj(linha: dict) -> str:
        return "".join(c for c in (linha.get("CNPJ_Companhia") or "") if c.isdigit())

    candidatos = [
        l for l in linhas
        if cnpj(l) in piloto and (l.get("Categoria") or "").strip() in CATEGORIAS and (l.get("Link_Download") or "").strip()
    ]
    # Intercala as companhias para a amostra não ficar concentrada em uma só.
    por_cia: dict[str, list] = {}
    for l in candidatos:
        por_cia.setdefault(cnpj(l), []).append(l)
    intercalados = []
    while any(por_cia.values()):
        for fila in por_cia.values():
            if fila:
                intercalados.append(fila.pop(0))

    tipos: Counter = Counter()
    por_especie: Counter = Counter()
    amostras: list[dict] = []
    baixados = 0
    for l in intercalados[:MAXIMO_DE_DOWNLOADS]:
        r = obter(l["Link_Download"].strip())
        baixados += 1
        time.sleep(1)
        if "erro" in r:
            tipos[f"Falha no download: {r['erro'][:60]}"] += 1
            continue
        tipo = classificar(r["corpo"])
        tipos[tipo] += 1
        if tipo != "PDF":
            por_especie[(l.get("Categoria") or "").strip(), (l.get("Tipo") or "").strip(), (l.get("Especie") or "").strip()] += 1
            if len(amostras) < MAXIMO_DE_AMOSTRAS:
                amostras.append({"linha": l, "classe": tipo, **r})

    saida = [
        "# Sonda dos documentos do IPE que não são PDF", "",
        f"Ano {ANO}; {len(candidatos)} fatos relevantes e comunicados das companhias do piloto no índice; "
        f"{baixados} baixados nesta sonda.", "",
        "## O que foi entregue", "", "| Tipo de arquivo | Documentos |", "|---|---|",
    ]
    saida += [f"| {tipo} | {total} |" for tipo, total in tipos.most_common()]
    saida += ["", "## Não-PDF por categoria, tipo e espécie do índice", "", "| Categoria | Tipo | Espécie | Documentos |", "|---|---|---|---|"]
    saida += [f"| {c} | {t} | {e} | {n} |" for (c, t, e), n in por_especie.most_common()]
    saida += ["", "## Amostras", ""]
    for a in amostras:
        l = a["linha"]
        corpo = a["corpo"]
        saida += [
            f"- **{piloto[cnpj(l)]}** — {(l.get('Assunto') or '')[:90]}",
            f"  - Classificação: {a['classe']}; {len(corpo)} bytes",
            f"  - Cabeçalhos: tipo `{a.get('tipo')}`, disposição `{a.get('disposicao')}`",
            f"  - Início: `{corpo[:160]!r}`",
            f"  - Índice: " + "; ".join(f"{k}={str(v)[:50]}" for k, v in l.items() if k not in ("Link_Download", "Assunto", "Nome_Companhia")),
            f"  - Link: `{l['Link_Download'].strip()[:170]}`",
        ]
    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    SAIDA.write_text("\n".join(saida) + "\n", encoding="utf-8")
    print("\n".join(saida[:40]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
