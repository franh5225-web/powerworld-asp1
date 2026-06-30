#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Validador de entrada para estudos ASP 1 / PowerWorld.

Uso:
    python scripts/validate_input.py --input caminho/entrada_estudo.yaml

Saída:
    JSON com:
    - valid
    - errors
    - warnings
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from utils import as_list, is_empty


try:
    import yaml
except ImportError:
    yaml = None


VALID_BUS_TYPES = {"Slack", "PV", "PQ"}
VALID_STATUS = {"aberto", "fechado", "open", "closed", True, False}
VALID_LOAD_MODELS = {
    "potencia_constante",
    "corrente_constante",
    "impedancia_constante",
    "zip",
}
VALID_SHUNT_TYPES = {"capacitor", "reator", "shunt_generico"}


def load_file(path: Path) -> dict:
    if not path.exists():
        raise FileNotFoundError(f"Arquivo não encontrado: {path}")

    text = path.read_text(encoding="utf-8")

    if path.suffix.lower() == ".json":
        return json.loads(text)

    if yaml is None:
        raise RuntimeError(
            "PyYAML não está instalado. Instale com: pip install pyyaml"
        )

    data = yaml.safe_load(text)
    if data is None:
        return {}

    if not isinstance(data, dict):
        raise ValueError("O arquivo de entrada deve conter um objeto YAML/JSON.")

    return data


def add_error(errors: list[str], message: str) -> None:
    errors.append(message)


def add_warning(warnings: list[str], message: str) -> None:
    warnings.append(message)


def get_declared_buses(data: dict) -> set[int]:
    buses = set()

    for bus in as_list(data.get("barras")):
        if isinstance(bus, dict) and not is_empty(bus.get("numero")):
            try:
                buses.add(int(bus["numero"]))
            except (ValueError, TypeError):
                pass

    return buses


def validate_top_level(data: dict, errors: list[str], warnings: list[str]) -> None:
    required = ["estudo", "caso_base", "barras"]

    for key in required:
        if key not in data:
            add_error(errors, f"Campo obrigatório ausente: {key}")

    estudo = data.get("estudo", {})
    if isinstance(estudo, dict):
        if is_empty(estudo.get("nome")):
            add_warning(warnings, "Nome do estudo não informado.")

        if is_empty(estudo.get("base_mva")):
            add_warning(
                warnings,
                "Base MVA não informada. Para tarefas do PowerWorld, normalmente usar 100 MVA.",
            )

        if is_empty(estudo.get("sistema_unidades")):
            add_warning(warnings, "Sistema de unidades não informado.")


def validate_buses(data: dict, errors: list[str], warnings: list[str]) -> None:
    buses = as_list(data.get("barras"))

    if not buses:
        add_error(errors, "Nenhuma barra declarada.")
        return

    slack_count = 0
    bus_numbers = set()

    for i, bus in enumerate(buses, start=1):
        if not isinstance(bus, dict):
            add_error(errors, f"Barra #{i} inválida: deve ser um objeto.")
            continue

        number = bus.get("numero")
        bus_type = bus.get("tipo")

        if is_empty(number):
            add_error(errors, f"Barra #{i} sem número.")
        else:
            try:
                number = int(number)
                if number in bus_numbers:
                    add_error(errors, f"Barra duplicada: {number}")
                bus_numbers.add(number)
            except (ValueError, TypeError):
                add_error(errors, f"Número de barra inválido: {bus.get('numero')}")

        if is_empty(bus_type):
            add_error(errors, f"Barra {bus.get('numero')} sem tipo.")
        elif bus_type not in VALID_BUS_TYPES:
            add_error(
                errors,
                f"Tipo inválido na barra {bus.get('numero')}: {bus_type}. Use Slack, PV ou PQ.",
            )

        if bus_type == "Slack":
            slack_count += 1
            if is_empty(bus.get("v_pu")):
                add_error(errors, f"Barra Slack {bus.get('numero')} sem v_pu.")
            if is_empty(bus.get("angulo_graus")):
                add_warning(
                    warnings,
                    f"Barra Slack {bus.get('numero')} sem ângulo. Normalmente usar 0 grau.",
                )

        if bus_type == "PV":
            if is_empty(bus.get("v_pu")):
                add_warning(warnings, f"Barra PV {bus.get('numero')} sem v_pu.")

    if slack_count == 0:
        add_error(errors, "Nenhuma barra Slack declarada.")
    elif slack_count > 1:
        add_error(errors, f"Foram declaradas {slack_count} barras Slack. Deve existir apenas uma.")


def validate_bus_references(data: dict, errors: list[str]) -> None:
    declared_buses = get_declared_buses(data)

    def check_ref(section: str, item: dict, field: str, label: str) -> None:
        value = item.get(field)
        if is_empty(value):
            return
        try:
            bus = int(value)
        except (ValueError, TypeError):
            add_error(errors, f"{section} {label}: barra inválida em `{field}` = {value}")
            return
        if bus not in declared_buses:
            add_error(errors, f"{section} {label}: barra {bus} não foi declarada.")

    single_bus_sections = [
        ("geradores", "Gerador"),
        ("cargas", "Carga"),
        ("shunts", "Shunt"),
        ("compensadores_sincronos", "Compensador síncrono"),
        ("geracao_distribuida", "GD"),
    ]
    for section, label in single_bus_sections:
        for item in as_list(data.get(section)):
            if isinstance(item, dict) and not is_empty(item.get("id")):
                check_ref(label, item, "barra", item.get("id"))

    two_bus_sections = [
        ("ramos", "Ramo"),
        ("transformadores", "Transformador"),
    ]
    for section, label in two_bus_sections:
        for item in as_list(data.get(section)):
            if isinstance(item, dict) and not is_empty(item.get("id")):
                check_ref(label, item, "de", item.get("id"))
                check_ref(label, item, "para", item.get("id"))


def validate_generators(data: dict, errors: list[str], warnings: list[str]) -> None:
    for gen in as_list(data.get("geradores")):
        if not isinstance(gen, dict) or is_empty(gen.get("id")):
            continue

        gid = gen.get("id")

        if is_empty(gen.get("barra")):
            add_error(errors, f"Gerador {gid} sem barra.")

        if is_empty(gen.get("pg_mw")):
            add_warning(warnings, f"Gerador {gid} sem Pg MW.")

        if is_empty(gen.get("v_setpoint_pu")):
            add_warning(warnings, f"Gerador {gid} sem setpoint de tensão.")

        if not is_empty(gen.get("status")) and gen.get("status") not in VALID_STATUS:
            add_warning(warnings, f"Gerador {gid} com status não padronizado: {gen.get('status')}")


def validate_loads(data: dict, errors: list[str], warnings: list[str]) -> None:
    for load in as_list(data.get("cargas")):
        if not isinstance(load, dict) or is_empty(load.get("id")):
            continue

        lid = load.get("id")

        if is_empty(load.get("barra")):
            add_error(errors, f"Carga {lid} sem barra.")

        if is_empty(load.get("pl_mw")):
            add_error(errors, f"Carga {lid} sem potência ativa Pl MW.")

        if is_empty(load.get("ql_mvar")):
            add_error(errors, f"Carga {lid} sem potência reativa Ql MVAr.")

        model = load.get("modelo_carga", {})
        if isinstance(model, dict):
            model_type = model.get("tipo")

            if is_empty(model_type):
                add_warning(warnings, f"Carga {lid} sem modelo de carga.")
            elif model_type not in VALID_LOAD_MODELS:
                add_error(errors, f"Carga {lid} com modelo inválido: {model_type}")

            if model_type == "zip":
                p_sum = sum(
                    float(model.get(k) or 0)
                    for k in [
                        "p_constante_percent",
                        "p_corrente_percent",
                        "p_impedancia_percent",
                    ]
                )
                q_sum = sum(
                    float(model.get(k) or 0)
                    for k in [
                        "q_constante_percent",
                        "q_corrente_percent",
                        "q_impedancia_percent",
                    ]
                )

                if abs(p_sum - 100) > 1e-6:
                    add_error(errors, f"Carga {lid}: parcelas ZIP de P somam {p_sum}%, não 100%.")

                if abs(q_sum - 100) > 1e-6:
                    add_error(errors, f"Carga {lid}: parcelas ZIP de Q somam {q_sum}%, não 100%.")


def validate_branches(data: dict, errors: list[str], warnings: list[str]) -> None:
    for branch in as_list(data.get("ramos")):
        if not isinstance(branch, dict) or is_empty(branch.get("id")):
            continue

        bid = branch.get("id")

        if is_empty(branch.get("de")):
            add_error(errors, f"Ramo {bid} sem barra de origem.")
        if is_empty(branch.get("para")):
            add_error(errors, f"Ramo {bid} sem barra de destino.")
        if is_empty(branch.get("r_pu")):
            add_error(errors, f"Ramo {bid} sem resistência r_pu.")
        if is_empty(branch.get("x_pu")):
            add_error(errors, f"Ramo {bid} sem reatância x_pu.")

        if is_empty(branch.get("limite_mva")):
            add_warning(
                warnings,
                f"Ramo {bid} sem limite_mva. O carregamento percentual pode não ser avaliado.",
            )


def validate_transformers(data: dict, errors: list[str], warnings: list[str]) -> None:
    for trafo in as_list(data.get("transformadores")):
        if not isinstance(trafo, dict) or is_empty(trafo.get("id")):
            continue

        tid = trafo.get("id")

        for field in ["de", "para", "r_pu", "x_pu"]:
            if is_empty(trafo.get(field)):
                add_error(errors, f"Transformador {tid} sem campo obrigatório: {field}")

        if is_empty(trafo.get("tensao_de_kv")):
            add_warning(warnings, f"Transformador {tid} sem tensão nominal do lado `de`.")

        if is_empty(trafo.get("tensao_para_kv")):
            add_warning(warnings, f"Transformador {tid} sem tensão nominal do lado `para`.")

        if is_empty(trafo.get("tap")):
            add_warning(warnings, f"Transformador {tid} sem tap. Normalmente usar 1.0.")

        if trafo.get("controle_automatico") is True:
            required = ["barra_controlada", "v_alvo_pu", "v_min_pu", "v_max_pu"]
            for field in required:
                if is_empty(trafo.get(field)):
                    add_error(errors, f"Transformador {tid} com CDC/LTC ativo, mas sem {field}.")


def validate_shunts(data: dict, errors: list[str], warnings: list[str]) -> None:
    for shunt in as_list(data.get("shunts")):
        if not isinstance(shunt, dict) or is_empty(shunt.get("id")):
            continue

        sid = shunt.get("id")
        stype = shunt.get("tipo")

        if is_empty(shunt.get("barra")):
            add_error(errors, f"Shunt {sid} sem barra.")

        if is_empty(stype):
            add_error(errors, f"Shunt {sid} sem tipo.")
        elif stype not in VALID_SHUNT_TYPES:
            add_error(errors, f"Shunt {sid} com tipo inválido: {stype}")

        if is_empty(shunt.get("q_mvar")):
            add_error(errors, f"Shunt {sid} sem q_mvar.")

        if not is_empty(shunt.get("status")) and shunt.get("status") not in VALID_STATUS:
            add_warning(warnings, f"Shunt {sid} com status não padronizado: {shunt.get('status')}")


def validate_compensators(data: dict, errors: list[str], warnings: list[str]) -> None:
    for comp in as_list(data.get("compensadores_sincronos")):
        if not isinstance(comp, dict) or is_empty(comp.get("id")):
            continue

        cid = comp.get("id")

        if is_empty(comp.get("barra")):
            add_error(errors, f"Compensador síncrono {cid} sem barra.")

        if is_empty(comp.get("qmin_mvar")):
            add_error(errors, f"Compensador síncrono {cid} sem qmin_mvar.")

        if is_empty(comp.get("qmax_mvar")):
            add_error(errors, f"Compensador síncrono {cid} sem qmax_mvar.")

        if is_empty(comp.get("v_setpoint_pu")):
            add_warning(warnings, f"Compensador síncrono {cid} sem v_setpoint_pu.")


def validate_gd(data: dict, errors: list[str], warnings: list[str]) -> None:
    for gd in as_list(data.get("geracao_distribuida")):
        if not isinstance(gd, dict) or is_empty(gd.get("id")):
            continue

        gid = gd.get("id")

        if is_empty(gd.get("barra")):
            add_error(errors, f"GD {gid} sem barra.")

        if gd.get("status") in {"fechado", "closed", True}:
            if is_empty(gd.get("pg_mw")):
                add_error(errors, f"GD {gid} ligada, mas sem pg_mw.")
            if is_empty(gd.get("qg_mvar")) and is_empty(gd.get("fator_potencia")):
                add_warning(warnings, f"GD {gid} ligada sem qg_mvar ou fator de potência.")


def validate_scenarios(data: dict, errors: list[str], warnings: list[str]) -> None:
    scenarios = as_list(data.get("cenarios"))

    if not scenarios:
        add_warning(warnings, "Nenhum cenário declarado além do caso base.")
        return

    names = set()

    for i, scenario in enumerate(scenarios, start=1):
        if not isinstance(scenario, dict):
            add_error(errors, f"Cenário #{i} inválido.")
            continue

        name = scenario.get("nome")

        if is_empty(name):
            add_warning(warnings, f"Cenário #{i} sem nome.")
        else:
            if name in names:
                add_error(errors, f"Cenário duplicado: {name}")
            names.add(name)

        if "alteracoes" not in scenario:
            add_warning(warnings, f"Cenário {name or i} sem bloco `alteracoes`.")

        if "saidas" not in scenario:
            add_warning(warnings, f"Cenário {name or i} sem bloco `saidas`.")


def validate(data: dict) -> dict:
    errors: list[str] = []
    warnings: list[str] = []

    validate_top_level(data, errors, warnings)
    validate_buses(data, errors, warnings)
    validate_bus_references(data, errors)
    validate_generators(data, errors, warnings)
    validate_loads(data, errors, warnings)
    validate_branches(data, errors, warnings)
    validate_transformers(data, errors, warnings)
    validate_shunts(data, errors, warnings)
    validate_compensators(data, errors, warnings)
    validate_gd(data, errors, warnings)
    validate_scenarios(data, errors, warnings)

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Valida entrada YAML/JSON de estudo ASP 1 para PowerWorld."
    )
    parser.add_argument("--input", "-i", required=True, help="Arquivo YAML/JSON de entrada.")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Trata warnings como falha.",
    )
    parser.add_argument(
        "--pretty",
        action="store_true",
        help="Imprime JSON formatado.",
    )

    args = parser.parse_args()

    try:
        data = load_file(Path(args.input))
        result = validate(data)

        if args.strict and result["warnings"]:
            result["valid"] = False

        if args.pretty:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print(json.dumps(result, ensure_ascii=False))

        return 0 if result["valid"] else 1

    except Exception as exc:
        error_result = {
            "valid": False,
            "errors": [str(exc)],
            "warnings": [],
        }
        print(json.dumps(error_result, ensure_ascii=False, indent=2))
        return 1


if __name__ == "__main__":
    sys.exit(main())