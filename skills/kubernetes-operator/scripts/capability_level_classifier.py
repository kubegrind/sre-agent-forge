#!/usr/bin/env python3
"""Operator capability-level classifier (OperatorHub's 5-level model).

Stdlib only. Levels are cumulative - each level requires all criteria of
the levels below it. Pass which capabilities the operator actually has;
the script reports the highest level fully satisfied and what's missing
for the next one.

Usage:
  python capability_level_classifier.py \
      --seamless-upgrades --backup-restore --failure-recovery \
      --metrics --alerts
"""

import argparse

LEVELS = [
    {
        "level": 1,
        "name": "Basic Install",
        "criteria": {
            "automated_install": "Operator automates application provisioning and configuration via CRD/API",
        },
    },
    {
        "level": 2,
        "name": "Seamless Upgrades",
        "criteria": {
            "seamless_upgrades": "Operator automates patch and minor version upgrades",
        },
    },
    {
        "level": 3,
        "name": "Full Lifecycle",
        "criteria": {
            "backup_restore": "Operator supports application backup and restore",
            "failure_recovery": "Operator handles failure recovery / self-healing",
            "storage_lifecycle": "Operator manages storage lifecycle (resize, scale volumes)",
        },
    },
    {
        "level": 4,
        "name": "Deep Insights",
        "criteria": {
            "metrics": "Operator exposes application metrics",
            "alerts": "Operator ships alerting rules for common failure modes",
            "log_processing": "Operator handles or forwards application logs",
        },
    },
    {
        "level": 5,
        "name": "Auto Pilot",
        "criteria": {
            "auto_scaling": "Operator auto-scales the application based on load",
            "auto_healing": "Operator auto-detects and remediates degraded state without human input",
            "auto_tuning": "Operator auto-tunes configuration based on observed workload",
        },
    },
]


def build_flag_name(key: str) -> str:
    return "--" + key.replace("_", "-")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    # automated_install assumed true for any operator that exists at all (Level 1 is the floor)
    for lvl in LEVELS:
        for key in lvl["criteria"]:
            if key == "automated_install":
                continue
            parser.add_argument(build_flag_name(key), action="store_true", help=lvl["criteria"][key])
    args = parser.parse_args()
    have = vars(args)
    have["automated_install"] = True  # floor assumption: this classifier assumes a working operator exists

    highest_satisfied = 1
    print("Capability level assessment (cumulative - each level requires all criteria below it)")
    print()

    for lvl in LEVELS:
        missing = [desc for key, desc in lvl["criteria"].items() if not have.get(key)]
        satisfied = len(missing) == 0
        status = "SATISFIED" if satisfied else "NOT MET"
        print(f"Level {lvl['level']} - {lvl['name']}: {status}")
        for key, desc in lvl["criteria"].items():
            mark = "x" if have.get(key) else " "
            print(f"  [{mark}] {desc}")
        if satisfied and lvl["level"] == highest_satisfied + (1 if lvl["level"] > 1 else 0):
            pass
        print()

    # Highest level is the highest N where levels 1..N are all satisfied (cumulative)
    for lvl in LEVELS:
        missing = [desc for key, desc in lvl["criteria"].items() if not have.get(key)]
        if missing:
            break
        highest_satisfied = lvl["level"]

    result_level = LEVELS[highest_satisfied - 1]
    print(f"Result: Level {result_level['level']} - {result_level['name']}")

    if highest_satisfied < 5:
        next_lvl = LEVELS[highest_satisfied]
        missing = [desc for key, desc in next_lvl["criteria"].items() if not have.get(key)]
        print(f"To reach Level {next_lvl['level']} ({next_lvl['name']}), still needed:")
        for desc in missing:
            print(f"  - {desc}")


if __name__ == "__main__":
    main()
