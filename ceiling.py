"""Ориентир для одной прямоугольной комнаты с периметром до 80 м включительно. Работает без сети и зависимостей."""
import argparse
import json
from pathlib import Path

VERSION = "sochi-2026-12-27"
MAX_PERIMETER_CM = 8000
FIELDS = {"length_cm", "width_cm", "install_chandelier"}


def estimate(room):
    """Return a cost breakdown in integer kopecks. See README.md."""
    if type(room) is not dict or set(room) != FIELDS:
        raise ValueError("Нужны только length_cm, width_cm, install_chandelier")
    length, width = room["length_cm"], room["width_cm"]
    install = room["install_chandelier"]
    if any(type(x) is not int or x < 1 for x in (length, width)):
        raise ValueError("Стороны задаются положительными целыми сантиметрами")
    if type(install) is not bool:
        raise ValueError("install_chandelier принимает только true или false")

    perimeter = 2 * (length + width)
    if perimeter > MAX_PERIMETER_CM:
        raise ValueError(
            "Периметр больше 80 м. Нужен индивидуальный расчёт. "
            "Уточните, действует ли акция на монтаж профиля и каковы её условия."
        )

    history = json.loads(Path(__file__).with_name("tariffs.json").read_text(encoding="utf-8"))
    tariff, = [v for v in history["versions"] if v["id"] == VERSION]
    rate = tariff["published_rub"]
    area = length * width
    corners = 4

    def surface(rub_per_m2):
        # см² × руб/м² / 100 = копейки. Полкопейки округляем вверх.
        return (area * rub_per_m2 + 50) // 100

    materials = {"fabric": surface(rate["fabric_m2"]),
                 "profile": perimeter * rate["profile_m"]}
    labor = {"fabric_install": surface(rate["fabric_install_m2"]),
             "profile_install": perimeter * rate["profile_install_m"],
             "corners": corners * rate["corner"] * 100,
             "chandelier": tariff["derived_rub"]["one_customer_chandelier"] * 100 if install else 0}
    subtotal = sum(materials.values()) + sum(labor.values())
    minimum = rate["minimum"] * 100
    return {
        "version": VERSION, "checked": tariff["checked"], "source": tariff["source"],
        "room": dict(room), "area_cm2": area, "perimeter_cm": perimeter, "corners": corners,
        "kopecks": {
            "materials": materials, "labor": labor,
            "materials_total": sum(materials.values()), "labor_total": sum(labor.values()),
            "subtotal": subtotal, "minimum": minimum,
            "minimum_adjustment": max(0, minimum - subtotal), "total": max(subtotal, minimum)
        },
        "note": "Предварительный расчёт. Не оферта. Нужен замер." +
                (" Монтаж одной люстры оценён по разнице примеров." if install else "")
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("length_cm", type=int)
    parser.add_argument("width_cm", type=int)
    parser.add_argument("--chandelier", action="store_true", help="монтаж одной люстры заказчика")
    parser.add_argument("--json", action="store_true", help="вывести JSON вместо отчёта")
    args = parser.parse_args()
    try:
        result = estimate({"length_cm": args.length_cm, "width_cm": args.width_cm,
                           "install_chandelier": args.chandelier})
    except ValueError as error:
        parser.error(str(error))
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    def rub(value):
        whole = f"{value // 100:,}".replace(",", " ")
        return f"{whole},{value % 100:02d} ₽"

    k = result["kopecks"]
    print(f"Ориентир {rub(k['total'])} · тарифы проверены {result['checked']}")
    print(f"{result['area_cm2']/10000:.4f} м² · {result['perimeter_cm']/100:.2f} м · 4 угла")
    print("Материалы", rub(k["materials_total"]), "· работы", rub(k["labor_total"]))
    for group, labels in [("materials", {"fabric": "Полотно", "profile": "Профиль"}),
                          ("labor", {"fabric_install": "Монтаж полотна",
                                     "profile_install": "Монтаж профиля",
                                     "corners": "Углы", "chandelier": "Монтаж люстры"})]:
        for key, label in labels.items():
            print(label, rub(k[group][key]))
    print("До минимума", rub(k["subtotal"]), "· минимум", rub(k["minimum"]),
          "· доплата до минимума", rub(k["minimum_adjustment"]))
    print(result["note"])
    print(result["source"])


if __name__ == "__main__":
    main()
