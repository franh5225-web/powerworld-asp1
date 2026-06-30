#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Gerador de relatório final ASP 1 / PowerWorld.

Função:
- lê assets/report-template.md;
- lê entrada_estudo.yaml, se existir;
- lê resultado_processamento.json;
- lê CSVs exportados pelo PowerWorld;
- usa all_barras.csv como fallback para tensão/ângulo;
- preenche apenas as linhas das tabelas, sem duplicar cabeçalhos;
- gera report/relatorio_final.md.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from utils import (
    as_list,
    get_float,
    get_text,
    get_value,
    normalize_key,
    parse_float,
    read_csv_file,
    write_json,
)


try:
    import yaml
except ImportError:
    yaml = None


def read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}

    return json.loads(path.read_text(encoding="utf-8"))


def read_yaml(path: Path) -> dict[str, Any]:
    if not path.exists() or yaml is None:
        return {}

    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


def safe(value: Any, default: str = "") -> str:
    if value is None:
        return default
    return str(value)


def fmt(value: Any, digits: int = 4) -> str:
    parsed = parse_float(value)

    if parsed is None:
        return ""

    return f"{parsed:.{digits}f}"


def md_row(values: list[Any]) -> str:
    return "| " + " | ".join(
        safe(value, "—") if safe(value, "") != "" else "—"
        for value in values
    ) + " |"


def empty_rows(num_cols: int) -> str:
    return md_row(["—"] * num_cols)


def classify_voltage(v_pu: float | None) -> str:
    if v_pu is None:
        return "indefinido"
    if v_pu < 0.95:
        return "inaceitável baixa"
    if v_pu > 1.05:
        return "inaceitável alta"
    return "adequado"


def get_bus_rows(output_dir: Path) -> list[dict[str, str]]:
    bus_rows = read_csv_file(output_dir / "resultados_barras.csv")

    if bus_rows and all(
        get_float(row, "PUVolt", "BusPUVolt", "PU Volt", "Vpu") is None
        for row in bus_rows
    ):
        all_bus_rows = read_csv_file(output_dir / "all_barras.csv")
        if all_bus_rows:
            bus_rows = all_bus_rows

    return bus_rows


def build_barras_rows(study: dict[str, Any], output_dir: Path) -> str:
    rows = []

    for bus in as_list(study.get("barras")):
        if not isinstance(bus, dict):
            continue

        # Ignora linhas vazias do template.
        if not any(bus.get(key) for key in ["numero", "nome", "tipo", "tensao_nominal_kv", "v_pu"]):
            continue

        rows.append(
            md_row(
                [
                    bus.get("numero", ""),
                    bus.get("nome", ""),
                    bus.get("tipo", ""),
                    bus.get("tensao_nominal_kv", ""),
                    bus.get("v_pu", ""),
                    bus.get("angulo_graus", ""),
                ]
            )
        )

    if rows:
        return "\n".join(rows)

    for row in get_bus_rows(output_dir):
        rows.append(
            md_row(
                [
                    get_text(row, "BusNum", "Number"),
                    get_text(row, "BusName", "Name"),
                    get_text(row, "Type"),
                    fmt(get_value(row, "NomKV", "Nom kV")),
                    fmt(get_value(row, "PUVolt", "PU Volt", "Vpu")),
                    fmt(get_value(row, "Angle", "Angle (Deg)", "Angle Deg")),
                ]
            )
        )

    return "\n".join(rows) if rows else empty_rows(6)


def build_geradores_rows(study: dict[str, Any], output_dir: Path) -> str:
    rows = []

    for gen in as_list(study.get("geradores")):
        if not isinstance(gen, dict):
            continue

        if not any(gen.get(key) for key in ["id", "barra", "pg_mw", "qg_mvar"]):
            continue

        rows.append(
            md_row(
                [
                    gen.get("id", ""),
                    gen.get("barra", ""),
                    gen.get("pg_mw", ""),
                    gen.get("qg_mvar", ""),
                    gen.get("v_setpoint_pu", ""),
                    gen.get("qmin_mvar", ""),
                    gen.get("qmax_mvar", ""),
                ]
            )
        )

    if rows:
        return "\n".join(rows)

    for row in read_csv_file(output_dir / "resultados_geradores.csv"):
        rows.append(
            md_row(
                [
                    get_text(row, "GenID", "ID"),
                    get_text(row, "BusNum", "Number of Bus"),
                    fmt(get_value(row, "GenMW", "Gen MW")),
                    fmt(get_value(row, "GenMVR", "Gen Mvar")),
                    fmt(get_value(row, "GenVoltSet", "Set Volt")),
                    "—",
                    "—",
                ]
            )
        )

    return "\n".join(rows) if rows else empty_rows(7)


def build_cargas_rows(study: dict[str, Any], output_dir: Path) -> str:
    rows = []

    for load in as_list(study.get("cargas")):
        if not isinstance(load, dict):
            continue

        if not any(load.get(key) for key in ["id", "barra", "pl_mw", "ql_mvar"]):
            continue

        model = load.get("modelo_carga", {})
        model_type = model.get("tipo", "") if isinstance(model, dict) else ""

        rows.append(
            md_row(
                [
                    load.get("id", ""),
                    load.get("barra", ""),
                    load.get("pl_mw", ""),
                    load.get("ql_mvar", ""),
                    model_type,
                    load.get("status", ""),
                ]
            )
        )

    if rows:
        return "\n".join(rows)

    for row in read_csv_file(output_dir / "resultados_cargas.csv"):
        rows.append(
            md_row(
                [
                    get_text(row, "LoadID", "ID"),
                    get_text(row, "BusNum", "Number of Bus"),
                    fmt(get_value(row, "LoadMW", "MW")),
                    fmt(get_value(row, "LoadMVR", "Mvar")),
                    "—",
                    get_text(row, "LoadStatus", "Status"),
                ]
            )
        )

    return "\n".join(rows) if rows else empty_rows(6)


def build_linhas_rows(study: dict[str, Any], output_dir: Path) -> str:
    rows = []

    for branch in as_list(study.get("ramos")):
        if not isinstance(branch, dict):
            continue

        if not any(branch.get(key) for key in ["id", "de", "para", "r_pu", "x_pu"]):
            continue

        rows.append(
            md_row(
                [
                    branch.get("id", ""),
                    branch.get("de", ""),
                    branch.get("para", ""),
                    branch.get("r_pu", ""),
                    branch.get("x_pu", ""),
                    branch.get("b_pu", ""),
                    branch.get("limite_mva", ""),
                ]
            )
        )

    if rows:
        return "\n".join(rows)

    for row in read_csv_file(output_dir / "resultados_ramos.csv"):
        from_bus = get_text(row, "BusNum", "From Number")
        to_bus = get_text(row, "BusNum:1", "To Number")
        circuit = get_text(row, "LineCircuit", "Circuit")
        line_id = f"{from_bus}-{to_bus} ckt {circuit}" if circuit else f"{from_bus}-{to_bus}"

        rows.append(
            md_row(
                [
                    line_id,
                    from_bus,
                    to_bus,
                    "—",
                    "—",
                    "—",
                    "—",
                ]
            )
        )

    return "\n".join(rows) if rows else empty_rows(7)


def build_transformadores_rows(study: dict[str, Any]) -> str:
    rows = []

    for trafo in as_list(study.get("transformadores")):
        if not isinstance(trafo, dict):
            continue

        if not any(trafo.get(key) for key in ["id", "de", "para", "r_pu", "x_pu"]):
            continue

        rows.append(
            md_row(
                [
                    trafo.get("id", ""),
                    trafo.get("de", ""),
                    trafo.get("para", ""),
                    trafo.get("r_pu", ""),
                    trafo.get("x_pu", ""),
                    trafo.get("tap", ""),
                    trafo.get("controle_automatico", ""),
                ]
            )
        )

    return "\n".join(rows) if rows else empty_rows(7)


def build_equipamentos_rows(study: dict[str, Any]) -> str:
    rows = []

    for shunt in as_list(study.get("shunts")):
        if isinstance(shunt, dict) and any(shunt.get(key) for key in ["id", "tipo", "barra", "q_mvar"]):
            rows.append(
                md_row(
                    [
                        shunt.get("id", ""),
                        shunt.get("tipo", ""),
                        shunt.get("barra", ""),
                        shunt.get("g_mw", ""),
                        shunt.get("q_mvar", ""),
                        shunt.get("status", ""),
                    ]
                )
            )

    for comp in as_list(study.get("compensadores_sincronos")):
        if isinstance(comp, dict) and any(comp.get(key) for key in ["id", "barra", "qg_mvar"]):
            rows.append(
                md_row(
                    [
                        comp.get("id", ""),
                        "compensador_sincrono",
                        comp.get("barra", ""),
                        comp.get("pg_mw", ""),
                        comp.get("qg_mvar", ""),
                        comp.get("status", ""),
                    ]
                )
            )

    for gd in as_list(study.get("geracao_distribuida")):
        if isinstance(gd, dict) and any(gd.get(key) for key in ["id", "barra", "pg_mw", "qg_mvar"]):
            rows.append(
                md_row(
                    [
                        gd.get("id", ""),
                        "geracao_distribuida",
                        gd.get("barra", ""),
                        gd.get("pg_mw", ""),
                        gd.get("qg_mvar", ""),
                        gd.get("status", ""),
                    ]
                )
            )

    return "\n".join(rows) if rows else empty_rows(6)


def build_tensoes_rows(output_dir: Path) -> str:
    rows = []

    for row in get_bus_rows(output_dir):
        v_pu = get_float(row, "PUVolt", "BusPUVolt", "PU Volt", "Vpu")
        angle = get_float(row, "Angle", "BusAngle", "Angle (Deg)", "Angle Deg")

        rows.append(
            md_row(
                [
                    get_text(row, "BusNum", "Number"),
                    fmt(v_pu),
                    fmt(angle),
                    classify_voltage(v_pu),
                ]
            )
        )

    return "\n".join(rows) if rows else empty_rows(4)


def build_ramos_result_rows(output_dir: Path) -> str:
    rows = []

    for row in read_csv_file(output_dir / "resultados_ramos.csv"):
        from_bus = get_text(row, "BusNum", "From Number")
        to_bus = get_text(row, "BusNum:1", "To Number")
        circuit = get_text(row, "LineCircuit", "Circuit")

        branch_id = f"{from_bus}-{to_bus}"
        if circuit:
            branch_id += f" ckt {circuit}"

        rows.append(
            md_row(
                [
                    branch_id,
                    from_bus,
                    to_bus,
                    fmt(get_value(row, "LineMW", "MW From")),
                    fmt(get_value(row, "LineMVR", "Mvar From")),
                    fmt(get_value(row, "LineLossMW", "MW Loss")),
                    fmt(get_value(row, "LineLossMVR", "Mvar Loss")),
                    fmt(get_value(row, "LinePercent", "% of MVA Limit From"), 2),
                ]
            )
        )

    return "\n".join(rows) if rows else empty_rows(8)


def build_tabela_comparativa_rows(report_dir: Path) -> str:
    rows = []

    for row in read_csv_file(report_dir / "tabela_resultados.csv"):
        rows.append(
            md_row(
                [
                    get_text(row, "cenario"),
                    get_text(row, "v_min_pu"),
                    get_text(row, "barra_v_min"),
                    get_text(row, "linha_mais_carregada"),
                    get_text(row, "carregamento_percent"),
                    get_text(row, "perdas_mw"),
                    get_text(row, "perdas_mvar"),
                    get_text(row, "status_operativo"),
                ]
            )
        )

    return "\n".join(rows) if rows else empty_rows(8)


def build_descricao_cenarios(study: dict[str, Any]) -> str:
    scenarios = as_list(study.get("cenarios"))

    valid_scenarios = [
        scenario for scenario in scenarios
        if isinstance(scenario, dict) and scenario.get("nome")
    ]

    if not valid_scenarios:
        return "Não foram declarados cenários adicionais além do caso base."

    lines = []

    for scenario in valid_scenarios:
        lines.append(f"### {scenario.get('nome', 'cenário_sem_nome')}")
        lines.append("")
        lines.append(safe(scenario.get("descricao", "")))
        lines.append("")

    return "\n".join(lines).strip()


def build_analysis_text(processed: dict[str, Any]) -> tuple[str, str, str]:
    summary = processed.get("summary", {})

    min_bus = summary.get("min_voltage_bus")
    most_loaded = summary.get("most_loaded_branch")

    voltage_violations = summary.get("voltage_violations_count", 0)
    overloads = summary.get("overloads_count", 0)
    alerts = summary.get("alerts_count", 0)

    analise_caso_base = []

    if min_bus:
        analise_caso_base.append(
            f"A menor tensão ocorreu na barra {min_bus.get('bus_num')}, "
            f"com valor de {fmt(min_bus.get('v_pu'))} pu."
        )

    if most_loaded:
        analise_caso_base.append(
            f"O ramo mais carregado foi {most_loaded.get('branch_id')}, "
            f"com carregamento MVA de {fmt(most_loaded.get('loading_percent'), 2)}%."
        )

    analise_caso_base.append(
        f"As perdas totais calculadas foram {fmt(summary.get('total_loss_mw'))} MW "
        f"e {fmt(summary.get('total_loss_mvar'))} MVAr."
    )

    analise_fisica = (
        "A análise física deve considerar que quedas de tensão em sistemas de transmissão "
        "estão diretamente associadas à circulação de corrente e, principalmente, ao fluxo "
        "de potência reativa em elementos predominantemente indutivos. Assim, aumento de carga, "
        "alteração do fator de potência, inserção de reatores/capacitores, atuação de tap e "
        "geração distribuída podem modificar o perfil de tensão, as perdas e o carregamento dos ramos."
    )

    if voltage_violations or overloads:
        conclusao = (
            "Com base nos critérios adotados, o cenário apresenta condição operacional inadequada, "
            "pois foram identificadas violações de tensão e/ou sobrecarga."
        )
    elif alerts:
        conclusao = (
            "Com base nos critérios adotados, não foram identificadas violações de tensão nem sobrecarga. "
            "Entretanto, há carregamento em faixa de alerta, indicando operação próxima ao limite."
        )
    else:
        conclusao = (
            "Com base nos critérios adotados, não foram identificadas violações de tensão, sobrecarga "
            "ou carregamentos em faixa de alerta nos resultados processados."
        )

    return "\n".join(analise_caso_base), analise_fisica, conclusao


def fill_template(template: str, context: dict[str, str]) -> str:
    result = template

    for key, value in context.items():
        result = result.replace("{{" + key + "}}", value)

    return result


def generate_report(run_folder: Path, template_path: Path, output_name: str) -> dict[str, Any]:
    input_dir = run_folder / "input"
    output_dir = run_folder / "output"
    report_dir = run_folder / "report"

    report_dir.mkdir(parents=True, exist_ok=True)

    study = read_yaml(input_dir / "entrada_estudo.yaml")
    processed = read_json(report_dir / "resultado_processamento.json")

    if not template_path.exists():
        raise FileNotFoundError(f"Template não encontrado: {template_path}")

    template = template_path.read_text(encoding="utf-8")

    estudo = study.get("estudo", {}) if isinstance(study.get("estudo"), dict) else {}
    caso_base = study.get("caso_base", {}) if isinstance(study.get("caso_base"), dict) else {}

    analise_caso_base, analise_fisica, conclusao_tecnica = build_analysis_text(processed)

    context = {
        "nome_estudo": safe(estudo.get("nome") or processed.get("scenario_name") or "caso_base"),
        "data_execucao": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
        "objetivo_do_estudo": safe(
            caso_base.get("objetivo")
            or estudo.get("descricao")
            or "Executar e analisar o estudo de fluxo de carga no PowerWorld."
        ),
        "descricao_caso_base": safe(
            caso_base.get("descricao")
            or "Caso base estruturado a partir dos dados fornecidos na questão."
        ),
        "tabela_barras": build_barras_rows(study, output_dir),
        "tabela_geradores": build_geradores_rows(study, output_dir),
        "tabela_cargas": build_cargas_rows(study, output_dir),
        "tabela_linhas": build_linhas_rows(study, output_dir),
        "tabela_transformadores": build_transformadores_rows(study),
        "tabela_equipamentos": build_equipamentos_rows(study),
        "tabela_tensoes_base": build_tensoes_rows(output_dir),
        "tabela_ramos_base": build_ramos_result_rows(output_dir),
        "analise_caso_base": analise_caso_base,
        "descricao_cenarios": build_descricao_cenarios(study),
        "tabela_comparativa": build_tabela_comparativa_rows(report_dir),
        "analise_fisica": analise_fisica,
        "conclusao_tecnica": conclusao_tecnica,
        "observacoes_finais": (
            "Relatório gerado automaticamente a partir dos arquivos disponíveis na pasta de execução."
        ),
    }

    final_report = fill_template(template, context)

    output_path = report_dir / output_name
    output_path.write_text(final_report, encoding="utf-8")

    result = {
        "generated": True,
        "run_folder": str(run_folder),
        "template": str(template_path),
        "output": str(output_path),
        "used_files": {
            "entrada_estudo": str(input_dir / "entrada_estudo.yaml"),
            "resultado_processamento": str(report_dir / "resultado_processamento.json"),
            "tabela_resultados": str(report_dir / "tabela_resultados.csv"),
            "resultados_barras": str(output_dir / "resultados_barras.csv"),
            "all_barras": str(output_dir / "all_barras.csv"),
            "resultados_ramos": str(output_dir / "resultados_ramos.csv"),
            "resultados_geradores": str(output_dir / "resultados_geradores.csv"),
            "resultados_cargas": str(output_dir / "resultados_cargas.csv"),
        },
    }

    write_json(report_dir / "resultado_relatorio.json", result)

    return result


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Gera relatório final em Markdown para estudo ASP 1 / PowerWorld."
    )

    parser.add_argument(
        "--run-folder",
        required=True,
        help="Pasta da execução contendo input/, output/ e report/.",
    )

    parser.add_argument(
        "--template",
        default="assets/report-template.md",
        help="Caminho do template Markdown. Padrão: assets/report-template.md.",
    )

    parser.add_argument(
        "--output-name",
        default="relatorio_final.md",
        help="Nome do relatório final. Padrão: relatorio_final.md.",
    )

    parser.add_argument(
        "--pretty",
        action="store_true",
        help="Imprime JSON formatado.",
    )

    args = parser.parse_args()

    try:
        result = generate_report(
            run_folder=Path(args.run_folder),
            template_path=Path(args.template),
            output_name=args.output_name,
        )

        print(
            json.dumps(
                result,
                ensure_ascii=False,
                indent=2 if args.pretty else None,
            )
        )

        return 0

    except Exception as exc:
        error = {
            "generated": False,
            "errors": [str(exc)],
        }

        print(json.dumps(error, ensure_ascii=False, indent=2))
        return 1


if __name__ == "__main__":
    sys.exit(main())