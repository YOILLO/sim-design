#!/usr/bin/env python3
"""
Основной файл для методологии Platform-Based Design (PBD)
Использует универсальный симулятор из sim.py
"""

import sys
import os

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from sim import Task, Developer, ProjectSimulator, SchedulingStrategy, TaskType


def create_pbd_tasks():
    """Создает задачи для PBD методологии"""
    PLATFORMS = {
        "Core": ["REQ-1", "REQ-2", "DES-1", "DES-2", "DES-3", "DES-4", "DES-5",
                 "DEPLOY-1", "DEPLOY-2", "DEPLOY-3"],
        "MazeGenerator": ["IMP-1.1.1", "IMP-1.1.2", "IMP-1.1.3", "IMP-1.1.4",
                          "IMP-1.2.1", "IMP-1.2.2", "IMP-1.2.3", "IMP-7.1.1",
                          "TEST-1.1"],
        "MotionAlgorithms": ["IMP-2.1.1", "IMP-2.1.2", "IMP-2.2.1", "IMP-2.2.2", "IMP-2.2.3",
                             "TEST-2.1", "TEST-2.2"],
        "Visualization": ["IMP-3.1.1", "IMP-3.1.2", "IMP-3.1.3", "IMP-7.1.2",
                          "TEST-3.1"],
        "GUI": ["IMP-4.1.1", "IMP-4.1.2", "IMP-4.1.3",
                "TEST-4.1"],
        "Hardware": ["IMP-5.1.1", "IMP-5.1.2", "IMP-5.2.1",
                     "TEST-5.1"],
        "Integration": ["IMP-6.1.1", "IMP-6.1.2",
                        "TEST-7.1", "TEST-INT", "TEST-SYS"]
    }

    task_definitions = [
        # Core платформа
        {"id": "REQ-1", "name": "Анализ функциональных требований", "hours": 20, "priority": 1, "dependencies": [],
         "category": "Документация"},
        {"id": "REQ-2", "name": "Анализ нефункциональных требований", "hours": 15, "priority": 1,
         "dependencies": ["REQ-1"], "category": "Документация"},
        {"id": "DES-1", "name": "Архитектура системы генерации лабиринтов", "hours": 20, "priority": 1,
         "dependencies": ["REQ-2"], "category": "Документация"},
        {"id": "DES-2", "name": "Проектирование алгоритмов движения", "hours": 25, "priority": 1,
         "dependencies": ["REQ-2"], "category": "Документация"},
        {"id": "DES-3", "name": "Дизайн системы визуализации", "hours": 18, "priority": 1, "dependencies": ["REQ-2"],
         "category": "Документация"},
        {"id": "DES-4", "name": "Проектирование GUI", "hours": 15, "priority": 1, "dependencies": ["REQ-2"],
         "category": "Документация"},
        {"id": "DES-5", "name": "Аппаратная архитектура робота", "hours": 25, "priority": 1, "dependencies": ["REQ-2"],
         "category": "Документация"},

        # MazeGenerator платформа
        {"id": "IMP-1.1.1", "name": "Ядро генератора ортогональных лабиринтов", "hours": 35, "priority": 1,
         "dependencies": ["DES-1"], "category": "Программное обеспечение"},
        {"id": "IMP-1.1.2", "name": "Поддержка шестиугольных лабиринтов", "hours": 25, "priority": 1,
         "dependencies": ["IMP-1.1.1"], "category": "Программное обеспечение"},
        {"id": "IMP-1.1.3", "name": "Интеграция параметра 'Размер'", "hours": 10, "priority": 1,
         "dependencies": ["IMP-1.1.1", "IMP-1.1.2"], "category": "Программное обеспечение"},
        {"id": "IMP-1.1.4", "name": "Реализация параметра 'Сложность'", "hours": 15, "priority": 1,
         "dependencies": ["IMP-1.1.1", "IMP-1.1.2"], "category": "Программное обеспечение"},
        {"id": "IMP-1.2.1", "name": "Парсер JSON для загрузки лабиринтов", "hours": 15, "priority": 2,
         "dependencies": ["IMP-1.1.3"], "category": "Программное обеспечение"},
        {"id": "IMP-1.2.2", "name": "Парсер CSV для загрузки лабиринтов", "hours": 12, "priority": 2,
         "dependencies": ["IMP-1.1.3"], "category": "Программное обеспечение"},
        {"id": "IMP-1.2.3", "name": "Валидация загружаемых лабиринтов", "hours": 15, "priority": 2,
         "dependencies": ["IMP-1.2.1", "IMP-1.2.2"], "category": "Программное обеспечение"},
        {"id": "IMP-7.1.1", "name": "Оптимизация генератора лабиринтов", "hours": 25, "priority": 1,
         "dependencies": ["IMP-1.1.1", "IMP-1.1.2", "IMP-1.1.3"], "category": "Программное обеспечение"},

        # MotionAlgorithms платформа
        {"id": "IMP-2.1.1", "name": "Алгоритм A* для ортогональных лабиринтов", "hours": 20, "priority": 1,
         "dependencies": ["DES-2", "IMP-1.1.1", "IMP-1.1.3"], "category": "Программное обеспечение"},
        {"id": "IMP-2.1.2", "name": "Алгоритм A* для шестиугольных лабиринтов", "hours": 15, "priority": 1,
         "dependencies": ["DES-2", "IMP-1.1.2", "IMP-1.1.3"], "category": "Программное обеспечение"},
        {"id": "IMP-2.2.1", "name": "Модель неизвестной карты для лидара", "hours": 35, "priority": 1,
         "dependencies": ["DES-2", "IMP-5.1.1"], "category": "Программное обеспечение"},
        {"id": "IMP-2.2.2", "name": "Алгоритм картографирования (Flood Fill)", "hours": 30, "priority": 1,
         "dependencies": ["IMP-2.2.1"], "category": "Программное обеспечение"},
        {"id": "IMP-2.2.3", "name": "Интеграция с моделью робота", "hours": 15, "priority": 1,
         "dependencies": ["IMP-2.1.1", "IMP-2.1.2", "IMP-2.2.2", "IMP-5.1.1"], "category": "Программное обеспечение"},

        # Visualization платформа
        {"id": "IMP-3.1.1", "name": "Рендерер лабиринта", "hours": 30, "priority": 1,
         "dependencies": ["DES-3", "IMP-1.1.1", "IMP-1.1.2", "IMP-1.1.3", "IMP-1.2.3"],
         "category": "Программное обеспечение"},
        {"id": "IMP-3.1.2", "name": "Визуализация пути робота", "hours": 20, "priority": 1,
         "dependencies": ["IMP-2.1.1", "IMP-2.1.2", "IMP-2.2.3", "IMP-3.1.1"], "category": "Программное обеспечение"},
        {"id": "IMP-3.1.3", "name": "Анимация движения с регулируемой скоростью", "hours": 25, "priority": 1,
         "dependencies": ["IMP-3.1.2"], "category": "Программное обеспечение"},
        {"id": "IMP-7.1.2", "name": "Оптимизация рендеринга (30 FPS)", "hours": 30, "priority": 1,
         "dependencies": ["IMP-3.1.3", "IMP-5.2.1"], "category": "Программное обеспечение"},

        # GUI платформа
        {"id": "IMP-4.1.1", "name": "Каркас приложения", "hours": 20, "priority": 1, "dependencies": ["DES-4"],
         "category": "Программное обеспечение"},
        {"id": "IMP-4.1.2", "name": "Панель управления симуляцией", "hours": 15, "priority": 1,
         "dependencies": ["IMP-3.1.3", "IMP-2.1.1", "IMP-2.2.3"], "category": "Программное обеспечение"},
        {"id": "IMP-4.1.3", "name": "Панель параметров лабиринта", "hours": 20, "priority": 1,
         "dependencies": ["IMP-1.1.3", "IMP-1.1.4", "IMP-1.2.3", "IMP-2.1.1", "IMP-2.2.2"],
         "category": "Программное обеспечение"},

        # Hardware платформа
        {"id": "IMP-5.1.1", "name": "Моделирование лидара", "hours": 30, "priority": 1, "dependencies": ["DES-5"],
         "category": "Электроника"},
        {"id": "IMP-5.1.2", "name": "Моделирование омниплатформы", "hours": 35, "priority": 1,
         "dependencies": ["DES-5"], "category": "Механика"},
        {"id": "IMP-5.2.1", "name": "Связь GUI-робот (WebSockets)", "hours": 25, "priority": 1,
         "dependencies": ["IMP-2.1.1", "IMP-2.2.2", "IMP-5.1.1", "IMP-5.1.2"], "category": "Электроника"},

        # Integration платформа
        {"id": "IMP-6.1.1", "name": "Интеграция с виртуальным роботом", "hours": 15, "priority": 1,
         "dependencies": ["IMP-3.1.3", "IMP-5.1.1", "IMP-5.1.2"], "category": "Тестирование"},
        {"id": "IMP-6.1.2", "name": "API для физического робота", "hours": 35, "priority": 1,
         "dependencies": ["IMP-5.2.1"], "category": "Тестирование"},

        # Тестовые задачи
        {"id": "TEST-1.1", "name": "Тестирование генератора лабиринтов", "hours": 30, "priority": 1,
         "dependencies": ["IMP-1.1.4", "IMP-1.2.3"],
         "category": "Тестирование", "test_failure_rate": 0.3, "rework_targets": ["IMP-1.1.1"]},
        {"id": "TEST-2.1", "name": "Тестирование алгоритмов A*", "hours": 25, "priority": 1,
         "dependencies": ["IMP-2.1.2", "IMP-2.2.3"],
         "category": "Тестирование", "test_failure_rate": 0.3, "rework_targets": ["IMP-2.1.1"]},
        {"id": "TEST-2.2", "name": "Тестирование алгоритмов картографирования", "hours": 30, "priority": 1,
         "dependencies": ["IMP-2.2.3", "IMP-6.1.1"],
         "category": "Тестирование", "test_failure_rate": 0.4, "rework_targets": ["IMP-2.2.1"]},
        {"id": "TEST-3.1", "name": "Тестирование симуляции и визуализации", "hours": 35, "priority": 1,
         "dependencies": ["IMP-3.1.3", "IMP-6.1.1"],
         "category": "Тестирование", "test_failure_rate": 0.3, "rework_targets": ["IMP-3.1.1"]},
        {"id": "TEST-4.1", "name": "Тестирование пользовательского интерфейса", "hours": 25, "priority": 1,
         "dependencies": ["IMP-4.1.3", "IMP-6.1.1"],
         "category": "Тестирование", "test_failure_rate": 0.2, "rework_targets": ["IMP-4.1.1"]},
        {"id": "TEST-5.1", "name": "Тестирование физической реализации", "hours": 40, "priority": 1,
         "dependencies": ["IMP-5.2.1", "IMP-6.1.2"],
         "category": "Тестирование", "test_failure_rate": 0.4, "rework_targets": ["IMP-5.1.1"]},
        {"id": "TEST-7.1", "name": "Тестирование производительности", "hours": 35, "priority": 1,
         "dependencies": ["IMP-7.1.1", "IMP-7.1.2"],
         "category": "Тестирование", "test_failure_rate": 0.3, "rework_targets": ["IMP-7.1.1"]},
        {"id": "TEST-INT", "name": "Интеграционное тестирование", "hours": 50, "priority": 1,
         "dependencies": ["TEST-1.1", "TEST-2.1", "TEST-3.1", "TEST-4.1", "TEST-5.1"],
         "category": "Тестирование"},
        {"id": "TEST-SYS", "name": "Системное тестирование", "hours": 40, "priority": 1, "dependencies": ["TEST-INT"],
         "category": "Тестирование"},

        # Внедрение (Core платформа)
        {"id": "DEPLOY-1", "name": "Подготовка финальной документации", "hours": 25, "priority": 1,
         "dependencies": ["TEST-SYS"], "category": "Документация"},
        {"id": "DEPLOY-2", "name": "Развертывание на целевой платформе", "hours": 20, "priority": 1,
         "dependencies": ["DEPLOY-1"], "category": "Внедрение"},
        {"id": "DEPLOY-3", "name": "Приемочные испытания", "hours": 15, "priority": 1, "dependencies": ["DEPLOY-2"],
         "category": "Тестирование"},
    ]

    tasks = []
    for task_def in task_definitions:
        platform = "Core"
        for plat_name, task_ids in PLATFORMS.items():
            if task_def["id"] in task_ids:
                platform = plat_name
                break

        task_type = TaskType.REGULAR
        if task_def["id"].startswith("TEST"):
            task_type = TaskType.TESTING

        task = Task(
            task_id=task_def["id"],
            name=task_def["name"],
            hours=task_def["hours"],
            priority=task_def["priority"],
            dependencies=task_def["dependencies"],
            category=task_def["category"],
            platform=platform,
            task_type=task_type,
            test_failure_rate=task_def.get("test_failure_rate", 0.0),
            rework_targets=task_def.get("rework_targets", [])
        )
        tasks.append(task)

    return tasks


def create_pbd_developers():
    """Создает разработчиков для PBD методологии"""
    developers = [
        Developer(1, "Инженер", ["Hardware", "Integration"]),
        Developer(2, "Разработчик ПО",
                  ["MazeGenerator", "MotionAlgorithms", "Visualization", "GUI", "Core", "Integration"]),
        Developer(3, "Системный инженер",
                  ["MazeGenerator", "MotionAlgorithms", "Visualization", "GUI", "Core", "Integration"]),
    ]

    return developers


def main():
    """Основная функция для запуска PBD симуляции"""
    print("=" * 80)
    print("СИМУЛЯЦИЯ ПРОЕКТА: Platform-Based Design (PBD)")
    print("=" * 80)

    tasks = create_pbd_tasks()
    developers = create_pbd_developers()

    simulator = ProjectSimulator(
        tasks=tasks,
        developers=developers,
        scheduling_strategy=SchedulingStrategy.PLATFORM_BASED,
        max_testing_tasks=2,
        has_platforms=True,
        enable_dynamic_metrics=True,  # Включаем динамическую корректировку метрик
        apply_research_corrections=True  # Применяем корректировки на основе исследований
    )

    print("\nЗапуск симуляции...")
    total_time = simulator.simulate()

    print("\n" + "=" * 80)
    print("РЕЗУЛЬТАТЫ СИМУЛЯЦИИ")
    print("=" * 80)
    print(simulator.get_report())

    print("\nПостроение графиков...")
    simulator.plot_workload(show_platforms=True)

    return total_time


if __name__ == "__main__":
    main()
