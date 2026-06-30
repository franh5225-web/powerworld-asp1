#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Build inicial de caso PowerWorld para ASP 1.

Função:
- lê entrada YAML/JSON;
- cria pasta de execução;
- salva cópia da entrada;
- gera parametros_estudo.json;
- gera powerworld_case.aux como rascunho estruturado;
- calcula a matriz Ybus (modelo pi) e salva em ybus.csv;
- gera build_summary.md.

Observação:
Esta versão ainda NÃO chama o PowerWorld.
Ela apenas prepara os arquivos de entrada para a etapa seguinte.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path
from typing import Any


from utils import as_list, is_empty, write_json


try:
    import yaml
except ImportError:
    yaml = None


# Ajustaremos estes campos depois, quando formos testar com o PowerWorld/SimAuto.
AUX_FIELD_MAP = {
    "bus": ["BusNum", "BusName", "NomKV", "AreaNum", "ZoneNum"],
    "generator": [
        "BusNum",
        "GenID",
        "GenStatus",
        "GenMW",
        "GenMVR",
        "GenVoltSet",
        "GenMWMin",
        "GenMWMax",
        "GenMVRMin",
        "GenMVRMax",
    ],
    "load": ["BusNum", "LoadID", "LoadStatus", "LoadMW", "LoadMVR"],
    "branch": [
        "BusNum",
        "BusNum:1",
        "LineCircuit",
        "BranchStatus",
        "LineR",
        "LineX",
        "LineC",
        "LineLimMVA",
    ],
    "shunt": ["BusNum", "ShuntID", "ShuntStatus", "ShuntNomMVR"],
}


def slugify(text: str) -> str:
    text = text.strip().lower()
    text = re.sub(r"[^\w\s-]", "", text, flags=re.UNICODE)
    text = re.sub(r"[\s_]+", "_", text)
    return text or "estudo_powerworld"


def load_study_file(path: Path) -> dict:
    if not path.exists():
        raise FileNotFoundError(f"Arquivo não encontrado: {path}")

    raw = path.read_text(encoding="utf-8")

    if path.suffix.lower() == ".json":
        data = json.loads(raw)
    else:
        if yaml is None:
            raise RuntimeError("PyYAML não está instalado. Instale com: pip install pyyaml")
        data = yaml.safe_load(raw)

    if data is None:
        return {}

    if not isinstance(data, dict):
        raise ValueError("A entrada deve ser um objeto YAML/JSON.")

    return data


def create_run_folder(base_logs: Path, study_name: str) -> Path:
    now = datetime.now()
    folder = (
        base_logs
        / f"{now:%Y}"
        / f"{now:%m}"
        / f"{now:%d}"
        / f"{now:%Hh%Mm%Ss}_{slugify(study_name)}"
    )

    for sub in ["input", "output", "report", "backup"]:
        (folder / sub).mkdir(parents=True, exist_ok=True)

    return folder


def normalize_status(value: Any) -> str:
    if value in (True, "fechado", "closed", "Closed", "CLOSED", "on", "ligado"):
        return "Closed"
    if value in (False, "aberto", "open", "Open", "OPEN", "off", "desligado"):
        return "Open"
    if is_empty(value):
        return "Closed"
    return str(value)


def aux_value(value: Any) -> str:
    if value is None:
        return '""'

    if isinstance(value, bool):
        return "YES" if value else "NO"

    if isinstance(value, (int, float)):
        return str(value)

    text = str(value).replace('"', "'")
    return f'"{text}"'


def aux_table(object_type: str, fields: list[str], rows: list[list[Any]]) -> str:
    if not rows:
        return ""

    lines = []
    lines.append(f"DATA ({object_type}, [{', '.join(fields)}])")
    lines.append("{")

    for row in rows:
        values = " ".join(aux_value(v) for v in row)
        lines.append(f"  {values}")

    lines.append("}")
    lines.append("")
    return "\n".join(lines)


def build_bus_rows(data: dict) -> list[list[Any]]:
    rows = []

    for bus in as_list(data.get("barras")):
        if not isinstance(bus, dict) or is_empty(bus.get("numero")):
            continue

        rows.append(
            [
                bus.get("numero"),
                bus.get("nome") or f"BARRA {bus.get('numero')}",
                bus.get("tensao_nominal_kv") or 138,
                bus.get("area") or 1,
                bus.get("zona") or 1,
            ]
        )

    return rows


def build_generator_rows(data: dict) -> list[list[Any]]:
    rows = []

    for gen in as_list(data.get("geradores")):
        if not isinstance(gen, dict) or is_empty(gen.get("id")):
            continue

        rows.append(
            [
                gen.get("barra"),
                gen.get("id"),
                normalize_status(gen.get("status")),
                gen.get("pg_mw") or 0,
                gen.get("qg_mvar") or 0,
                gen.get("v_setpoint_pu") or 1.0,
                gen.get("pmin_mw") or 0,
                gen.get("pmax_mw") or 9999,
                gen.get("qmin_mvar") or -9999,
                gen.get("qmax_mvar") or 9999,
            ]
        )

    for comp in as_list(data.get("compensadores_sincronos")):
        if not isinstance(comp, dict) or is_empty(comp.get("id")):
            continue

        rows.append(
            [
                comp.get("barra"),
                comp.get("id"),
                normalize_status(comp.get("status")),
                comp.get("pg_mw") or 0,
                comp.get("qg_mvar") or 0,
                comp.get("v_setpoint_pu") or 1.0,
                0,
                0,
                comp.get("qmin_mvar") or -9999,
                comp.get("qmax_mvar") or 9999,
            ]
        )

    for gd in as_list(data.get("geracao_distribuida")):
        if not isinstance(gd, dict) or is_empty(gd.get("id")):
            continue

        rows.append(
            [
                gd.get("barra"),
                gd.get("id"),
                normalize_status(gd.get("status")),
                gd.get("pg_mw") or 0,
                gd.get("qg_mvar") or 0,
                1.0,
                0,
                gd.get("pg_mw") or 0,
                -9999,
                9999,
            ]
        )

    return rows


def build_load_rows(data: dict) -> list[list[Any]]:
    rows = []

    for load in as_list(data.get("cargas")):
        if not isinstance(load, dict) or is_empty(load.get("id")):
            continue

        rows.append(
            [
                load.get("barra"),
                load.get("id"),
                normalize_status(load.get("status")),
                load.get("pl_mw") or 0,
                load.get("ql_mvar") or 0,
            ]
        )

    return rows


def build_branch_rows(data: dict) -> list[list[Any]]:
    rows = []

    for branch in as_list(data.get("ramos")):
        if not isinstance(branch, dict) or is_empty(branch.get("id")):
            continue

        rows.append(
            [
                branch.get("de"),
                branch.get("para"),
                branch.get("circuito") or 1,
                normalize_status(branch.get("status")),
                branch.get("r_pu") or 0,
                branch.get("x_pu") or 0,
                branch.get("b_pu") or 0,
                branch.get("limite_mva") or 9999,
            ]
        )

    for trafo in as_list(data.get("transformadores")):
        if not isinstance(trafo, dict) or is_empty(trafo.get("id")):
            continue

        rows.append(
            [
                trafo.get("de"),
                trafo.get("para"),
                trafo.get("circuito") or 1,
                normalize_status(trafo.get("status")),
                trafo.get("r_pu") or 0,
                trafo.get("x_pu") or 0,
                trafo.get("b_pu") or 0,
                trafo.get("limite_mva") or 9999,
            ]
        )

    return rows


def build_shunt_rows(data: dict) -> list[list[Any]]:
    rows = []

    for shunt in as_list(data.get("shunts")):
        if not isinstance(shunt, dict) or is_empty(shunt.get("id")):
            continue

        rows.append(
            [
                shunt.get("barra"),
                shunt.get("id"),
                normalize_status(shunt.get("status")),
                shunt.get("q_mvar") or 0,
            ]
        )

    return rows


def _add_branch_to_ybus(ybus: dict, branch: dict, tap: float) -> None:
    """Insere contribuição de um ramo na Ybus (modelo pi com tap real)."""
    de = branch.get("de")
    para = branch.get("para")
    if de is None or para is None:
        return
    try:
        i = int(de)
        k = int(para)
    except (ValueError, TypeError):
        return

    if i not in ybus or k not in ybus:
        return

    r = float(branch.get("r_pu") or 0)
    x = float(branch.get("x_pu") or 0)
    b = float(branch.get("b_pu") or 0)

    denom = r * r + x * x
    if denom < 1e-12:
        return  # ramo ideal sem impedância — ignora

    y_s = complex(r / denom, -x / denom)
    y_sh = complex(0, b / 2)

    if abs(tap - 1.0) < 1e-9:
        ybus[i][i] += y_s + y_sh
        ybus[k][k] += y_s + y_sh
        ybus[i][k] -= y_s
        ybus[k][i] -= y_s
    else:
        # Modelo pi com tap off-nominal (lado i é o primário)
        ybus[i][i] += y_s / (tap * tap) + y_sh
        ybus[k][k] += y_s + y_sh
        ybus[i][k] -= y_s / tap
        ybus[k][i] -= y_s / tap


def compute_ybus(data: dict) -> tuple[list[int], dict]:
    """
    Monta a matriz Ybus a partir dos dados de barras, ramos,
    transformadores e shunts do YAML de entrada.

    Retorna (bus_numbers, ybus) onde ybus é dict[int, dict[int, complex]].
    Valores em pu; base_mva lida do campo estudo.base_mva (padrão 100).
    """
    base_mva = float((data.get("estudo") or {}).get("base_mva") or 100)

    bus_numbers: list[int] = []
    for bus in as_list(data.get("barras")):
        if isinstance(bus, dict) and not is_empty(bus.get("numero")):
            try:
                bus_numbers.append(int(bus["numero"]))
            except (ValueError, TypeError):
                pass
    bus_numbers = sorted(set(bus_numbers))

    ybus: dict[int, dict[int, complex]] = {
        i: {j: complex(0, 0) for j in bus_numbers} for i in bus_numbers
    }

    for branch in as_list(data.get("ramos")):
        if not isinstance(branch, dict) or is_empty(branch.get("id")):
            continue
        if normalize_status(branch.get("status")) != "Closed":
            continue
        _add_branch_to_ybus(ybus, branch, tap=1.0)

    for trafo in as_list(data.get("transformadores")):
        if not isinstance(trafo, dict) or is_empty(trafo.get("id")):
            continue
        if normalize_status(trafo.get("status")) != "Closed":
            continue
        tap = float(trafo.get("tap") or 1.0)
        _add_branch_to_ybus(ybus, trafo, tap=tap)

    for shunt in as_list(data.get("shunts")):
        if not isinstance(shunt, dict) or is_empty(shunt.get("id")):
            continue
        if normalize_status(shunt.get("status")) != "Closed":
            continue
        barra_val = shunt.get("barra")
        if barra_val is None:
            continue
        try:
            bus_num = int(barra_val)
        except (ValueError, TypeError):
            continue
        if bus_num not in ybus:
            continue
        q_mvar = float(shunt.get("q_mvar") or 0)
        g_mw = float(shunt.get("g_mw") or 0)
        ybus[bus_num][bus_num] += complex(g_mw / base_mva, q_mvar / base_mva)

    return bus_numbers, ybus


def save_ybus_csv(path: Path, bus_numbers: list[int], ybus: dict) -> None:
    """Salva a Ybus como CSV; cada célula no formato +G+Bj (pu)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Barra"] + [str(b) for b in bus_numbers])
        for i in bus_numbers:
            row = [str(i)]
            for j in bus_numbers:
                v = ybus[i][j]
                row.append(f"{v.real:+.6f}{v.imag:+.6f}j")
            writer.writerow(row)


def build_aux_text(data: dict) -> str:
    estudo = data.get("estudo", {}) if isinstance(data.get("estudo"), dict) else {}
    caso_base = data.get("caso_base", {}) if isinstance(data.get("caso_base"), dict) else {}

    now = datetime.now().isoformat(timespec="seconds")

    parts = []
    parts.append("// Arquivo AUX gerado automaticamente para estudo ASP 1")
    parts.append(f"// Estudo: {estudo.get('nome') or 'sem_nome'}")
    parts.append(f"// Caso base: {caso_base.get('nome') or 'caso_base'}")
    parts.append(f"// Gerado em: {now}")
    parts.append("// Observação: campos internos podem exigir ajuste conforme versão do PowerWorld.")
    parts.append("")

    parts.append(aux_table("Bus", AUX_FIELD_MAP["bus"], build_bus_rows(data)))
    parts.append(aux_table("Gen", AUX_FIELD_MAP["generator"], build_generator_rows(data)))
    parts.append(aux_table("Load", AUX_FIELD_MAP["load"], build_load_rows(data)))
    parts.append(aux_table("Branch", AUX_FIELD_MAP["branch"], build_branch_rows(data)))
    parts.append(aux_table("SwitchedShunt", AUX_FIELD_MAP["shunt"], build_shunt_rows(data)))

    parts.append("// Comando sugerido para etapa posterior:")
    parts.append("// SolvePowerFlow;")
    parts.append("")

    return "\n".join(part for part in parts if part is not None)


def write_build_summary(path: Path, data: dict, files: dict[str, str]) -> None:
    estudo = data.get("estudo", {}) if isinstance(data.get("estudo"), dict) else {}
    n_barras = len([b for b in as_list(data.get("barras")) if isinstance(b, dict) and not is_empty(b.get("numero"))])
    ybus_path = files.get("ybus", "")

    summary = f"""# Build Summary

## Estudo

- Nome: {estudo.get("nome") or ""}
- Tipo: {estudo.get("tipo") or ""}
- Base MVA: {estudo.get("base_mva") or ""}

## Arquivos gerados

| Arquivo | Caminho |
|---|---|
| Entrada estruturada | `{files.get("entrada_estudo", "")}` |
| Parâmetros | `{files.get("parametros_estudo", "")}` |
| AUX PowerWorld | `{files.get("powerworld_case", "")}` |
| Ybus (CSV) | `{ybus_path}` |

## Ybus

Matriz de admitâncias nodais {n_barras}×{n_barras} calculada em Python a partir dos ramos,
transformadores e shunts do YAML (valores em pu, base {estudo.get("base_mva") or 100} MVA).
Cada elemento no formato `+G+Bj` (parte real = condutância G, parte imaginária = susceptância B).
Arquivo: `{ybus_path}`

## Próximo passo

Importar `powerworld_case.aux` manualmente no PowerWorld (**File → Auxiliary File → Open Aux File**) e executar o fluxo de carga (**Tools → Solve Power Flow** ou **F5**).

## Observação

Este build apenas preparou os arquivos. A simulação ainda não foi executada.
"""

    path.write_text(summary, encoding="utf-8")


def build_case(input_path: Path, output_folder: Path | None, logs_base: Path) -> dict:
    data = load_study_file(input_path)

    estudo = data.get("estudo", {}) if isinstance(data.get("estudo"), dict) else {}
    study_name = estudo.get("nome") or input_path.stem

    run_folder = output_folder or create_run_folder(logs_base, study_name)

    input_dir = run_folder / "input"
    report_dir = run_folder / "report"

    input_dir.mkdir(parents=True, exist_ok=True)
    report_dir.mkdir(parents=True, exist_ok=True)

    entrada_estudo_path = input_dir / "entrada_estudo.yaml"
    parametros_path = input_dir / "parametros_estudo.json"
    aux_path = input_dir / "powerworld_case.aux"
    ybus_path = input_dir / "ybus.csv"
    summary_path = report_dir / "build_summary.md"

    shutil.copy2(input_path, input_dir / f"entrada_original{input_path.suffix}")

    if yaml is not None:
        entrada_estudo_path.write_text(
            yaml.safe_dump(data, sort_keys=False, allow_unicode=True),
            encoding="utf-8",
        )
    else:
        write_json(input_dir / "entrada_estudo.json", data)

    parametros = {
        "nome_estudo": study_name,
        "data_hora": datetime.now().isoformat(timespec="seconds"),
        "base_mva": estudo.get("base_mva") or 100,
        "tipo_estudo": estudo.get("tipo") or "",
        "status_execucao": "preparado",
        "simulacao_executada": False,
        "observacoes": "Arquivos preparados. PowerWorld ainda não executado.",
    }

    write_json(parametros_path, parametros)
    aux_path.write_text(build_aux_text(data), encoding="utf-8")

    bus_numbers, ybus = compute_ybus(data)
    save_ybus_csv(ybus_path, bus_numbers, ybus)

    files = {
        "entrada_estudo": str(entrada_estudo_path),
        "parametros_estudo": str(parametros_path),
        "powerworld_case": str(aux_path),
        "ybus": str(ybus_path),
    }

    write_build_summary(summary_path, data, files)

    return {
        "created": True,
        "run_folder": str(run_folder),
        "files": {
            **files,
            "build_summary": str(summary_path),
        },
        "message": "Arquivos preparados. A simulação ainda não foi executada.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Gera arquivos iniciais para estudo ASP 1 / PowerWorld."
    )

    parser.add_argument("--input", "-i", required=True, help="Arquivo YAML/JSON do estudo.")
    parser.add_argument(
        "--output-folder",
        "-o",
        help="Pasta de execução existente. Se omitido, cria em logs/ANO/MES/DIA/HORA_nome.",
    )
    parser.add_argument(
        "--logs-base",
        default="logs",
        help="Pasta base de logs. Padrão: logs",
    )
    parser.add_argument("--pretty", action="store_true", help="Imprime JSON formatado.")

    args = parser.parse_args()

    try:
        result = build_case(
            input_path=Path(args.input),
            output_folder=Path(args.output_folder) if args.output_folder else None,
            logs_base=Path(args.logs_base),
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
            "error": str(exc),
        }
        print(json.dumps(error, ensure_ascii=False, indent=2))
        return 1


if __name__ == "__main__":
    sys.exit(main())