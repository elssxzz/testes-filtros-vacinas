import json
from pathlib import Path
import ijson
import pandas as pd

pasta = Path(__file__).resolve().parent

pasta_saida = pasta / "resultados"

tamanho_bloco = 50000

colunas = [
    "tp_sexo_paciente",
    "co_vacina_grupo_atendimento",
    "co_estrategia_vacinacao",
    "sg_uf_estabelecimento",
    "dt_vacina",
    "co_paciente"
]

if not pasta.is_dir():
    raise SystemExit(f"Diretório não encontrado: {pasta}")

pasta_saida.mkdir(parents=True, exist_ok=True)
arq_final = pasta_saida / "consolidado_febre_amarela.csv"
arq_json = pasta_saida / "resumo_processamento.json"
arq_final.unlink(missing_ok=True)

arquivos_resumo = []


def formatar_tamanho(num_bytes):
    for unidade in ["B", "KB", "MB", "GB", "TB"]:
        if num_bytes < 1024 or unidade == "TB":
            return f"{num_bytes:.2f} {unidade}" if unidade != "B" else f"{num_bytes} B"
        num_bytes /= 1024


def processar_bloco(registros):
    dados = pd.DataFrame(registros)
    dados_fa = dados[dados["sg_imunobiologico"].str.contains("VFA", case=False, na=False)]
    dados_fa = dados_fa.reindex(columns=colunas)

    if len(dados_fa) > 0:
        ja_existe = arq_final.exists()
        dados_fa.to_csv(arq_final, index=False, mode="a", header=not ja_existe)

    return len(dados), len(dados_fa)


for arquivo in sorted(pasta.glob("*.json")):
    brutos = 0
    filtrados = 0
    bloco = []

    with open(arquivo, "rb") as f:
        for registro in ijson.items(f, "item"):
            bloco.append(registro)
            if len(bloco) >= tamanho_bloco:
                t, fa = processar_bloco(bloco)
                brutos += t
                filtrados += fa
                bloco = []

    if bloco:
        t, fa = processar_bloco(bloco)
        brutos += t
        filtrados += fa

    tamanho_arquivo = arquivo.stat().st_size

    arquivos_resumo.append({
        "arquivo": arquivo.name,
        "dados_brutos": brutos,
        "dados_filtrados": filtrados,
        "tamanho_original": formatar_tamanho(tamanho_arquivo),
        "tamanho_original_bytes": tamanho_arquivo,
        "descricao": f"{arquivo.stem}: de {brutos} dados brutos para {filtrados} dados filtrados",
    })

total_brutos = sum(a["dados_brutos"] for a in arquivos_resumo)
total_filtrados = sum(a["dados_filtrados"] for a in arquivos_resumo)
total_original = sum(a["tamanho_original_bytes"] for a in arquivos_resumo)
tamanho_consolidado = arq_final.stat().st_size if arq_final.exists() else 0

resumo = {
    "arquivos": arquivos_resumo,
    "total": {
        "dados_brutos": total_brutos,
        "dados_filtrados": total_filtrados,
        "tamanho_original": formatar_tamanho(total_original),
        "tamanho_original_bytes": total_original,
        "tamanho_consolidado": formatar_tamanho(tamanho_consolidado),
        "tamanho_consolidado_bytes": tamanho_consolidado,
        "descricao": (
            f"de {total_brutos} dados brutos para {total_filtrados} dados filtrados; "
            f"de {formatar_tamanho(total_original)} para {formatar_tamanho(tamanho_consolidado)}"
        ),
    },
    "arquivo_consolidado": arq_final.name,
}

with open(arq_json, "w", encoding="utf-8") as f:
    json.dump(resumo, f, ensure_ascii=False, indent=2)
