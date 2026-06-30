#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Processador de resultados PowerWorld / ASP 1.

Função:
- lê CSVs exportados pelo PowerWorld;
- aceita arquivos em utf-8, cp1252 e latin1;
- ignora a primeira linha de tipo do objeto, quando existir;
- usa all_barras.csv como fallback para tensão/ângulo;
- identifica tensões mínimas/máximas;
- identifica linha mais carregada;
- classifica carregamento:
    adequado: < 90%
    alerta: >= 90% e <= 100%
    sobrecarga: > 100%
- soma perdas ativas e reativas;
- gera tabela_resultados.csv;
- gera resumo_tecnico.md;
- gera resultado_processamento.json.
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
    get_float,
    get_text,
    get_value,
    normalize_key,
    parse_float,
    read_csv_file,
    write_json,
)


def write_csv_file(path: Path, rows: list[dict[str, Any]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def classify_voltage(v_pu: float | None) -> str:
    if v_pu is None:
        return "indefinido"
    if v_pu < 0.95:
        return "inaceitavel_baixa"
    if v_pu > 1.05:
        return "inaceitavel_alta"
    return "adequado"


def classify_loading(percent: float | None) -> str:
    if percent is None:
        return "indefinido"
    if percent > 100:
        return "sobrecarga"
    if percent >= 90:
        return "alerta"
    return "adequado"


def analyze_buses(rows: list[dict[str, str]]) -> dict[str, Any]:
    buses = []

    for row in rows:
        bus_num = get_text(row, "BusNum", "Number", "Numero", "Num")
        bus_name = get_text(row, "BusName", "Name", "Nome")

        v_pu = get_float(
            row,
            "PUVolt",
            "BusPUVolt",
            "PU Volt",
            "Vpu",
            "V pu",
            "Voltage",
            "Voltage pu",
            "Volt pu",
            "Per Unit Voltage",
            "Per Unit Voltage Magnitude",
            "E",
        )

        angle = get_float(
            row,
            "Angle",
            "BusAngle",
            "Angle (Deg)",
            "Angle Deg",
            "Voltage Angle",
            "AngleDegrees",
            "Angulo",
            "AnguloGraus",
            "FE",
        )

        buses.append(
            {
                "bus_num": bus_num,
                "bus_name": bus_name,
                "v_pu": v_pu,
                "angle_deg": angle,
                "status_tensao": classify_voltage(v_pu),
            }
        )

    valid_voltages = [bus for bus in buses if bus["v_pu"] is not None]

    min_bus = min(valid_voltages, key=lambda bus: bus["v_pu"], default=None)
    max_bus = max(valid_voltages, key=lambda bus: bus["v_pu"], default=None)

    voltage_violations = [
        bus
        for bus in buses
        if bus["status_tensao"] in {"inaceitavel_baixa", "inaceitavel_alta"}
    ]

    return {
        "buses": buses,
        "min_voltage_bus": min_bus,
        "max_voltage_bus": max_bus,
        "voltage_violations": voltage_violations,
    }


def analyze_branches(rows: list[dict[str, str]]) -> dict[str, Any]:
    branches = []

    for row in rows:
        from_bus = get_text(row, "BusNum", "FromBus", "From Number", "De")
        to_bus = get_text(row, "BusNum:1", "ToBus", "To Number", "Para")
        circuit = get_text(row, "LineCircuit", "Circuit", "Circuito")

        p_from = get_float(row, "LineMW", "BranchMW", "MW From", "MWFrom", "PFrom")
        q_from = get_float(row, "LineMVR", "BranchMvar", "Mvar From", "MVRFrom", "QFrom")
        p_to = get_float(row, "LineMW:1", "MW To", "MWTo", "PTo")
        q_to = get_float(row, "LineMVR:1", "Mvar To", "MVRTo", "QTo")

        loss_mw = get_float(row, "LineLossMW", "BranchLossMW", "MW Loss", "LossMW", "DP")
        loss_mvar = get_float(row, "LineLossMVR", "BranchLossMvar", "Mvar Loss", "LossMvar", "DQ")

        loading = get_float(
            row,
            "LinePercent",
            "BranchLoadingPercent",
            "% of MVA Limit From",
            "Percent of MVA Limit From",
            "PercentLoading",
            "LoadingPercent",
            "Carregamento",
        )

        branch_id = f"{from_bus}-{to_bus}"
        if circuit:
            branch_id += f" ckt {circuit}"

        branches.append(
            {
                "branch_id": branch_id,
                "from_bus": from_bus,
                "to_bus": to_bus,
                "circuit": circuit,
                "p_from_mw": p_from,
                "q_from_mvar": q_from,
                "p_to_mw": p_to,
                "q_to_mvar": q_to,
                "loss_mw": loss_mw,
                "loss_mvar": loss_mvar,
                "loading_percent": loading,
                "status_carregamento": classify_loading(loading),
            }
        )

    valid_loading = [
        branch for branch in branches if branch["loading_percent"] is not None
    ]

    most_loaded = max(
        valid_loading,
        key=lambda branch: branch["loading_percent"],
        default=None,
    )

    overloads = [
        branch for branch in branches if branch["status_carregamento"] == "sobrecarga"
    ]

    alerts = [
        branch for branch in branches if branch["status_carregamento"] == "alerta"
    ]

    total_loss_mw = sum(
        branch["loss_mw"] for branch in branches if branch["loss_mw"] is not None
    )

    total_loss_mvar = sum(
        branch["loss_mvar"] for branch in branches if branch["loss_mvar"] is not None
    )

    return {
        "branches": branches,
        "most_loaded_branch": most_loaded,
        "overloads": overloads,
        "alerts": alerts,
        "total_loss_mw": total_loss_mw,
        "total_loss_mvar": total_loss_mvar,
    }


def analyze_generators(rows: list[dict[str, str]]) -> dict[str, Any]:
    generators = []

    for row in rows:
        generators.append(
            {
                "bus_num": get_text(row, "BusNum", "Number of Bus"),
                "gen_id": get_text(row, "GenID", "ID"),
                "status": get_text(row, "GenStatus", "Status"),
                "pg_mw": get_float(row, "GenMW", "Gen MW", "PG", "P_G"),
                "qg_mvar": get_float(row, "GenMVR", "Gen Mvar", "QG", "Q_G"),
                "v_setpoint_pu": get_float(row, "GenVoltSet", "Set Volt", "VSetpoint"),
            }
        )

    total_pg = sum(
        generator["pg_mw"]
        for generator in generators
        if generator["pg_mw"] is not None
    )

    total_qg = sum(
        generator["qg_mvar"]
        for generator in generators
        if generator["qg_mvar"] is not None
    )

    return {
        "generators": generators,
        "total_pg_mw": total_pg,
        "total_qg_mvar": total_qg,
    }


def analyze_loads(rows: list[dict[str, str]]) -> dict[str, Any]:
    loads = []

    for row in rows:
        loads.append(
            {
                "bus_num": get_text(row, "BusNum", "Number of Bus"),
                "load_id": get_text(row, "LoadID", "ID"),
                "status": get_text(row, "LoadStatus", "Status"),
                "pl_mw": get_float(row, "LoadMW", "MW", "PL"),
                "ql_mvar": get_float(row, "LoadMVR", "Mvar", "QL"),
            }
        )

    total_pl = sum(load["pl_mw"] for load in loads if load["pl_mw"] is not None)
    total_ql = sum(load["ql_mvar"] for load in loads if load["ql_mvar"] is not None)

    return {
        "loads": loads,
        "total_pl_mw": total_pl,
        "total_ql_mvar": total_ql,
    }


def format_float(value: float | None, digits: int = 4) -> str:
    if value is None:
        return ""
    return f"{value:.{digits}f}"


def generate_table_resultados(
    report_dir: Path,
    bus_analysis: dict[str, Any],
    branch_analysis: dict[str, Any],
    scenario_name: str,
) -> Path:
    min_bus = bus_analysis.get("min_voltage_bus")
    max_bus = bus_analysis.get("max_voltage_bus")
    most_loaded = branch_analysis.get("most_loaded_branch")

    status_operativo = "adequado"

    if bus_analysis.get("voltage_violations") or branch_analysis.get("overloads"):
        status_operativo = "inaceitavel"
    elif branch_analysis.get("alerts"):
        status_operativo = "alerta"

    row = {
        "cenario": scenario_name,
        "v_min_pu": format_float(min_bus["v_pu"]) if min_bus else "",
        "barra_v_min": min_bus["bus_num"] if min_bus else "",
        "v_max_pu": format_float(max_bus["v_pu"]) if max_bus else "",
        "barra_v_max": max_bus["bus_num"] if max_bus else "",
        "linha_mais_carregada": most_loaded["branch_id"] if most_loaded else "",
        "carregamento_percent": format_float(most_loaded["loading_percent"], 2) if most_loaded else "",
        "perdas_mw": format_float(branch_analysis.get("total_loss_mw"), 4),
        "perdas_mvar": format_float(branch_analysis.get("total_loss_mvar"), 4),
        "status_operativo": status_operativo,
    }

    path = report_dir / "tabela_resultados.csv"

    write_csv_file(
        path,
        [row],
        [
            "cenario",
            "v_min_pu",
            "barra_v_min",
            "v_max_pu",
            "barra_v_max",
            "linha_mais_carregada",
            "carregamento_percent",
            "perdas_mw",
            "perdas_mvar",
            "status_operativo",
        ],
    )

    return path


def generate_markdown_summary(
    report_dir: Path,
    bus_analysis: dict[str, Any],
    branch_analysis: dict[str, Any],
    gen_analysis: dict[str, Any],
    load_analysis: dict[str, Any],
    scenario_name: str,
) -> Path:
    min_bus = bus_analysis.get("min_voltage_bus")
    max_bus = bus_analysis.get("max_voltage_bus")
    most_loaded = branch_analysis.get("most_loaded_branch")

    voltage_violations = bus_analysis.get("voltage_violations", [])
    overloads = branch_analysis.get("overloads", [])
    alerts = branch_analysis.get("alerts", [])

    lines = []

    lines.append("# Resumo Técnico — PowerWorld / ASP 1")
    lines.append("")
    lines.append(f"**Cenário:** {scenario_name}")
    lines.append(f"**Gerado em:** {datetime.now().isoformat(timespec='seconds')}")
    lines.append("")

    lines.append("## 1. Síntese")
    lines.append("")

    if min_bus:
        lines.append(
            f"- Menor tensão: barra {min_bus['bus_num']} "
            f"({format_float(min_bus['v_pu'])} pu)."
        )
    else:
        lines.append("- Menor tensão: não identificada.")

    if max_bus:
        lines.append(
            f"- Maior tensão: barra {max_bus['bus_num']} "
            f"({format_float(max_bus['v_pu'])} pu)."
        )
    else:
        lines.append("- Maior tensão: não identificada.")

    if most_loaded:
        lines.append(
            f"- Linha/ramo mais carregado: {most_loaded['branch_id']} "
            f"({format_float(most_loaded['loading_percent'], 2)}% MVA)."
        )
    else:
        lines.append("- Linha/ramo mais carregado: não identificado.")

    lines.append(
        f"- Perdas ativas totais: {format_float(branch_analysis.get('total_loss_mw'))} MW."
    )
    lines.append(
        f"- Perdas reativas totais: {format_float(branch_analysis.get('total_loss_mvar'))} MVAr."
    )
    lines.append(
        f"- Geração total: {format_float(gen_analysis.get('total_pg_mw'))} MW / "
        f"{format_float(gen_analysis.get('total_qg_mvar'))} MVAr."
    )
    lines.append(
        f"- Carga total: {format_float(load_analysis.get('total_pl_mw'))} MW / "
        f"{format_float(load_analysis.get('total_ql_mvar'))} MVAr."
    )
    lines.append("")

    lines.append("## 2. Avaliação Operativa")
    lines.append("")

    if voltage_violations:
        lines.append("- Há violação de tensão.")
        for bus in voltage_violations:
            lines.append(
                f"  - Barra {bus['bus_num']}: {format_float(bus['v_pu'])} pu "
                f"({bus['status_tensao']})."
            )
    else:
        lines.append("- Não foram identificadas violações de tensão com o critério 0,95–1,05 pu.")

    if overloads:
        lines.append("- Há sobrecarga em ramo/linha.")
        for branch in overloads:
            lines.append(
                f"  - {branch['branch_id']}: "
                f"{format_float(branch['loading_percent'], 2)}% MVA."
            )
    elif alerts:
        lines.append("- Há carregamento em faixa de alerta.")
        for branch in alerts:
            lines.append(
                f"  - {branch['branch_id']}: "
                f"{format_float(branch['loading_percent'], 2)}% MVA."
            )
    else:
        lines.append("- Não foram identificadas sobrecargas nem carregamentos em faixa de alerta.")

    lines.append("")
    lines.append("## 3. Interpretação Técnica")
    lines.append("")
    lines.append(
        "Os resultados devem ser avaliados comparando o perfil de tensão, "
        "as perdas e o carregamento dos ramos. Tensões fora da faixa de 0,95 a "
        "1,05 pu indicam condição operacional inadequada. Carregamentos acima de "
        "100% indicam sobrecarga do equipamento. Carregamentos entre 90% e 100% "
        "são classificados como faixa de alerta por proximidade do limite operativo."
    )

    path = report_dir / "resumo_tecnico.md"
    path.write_text("\n".join(lines), encoding="utf-8")

    return path


def process_results(run_folder: Path, scenario_name: str) -> dict[str, Any]:
    output_dir = run_folder / "output"
    report_dir = run_folder / "report"

    output_dir.mkdir(parents=True, exist_ok=True)
    report_dir.mkdir(parents=True, exist_ok=True)

    bus_rows = read_csv_file(output_dir / "resultados_barras.csv")

    # Se o CSV resumido de barras não trouxe tensão/ângulo,
    # usar all_barras.csv gerado pelo AUX integrado.
    if bus_rows and all(
        get_float(row, "PUVolt", "BusPUVolt", "PU Volt", "Vpu") is None
        for row in bus_rows
    ):
        all_bus_rows = read_csv_file(output_dir / "all_barras.csv")
        if all_bus_rows:
            bus_rows = all_bus_rows

    branch_rows = read_csv_file(output_dir / "resultados_ramos.csv")
    gen_rows = read_csv_file(output_dir / "resultados_geradores.csv")
    load_rows = read_csv_file(output_dir / "resultados_cargas.csv")

    warnings = []

    if not bus_rows:
        warnings.append("Arquivo resultados_barras.csv/all_barras.csv ausente ou vazio.")

    if not branch_rows:
        warnings.append("Arquivo resultados_ramos.csv ausente ou vazio.")

    if not gen_rows:
        warnings.append("Arquivo resultados_geradores.csv ausente ou vazio.")

    if not load_rows:
        warnings.append("Arquivo resultados_cargas.csv ausente ou vazio.")

    bus_analysis = analyze_buses(bus_rows)
    branch_analysis = analyze_branches(branch_rows)
    gen_analysis = analyze_generators(gen_rows)
    load_analysis = analyze_loads(load_rows)

    table_path = generate_table_resultados(
        report_dir=report_dir,
        bus_analysis=bus_analysis,
        branch_analysis=branch_analysis,
        scenario_name=scenario_name,
    )

    summary_path = generate_markdown_summary(
        report_dir=report_dir,
        bus_analysis=bus_analysis,
        branch_analysis=branch_analysis,
        gen_analysis=gen_analysis,
        load_analysis=load_analysis,
        scenario_name=scenario_name,
    )

    result = {
        "processed": True,
        "run_folder": str(run_folder),
        "scenario_name": scenario_name,
        "warnings": warnings,
        "inputs": {
            "resultados_barras": str(output_dir / "resultados_barras.csv"),
            "all_barras": str(output_dir / "all_barras.csv"),
            "resultados_ramos": str(output_dir / "resultados_ramos.csv"),
            "resultados_geradores": str(output_dir / "resultados_geradores.csv"),
            "resultados_cargas": str(output_dir / "resultados_cargas.csv"),
        },
        "outputs": {
            "tabela_resultados": str(table_path),
            "resumo_tecnico": str(summary_path),
            "resultado_processamento": str(report_dir / "resultado_processamento.json"),
        },
        "summary": {
            "min_voltage_bus": bus_analysis.get("min_voltage_bus"),
            "max_voltage_bus": bus_analysis.get("max_voltage_bus"),
            "voltage_violations_count": len(bus_analysis.get("voltage_violations", [])),
            "most_loaded_branch": branch_analysis.get("most_loaded_branch"),
            "overloads_count": len(branch_analysis.get("overloads", [])),
            "alerts_count": len(branch_analysis.get("alerts", [])),
            "total_loss_mw": branch_analysis.get("total_loss_mw"),
            "total_loss_mvar": branch_analysis.get("total_loss_mvar"),
            "total_pg_mw": gen_analysis.get("total_pg_mw"),
            "total_qg_mvar": gen_analysis.get("total_qg_mvar"),
            "total_pl_mw": load_analysis.get("total_pl_mw"),
            "total_ql_mvar": load_analysis.get("total_ql_mvar"),
        },
    }

    write_json(report_dir / "resultado_processamento.json", result)

    return result


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Processa CSVs exportados pelo PowerWorld."
    )

    parser.add_argument(
        "--run-folder",
        required=True,
        help="Pasta da execução contendo output/ e report/.",
    )

    parser.add_argument(
        "--scenario-name",
        default="caso_base",
        help="Nome do cenário processado. Padrão: caso_base.",
    )

    parser.add_argument(
        "--pretty",
        action="store_true",
        help="Imprime JSON formatado.",
    )

    args = parser.parse_args()

    try:
        result = process_results(
            run_folder=Path(args.run_folder),
            scenario_name=args.scenario_name,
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
            "processed": False,
            "errors": [str(exc)],
        }

        print(json.dumps(error, ensure_ascii=False, indent=2))
        return 1


if __name__ == "__main__":
    sys.exit(main())