#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Gera arquivos AUX para execução manual no PowerWorld, sem SimAuto.

Modo compatível com PowerWorld Student/Evaluation.

Fluxo:
1. Python cria manual_run_export.aux.
2. Usuário abre o caso no PowerWorld.
3. Usuário carrega o AUX em Window > Load Auxiliary.
4. PowerWorld roda o fluxo e exporta CSVs.
5. Python processa os CSVs depois.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from utils import write_json


DEFAULT_EXPORTS = {
    "resultados_barras.csv": {
        "object_type": "Bus",
        # Mantido simples porque a versão Evaluation rejeitou campos com parênteses.
        # Tensão/ângulo serão obtidos via all_barras.csv.
        "fields": ["BusNum", "BusName", "NomKV"],
    },
    "resultados_geradores.csv": {
        "object_type": "Gen",
        "fields": [
            "BusNum",
            "GenID",
            "GenStatus",
            "GenMW",
            "GenMVR",
            "GenVoltSet",
        ],
    },
    "resultados_cargas.csv": {
        "object_type": "Load",
        "fields": [
            "BusNum",
            "LoadID",
            "LoadStatus",
            "LoadMW",
            "LoadMVR",
        ],
    },
    "resultados_ramos.csv": {
        "object_type": "Branch",
        "fields": [
            "BusNum",
            "BusNum:1",
            "LineCircuit",
            "BranchStatus",
            "LineMW",
            "LineMVR",
            "LineMW:1",
            "LineMVR:1",
            "LineLossMW",
            "LineLossMVR",
            "LinePercent",
        ],
    },
    "all_barras.csv": {
        "object_type": "Bus",
        "fields": ["ALL"],
    },
}


def to_powerworld_path(path: Path) -> str:
    """Converte caminho Windows para formato aceito pelo PowerWorld AUX."""
    return str(path.resolve()).replace("\\", "/")


def make_savedata_command(
    output_file: Path,
    object_type: str,
    fields: list[str],
    filetype: str,
) -> str:
    fields_text = ", ".join(fields)
    filename = to_powerworld_path(output_file)

    # Parâmetros finais:
    # Transpose = NO
    # Append = NO
    # Isso evita duplicar linhas quando o AUX é executado mais de uma vez.
    return (
        f'SaveData("{filename}", {filetype}, {object_type}, '
        f'[{fields_text}], [], "", [], NO, NO);'
    )


def build_manual_aux_text(run_folder: Path, filetype: str) -> str:
    output_dir = run_folder / "output"
    log_file = output_dir / "powerworld_message_log.txt"

    lines = [
        "// ============================================================",
        "// AUX manual gerado para ASP 1 / PowerWorld",
        "// Modo: manual_aux integrado",
        "// Uso no PowerWorld: Window > Load Auxiliary",
        "// ============================================================",
        "",
        "SCRIPT ManualRunExport",
        "{",
        "  LogClear;",
        '  LogAdd("Iniciando execucao manual AUX integrada - ASP 1");',
        '  LogAddDateTime("DataHora", YES, YES, YES);',
        "",
        "  // Resolve fluxo de carga",
        "  SolvePowerFlow(RECTNEWT);",
        "",
        "  // Exporta resultados principais e all_barras.csv",
    ]

    for filename, spec in DEFAULT_EXPORTS.items():
        output_file = output_dir / filename
        command = make_savedata_command(
            output_file=output_file,
            object_type=spec["object_type"],
            fields=spec["fields"],
            filetype=filetype,
        )
        lines.append(f"  {command}")

    lines.extend(
        [
            "",
            f'  LogSave("{to_powerworld_path(log_file)}", NO);',
            '  LogAdd("Execucao manual AUX integrada finalizada.");',
            "}",
            "",
        ]
    )

    return "\n".join(lines)


def build_manual_export_all_aux_text(run_folder: Path, filetype: str) -> str:
    """
    AUX alternativo para diagnóstico.
    Exporta todos os campos dos principais objetos.
    """
    output_dir = run_folder / "output"
    log_file = output_dir / "powerworld_message_log_all_fields.txt"

    exports_all = {
        "all_barras.csv": "Bus",
        "all_geradores.csv": "Gen",
        "all_cargas.csv": "Load",
        "all_ramos.csv": "Branch",
    }

    lines = [
        "// ============================================================",
        "// AUX manual alternativo: exporta ALL fields",
        "// Use apenas para diagnostico de nomes de campos.",
        "// ============================================================",
        "",
        "SCRIPT ManualExportAllFields",
        "{",
        "  LogClear;",
        '  LogAdd("Exportando ALL fields - ASP 1");',
        '  LogAddDateTime("DataHora", YES, YES, YES);',
        "",
        "  SolvePowerFlow(RECTNEWT);",
        "",
    ]

    for filename, object_type in exports_all.items():
        output_file = output_dir / filename
        filename_pw = to_powerworld_path(output_file)

        lines.append(
            f'  SaveData("{filename_pw}", {filetype}, {object_type}, '
            f'[ALL], [], "", [], NO, NO);'
        )

    lines.extend(
        [
            "",
            f'  LogSave("{to_powerworld_path(log_file)}", NO);',
            '  LogAdd("Exportacao ALL fields finalizada.");',
            "}",
            "",
        ]
    )

    return "\n".join(lines)


def build_manual_instructions(run_folder: Path) -> str:
    manual_aux = run_folder / "input" / "manual_run_export.aux"
    manual_all = run_folder / "input" / "manual_export_all_fields.aux"

    lines = [
        "# Instruções — modo AUX manual integrado",
        "",
        "## Passo a passo principal",
        "",
        "1. Abra o caso `.pwb` ou `.pwd` no PowerWorld.",
        "2. Vá em `Window > Load Auxiliary`.",
        "3. Selecione o arquivo:",
        "",
        str(manual_aux),
        "",
        "4. O PowerWorld deve rodar o fluxo de carga e exportar os CSVs.",
        "",
        "## Arquivos esperados",
        "",
        str(run_folder / "output" / "resultados_barras.csv"),
        str(run_folder / "output" / "resultados_ramos.csv"),
        str(run_folder / "output" / "resultados_geradores.csv"),
        str(run_folder / "output" / "resultados_cargas.csv"),
        str(run_folder / "output" / "all_barras.csv"),
        str(run_folder / "output" / "powerworld_message_log.txt"),
        "",
        "## AUX alternativo",
        "",
        "Use apenas para diagnóstico completo de campos:",
        "",
        str(manual_all),
        "",
        "## Depois da exportação",
        "",
        f'python scripts/process_results.py --run-folder "{run_folder}" --pretty',
        "",
        f'python scripts/report_generator.py --run-folder "{run_folder}" --pretty',
        "",
    ]

    return "\n".join(lines)


def build_recovery_aux_text(run_folder: Path, filetype: str, solver: str) -> str:
    """
    AUX alternativo para casos que divergem (BLACKOUT).

    solver="FLATSTART" : reseta tensões para 1,0 pu e resolve com RECTNEWT.
    solver="DC"        : fluxo DC (sempre converge; sem tensões/reativos reais).
    """
    output_dir = run_folder / "output"
    log_file = output_dir / f"powerworld_message_log_{solver.lower()}.txt"

    script_name = f"ManualRunExport{solver.capitalize()}"
    log_label = {
        "FLATSTART": "Recovery: flat start + RECTNEWT",
        "DC": "Recovery: DC power flow",
    }.get(solver, solver)

    lines = [
        "// ============================================================",
        f"// AUX recovery ({solver}) gerado para ASP 1 / PowerWorld",
        "// Use quando o AUX padrao diverge com BLACKOUT",
        "// ============================================================",
        "",
    ]

    if solver == "FLATSTART":
        # DATA block deve vir antes do SCRIPT no AUX do PowerWorld
        lines += [
            "// Flat start: reseta todas as barras para V=1 pu, ang=0",
            "DATA (Bus, [BusNum, BusPUVolt, BusAngle])",
            "{",
        ]
        for bus in range(1, 11):
            lines.append(f"{bus} 1.000 0.000")
        lines += [
            "}",
            "",
        ]

    lines += [
        f"SCRIPT {script_name}",
        "{",
        "  LogClear;",
        f'  LogAdd("{log_label} - ASP 1");',
        '  LogAddDateTime("DataHora", YES, YES, YES);',
        "",
    ]

    if solver == "FLATSTART":
        lines += [
            "  SolvePowerFlow(RECTNEWT);",
            "",
        ]
    else:
        lines += [
            "  SolvePowerFlow(DC);",
            "",
        ]

    lines.append("  // Exporta resultados")
    for filename, spec in DEFAULT_EXPORTS.items():
        output_file = output_dir / filename
        command = make_savedata_command(
            output_file=output_file,
            object_type=spec["object_type"],
            fields=spec["fields"],
            filetype=filetype,
        )
        lines.append(f"  {command}")

    lines += [
        "",
        f'  LogSave("{to_powerworld_path(log_file)}", NO);',
        f'  LogAdd("{log_label} finalizado.");',
        "}",
        "",
    ]

    return "\n".join(lines)


def build_manual_aux(run_folder: Path, filetype: str) -> dict:
    input_dir = run_folder / "input"
    output_dir = run_folder / "output"
    report_dir = run_folder / "report"

    input_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    report_dir.mkdir(parents=True, exist_ok=True)

    manual_aux_path = input_dir / "manual_run_export.aux"
    manual_all_path = input_dir / "manual_export_all_fields.aux"
    recovery_flatstart_path = input_dir / "manual_run_export_flatstart.aux"
    recovery_dc_path = input_dir / "manual_run_export_dc.aux"
    instructions_path = report_dir / "manual_aux_instructions.md"
    status_path = report_dir / "manual_aux_status.json"

    manual_aux_path.write_text(
        build_manual_aux_text(run_folder, filetype=filetype),
        encoding="utf-8",
    )

    manual_all_path.write_text(
        build_manual_export_all_aux_text(run_folder, filetype=filetype),
        encoding="utf-8",
    )

    recovery_flatstart_path.write_text(
        build_recovery_aux_text(run_folder, filetype=filetype, solver="FLATSTART"),
        encoding="utf-8",
    )

    recovery_dc_path.write_text(
        build_recovery_aux_text(run_folder, filetype=filetype, solver="DC"),
        encoding="utf-8",
    )

    instructions_path.write_text(
        build_manual_instructions(run_folder),
        encoding="utf-8",
    )

    result = {
        "created": True,
        "mode": "manual_aux_integrado",
        "run_folder": str(run_folder),
        "filetype": filetype,
        "files": {
            "manual_run_export_aux": str(manual_aux_path),
            "manual_export_all_fields_aux": str(manual_all_path),
            "recovery_flatstart_aux": str(recovery_flatstart_path),
            "recovery_dc_aux": str(recovery_dc_path),
            "instructions": str(instructions_path),
            "status": str(status_path),
        },
        "next_steps": [
            "Abrir o caso no PowerWorld.",
            "Ir em Window > Load Auxiliary.",
            "Carregar input/manual_run_export.aux.",
            "Depois rodar process_results.py.",
            "Depois rodar report_generator.py.",
        ],
        "created_at": datetime.now().isoformat(timespec="seconds"),
    }

    write_json(status_path, result)

    return result


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Gera AUX manual integrado para PowerWorld sem SimAuto."
    )

    parser.add_argument(
        "--run-folder",
        required=True,
        help="Pasta da execução. Ex.: logs/teste_manual",
    )

    parser.add_argument(
        "--filetype",
        default="CSVColHeader",
        help="Tipo de exportação do SaveData. Padrão: CSVColHeader. Se falhar, teste CSV.",
    )

    parser.add_argument(
        "--pretty",
        action="store_true",
        help="Imprime JSON formatado.",
    )

    args = parser.parse_args()

    try:
        result = build_manual_aux(
            run_folder=Path(args.run_folder),
            filetype=args.filetype,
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
            "created": False,
            "errors": [str(exc)],
        }

        print(json.dumps(error, ensure_ascii=False, indent=2))
        return 1


if __name__ == "__main__":
    sys.exit(main())