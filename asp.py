#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Atalho de execução para o projeto PowerWorld ASP 1.

Uso básico:
    python asp.py aux 05
    python asp.py finish 05

Uso com cenário/questão:
    python asp.py aux 06 q1_caso_base
    python asp.py finish 06 q1_caso_base
    python asp.py aux 06 q2_com_gd
    python asp.py finish 06 q2_com_gd

Comandos:
    aux       gera o arquivo AUX manual
    proc      processa os CSVs exportados pelo PowerWorld
    rel       gera o relatório final
    finish    processa os CSVs e gera o relatório
    show      mostra os caminhos usados
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
LOGS_DIR = PROJECT_ROOT / "logs"


def normalize_aula(aula: str) -> str:
    aula = aula.strip().lower().replace("\\", "/")

    if aula.startswith("aula_pratica_"):
        return aula

    if aula.isdigit():
        return f"aula_pratica_{int(aula):02d}"

    if aula.startswith("ap") and aula[2:].isdigit():
        return f"aula_pratica_{int(aula[2:]):02d}"

    return aula


def build_run_folder(year: str, aula: str, scenario: str | None) -> Path:
    aula_folder = normalize_aula(aula)

    if scenario:
        scenario = scenario.strip().replace("\\", "/").strip("/")
        return LOGS_DIR / year / aula_folder / scenario

    return LOGS_DIR / year / aula_folder


def build_scenario_name(aula: str, scenario: str | None) -> str:
    aula_name = normalize_aula(aula)

    if scenario:
        clean_scenario = scenario.replace("\\", "_").replace("/", "_")
        return f"{aula_name}_{clean_scenario}"

    return aula_name


def run_command(command: list[str]) -> int:
    print("\nExecutando:")
    print(" ".join(command))
    print()

    result = subprocess.run(command, cwd=PROJECT_ROOT)
    return result.returncode


def require_script(script_name: str) -> Path:
    script_path = SCRIPTS_DIR / script_name

    if not script_path.exists():
        raise FileNotFoundError(f"Script não encontrado: {script_path}")

    return script_path


def command_aux(run_folder: Path) -> int:
    script = require_script("build_manual_aux.py")

    return run_command(
        [
            sys.executable,
            str(script),
            "--run-folder",
            str(run_folder),
            "--pretty",
        ]
    )


def command_process(run_folder: Path, scenario_name: str) -> int:
    script = require_script("process_results.py")

    return run_command(
        [
            sys.executable,
            str(script),
            "--run-folder",
            str(run_folder),
            "--scenario-name",
            scenario_name,
            "--pretty",
        ]
    )


def command_report(run_folder: Path) -> int:
    script = require_script("report_generator.py")

    return run_command(
        [
            sys.executable,
            str(script),
            "--run-folder",
            str(run_folder),
            "--pretty",
        ]
    )


def show_paths(run_folder: Path) -> None:
    aux_path = run_folder / "input" / "manual_run_export.aux"
    report_path = run_folder / "report" / "relatorio_final.md"

    print("\nPasta da execução:")
    print(run_folder)

    print("\nAUX para carregar no PowerWorld:")
    print(aux_path)

    print("\nRelatório final:")
    print(report_path)

    print("\nFluxo:")
    print("1. Rode: python asp.py aux <aula> [cenario]")
    print("2. Abra o caso no PowerWorld")
    print("3. Window > Load Auxiliary")
    print("4. Carregue o manual_run_export.aux")
    print("5. Rode: python asp.py finish <aula> [cenario]")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Atalho para executar o fluxo PowerWorld ASP 1."
    )

    parser.add_argument(
        "command",
        choices=["aux", "proc", "rel", "finish", "show"],
        help="Comando a executar.",
    )

    parser.add_argument(
        "aula",
        help="Número da aula ou nome da pasta. Ex.: 05, 6, aula_pratica_07.",
    )

    parser.add_argument(
        "scenario",
        nargs="?",
        default=None,
        help="Questão/cenário opcional. Ex.: q1_caso_base, q2_com_gd.",
    )

    parser.add_argument(
        "--year",
        default="2026",
        help="Ano da pasta em logs/. Padrão: 2026.",
    )

    args = parser.parse_args()

    run_folder = build_run_folder(args.year, args.aula, args.scenario)
    scenario_name = build_scenario_name(args.aula, args.scenario)

    try:
        if args.command == "show":
            show_paths(run_folder)
            return 0

        if args.command == "aux":
            code = command_aux(run_folder)
            show_paths(run_folder)
            return code

        if args.command == "proc":
            return command_process(run_folder, scenario_name)

        if args.command == "rel":
            return command_report(run_folder)

        if args.command == "finish":
            code = command_process(run_folder, scenario_name)
            if code != 0:
                return code

            return command_report(run_folder)

        return 1

    except Exception as exc:
        print(f"\nERRO: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())