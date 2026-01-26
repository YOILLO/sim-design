#!/usr/bin/env python3
"""
Основной файл для методологии Model-Based Design (MBD)
Использует универсальный симулятор из sim.py
"""

import sys
import os

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from sim import Task, Developer, ProjectSimulator, Model, SchedulingStrategy, TaskType


def create_models():
    """Создает модели для MBD методологии"""
    models = [
        Model("MazeGeneration", "Основные", ["TEST-1.1"]),
        Model("PathPlanning", "Основные", ["TEST-2.1", "TEST-2.2"]),
        Model("Simulation", "Основные", ["TEST-3.1"]),
        Model("UserInterface", "Вспомогательные", ["TEST-4.1"]),
        Model("HardwareIntegration", "Основные", ["TEST-5.1"]),
        Model("SystemIntegration", "Системные", ["TEST-INT", "TEST-SYS"]),
        Model("Performance", "Оптимизация", ["TEST-7.1"]),
    ]

    return models


def create_mbd_tasks():
    """Создает задачи для MBD методологии"""
    tasks = [
        # Анализ требований
        Task("REQ-1", "Анализ функциональных требований", 20, 1, [], "Документация", model_id="SystemDesign"),
        Task("REQ-2", "Анализ нефункциональных требований", 15, 1, ["REQ-1"], "Документация", model_id="SystemDesign"),

        # Модель MazeGeneration
        Task("DES-1", "Архитектура системы генерации лабиринтов", 20, 1, ["REQ-2"], "Документация",
             model_id="MazeGeneration", task_type=TaskType.MODEL),

        Task("IMP-1.1.1", "Ядро генератора ортогональных лабиринтов", 35, 1, ["DES-1"], "Программное обеспечение",
             model_id="MazeGeneration", task_type=TaskType.MODEL),
        Task("IMP-1.1.2", "Поддержка шестиугольных лабиринтов", 25, 1, ["IMP-1.1.1"], "Программное обеспечение",
             model_id="MazeGeneration", task_type=TaskType.MODEL),
        Task("IMP-1.1.3", "Интеграция параметра 'Размер'", 10, 1, ["IMP-1.1.1", "IMP-1.1.2"], "Программное обеспечение",
             model_id="MazeGeneration", task_type=TaskType.MODEL),
        Task("IMP-1.1.4", "Реализация параметра 'Сложность'", 15, 1, ["IMP-1.1.1", "IMP-1.1.2"],
             "Программное обеспечение",
             model_id="MazeGeneration", task_type=TaskType.MODEL),

        Task("IMP-1.2.1", "Парсер JSON для загрузки лабиринтов", 15, 2, ["IMP-1.1.3"], "Программное обеспечение",
             model_id="MazeGeneration", task_type=TaskType.MODEL),
        Task("IMP-1.2.2", "Парсер CSV для загрузки лабиринтов", 12, 2, ["IMP-1.1.3"], "Программное обеспечение",
             model_id="MazeGeneration", task_type=TaskType.MODEL),
        Task("IMP-1.2.3", "Валидация загружаемых лабиринтов", 15, 2, ["IMP-1.2.1", "IMP-1.2.2"],
             "Программное обеспечение",
             model_id="MazeGeneration", task_type=TaskType.MODEL),

        Task("TEST-1.1", "Верификация генератора лабиринтов", 30, 1, ["IMP-1.1.4", "IMP-1.2.3"], "Верификация",
             model_id="MazeGeneration", task_type=TaskType.VERIFICATION, test_failure_rate=0.3,
             rework_targets=["IMP-1.1.1"]),

        Task("GEN-1", "Генерация кода для модели MazeGeneration", 20, 1, ["TEST-1.1"], "Генерация кода",
             model_id="MazeGeneration", task_type=TaskType.CODE_GEN),

        # Модель PathPlanning
        Task("DES-2", "Проектирование алгоритмов движения", 25, 1, ["REQ-2"], "Документация",
             model_id="PathPlanning", task_type=TaskType.MODEL),

        Task("IMP-2.1.1", "Алгоритм A* для ортогональных лабиринтов", 20, 1, ["DES-2", "IMP-1.1.1", "IMP-1.1.3"],
             "Программное обеспечение",
             model_id="PathPlanning", task_type=TaskType.MODEL),
        Task("IMP-2.1.2", "Алгоритм A* для шестиугольных лабиринтов", 15, 1, ["DES-2", "IMP-1.1.2", "IMP-1.1.3"],
             "Программное обеспечение",
             model_id="PathPlanning", task_type=TaskType.MODEL),

        Task("IMP-2.2.1", "Модель неизвестной карты для лидара", 35, 1, ["DES-2", "IMP-5.1.1"],
             "Программное обеспечение",
             model_id="PathPlanning", task_type=TaskType.MODEL),
        Task("IMP-2.2.2", "Алгоритм картографирования (Flood Fill)", 30, 1, ["IMP-2.2.1"], "Программное обеспечение",
             model_id="PathPlanning", task_type=TaskType.MODEL),
        Task("IMP-2.2.3", "Интеграция с моделью робота", 15, 1, ["IMP-2.1.1", "IMP-2.1.2", "IMP-2.2.2", "IMP-5.1.1"],
             "Программное обеспечение",
             model_id="PathPlanning", task_type=TaskType.MODEL),

        Task("TEST-2.1", "Верификация алгоритмов A*", 25, 1, ["IMP-2.1.2", "IMP-2.2.3"], "Верификация",
             model_id="PathPlanning", task_type=TaskType.VERIFICATION, test_failure_rate=0.3,
             rework_targets=["IMP-2.1.1"]),
        Task("TEST-2.2", "Верификация алгоритмов картографирования", 30, 1, ["IMP-2.2.3", "IMP-6.1.1"], "Верификация",
             model_id="PathPlanning", task_type=TaskType.VERIFICATION, test_failure_rate=0.4,
             rework_targets=["IMP-2.2.1"]),

        Task("GEN-2", "Генерация кода для модели PathPlanning", 25, 1, ["TEST-2.1", "TEST-2.2"], "Генерация кода",
             model_id="PathPlanning", task_type=TaskType.CODE_GEN),

        # Модель Simulation
        Task("DES-3", "Дизайн системы визуализации", 18, 1, ["REQ-2"], "Документация",
             model_id="Simulation", task_type=TaskType.MODEL),

        Task("IMP-3.1.1", "Рендерер лабиринта", 30, 1, ["DES-3", "IMP-1.1.1", "IMP-1.1.2", "IMP-1.1.3", "IMP-1.2.3"],
             "Программное обеспечение",
             model_id="Simulation", task_type=TaskType.MODEL),
        Task("IMP-3.1.2", "Визуализация пути робота", 20, 1, ["IMP-2.1.1", "IMP-2.1.2", "IMP-2.2.3", "IMP-3.1.1"],
             "Программное обеспечение",
             model_id="Simulation", task_type=TaskType.MODEL),
        Task("IMP-3.1.3", "Анимация движения с регулируемой скоростью", 25, 1, ["IMP-3.1.2"], "Программное обеспечение",
             model_id="Simulation", task_type=TaskType.MODEL),

        Task("TEST-3.1", "Верификация симуляции и визуализации", 35, 1, ["IMP-3.1.3", "IMP-6.1.1"], "Верификация",
             model_id="Simulation", task_type=TaskType.VERIFICATION, test_failure_rate=0.3,
             rework_targets=["IMP-3.1.1"]),

        Task("GEN-3", "Генерация кода для модели Simulation", 20, 1, ["TEST-3.1"], "Генерация кода",
             model_id="Simulation", task_type=TaskType.CODE_GEN),

        # Модель UserInterface
        Task("DES-4", "Проектирование GUI", 15, 1, ["REQ-2"], "Документация",
             model_id="UserInterface", task_type=TaskType.MODEL),

        Task("IMP-4.1.1", "Каркас приложения", 20, 1, ["DES-4"], "Программное обеспечение",
             model_id="UserInterface", task_type=TaskType.MODEL),
        Task("IMP-4.1.2", "Панель управления симуляцией", 15, 1, ["IMP-3.1.3", "IMP-2.1.1", "IMP-2.2.3"],
             "Программное обеспечение",
             model_id="UserInterface", task_type=TaskType.MODEL),
        Task("IMP-4.1.3", "Панель параметров лабиринта", 20, 1,
             ["IMP-1.1.3", "IMP-1.1.4", "IMP-1.2.3", "IMP-2.1.1", "IMP-2.2.2"], "Программное обеспечение",
             model_id="UserInterface", task_type=TaskType.MODEL),

        Task("TEST-4.1", "Верификация пользовательского интерфейса", 25, 1, ["IMP-4.1.3", "IMP-6.1.1"], "Верификация",
             model_id="UserInterface", task_type=TaskType.VERIFICATION, test_failure_rate=0.2,
             rework_targets=["IMP-4.1.1"]),

        Task("GEN-4", "Генерация кода для модели UserInterface", 15, 1, ["TEST-4.1"], "Генерация кода",
             model_id="UserInterface", task_type=TaskType.CODE_GEN),

        # Модель HardwareIntegration
        Task("DES-5", "Аппаратная архитектура робота", 25, 1, ["REQ-2"], "Документация",
             model_id="HardwareIntegration", task_type=TaskType.MODEL),

        Task("IMP-5.1.1", "Моделирование лидара", 30, 1, ["DES-5"], "Электроника",
             model_id="HardwareIntegration", task_type=TaskType.MODEL),
        Task("IMP-5.1.2", "Моделирование омниплатформы", 35, 1, ["DES-5"], "Механика",
             model_id="HardwareIntegration", task_type=TaskType.MODEL),

        Task("IMP-5.2.1", "Связь GUI-робот (WebSockets)", 25, 1, ["IMP-2.1.1", "IMP-2.2.2", "IMP-5.1.1", "IMP-5.1.2"],
             "Электроника",
             model_id="HardwareIntegration", task_type=TaskType.MODEL),

        Task("TEST-5.1", "Верификация физической реализации", 40, 1, ["IMP-5.2.1", "IMP-6.1.2"], "Верификация",
             model_id="HardwareIntegration", task_type=TaskType.VERIFICATION, test_failure_rate=0.4,
             rework_targets=["IMP-5.1.1"]),

        Task("GEN-5", "Генерация кода для модели HardwareIntegration", 25, 1, ["TEST-5.1"], "Генерация кода",
             model_id="HardwareIntegration", task_type=TaskType.CODE_GEN),

        # Модель SystemIntegration
        Task("IMP-6.1.1", "Интеграция с виртуальным роботом", 15, 1, ["IMP-3.1.3", "IMP-5.1.1", "IMP-5.1.2"],
             "Тестирование",
             model_id="SystemIntegration", task_type=TaskType.MODEL),
        Task("IMP-6.1.2", "API для физического робота", 35, 1, ["IMP-5.2.1"], "Тестирование",
             model_id="SystemIntegration", task_type=TaskType.MODEL),

        Task("TEST-INT", "Интеграционное тестирование", 50, 1, ["GEN-1", "GEN-2", "GEN-3", "GEN-4", "GEN-5"],
             "Тестирование",
             model_id="SystemIntegration", task_type=TaskType.VERIFICATION),
        Task("TEST-SYS", "Системное тестирование", 40, 1, ["TEST-INT"], "Тестирование",
             model_id="SystemIntegration", task_type=TaskType.VERIFICATION),

        # Модель Performance
        Task("IMP-7.1.1", "Оптимизация генератора лабиринтов", 25, 1, ["IMP-1.1.1", "IMP-1.1.2", "IMP-1.1.3"],
             "Программное обеспечение",
             model_id="Performance", task_type=TaskType.MODEL),
        Task("IMP-7.1.2", "Оптимизация рендеринга (30 FPS)", 30, 1, ["IMP-3.1.3", "IMP-5.2.1"],
             "Программное обеспечение",
             model_id="Performance", task_type=TaskType.MODEL),

        Task("TEST-7.1", "Верификация производительности", 35, 1, ["IMP-7.1.1", "IMP-7.1.2"], "Верификация",
             model_id="Performance", task_type=TaskType.VERIFICATION, test_failure_rate=0.3,
             rework_targets=["IMP-7.1.1"]),

        # Внедрение
        Task("DEPLOY-1", "Подготовка финальной документации", 25, 1, ["TEST-SYS", "TEST-7.1"], "Документация"),
        Task("DEPLOY-2", "Развертывание на целевой платформе", 20, 1, ["DEPLOY-1"], "Внедрение"),
        Task("DEPLOY-3", "Приемочные испытания", 15, 1, ["DEPLOY-2"], "Тестирование", task_type=TaskType.TESTING),
    ]

    return tasks


def create_mbd_developers():
    """Создает разработчиков для MBD методологии"""
    developers = [
        Developer(1, "Инженер", ["Документация", "Механика", "Электроника", "Верификация", "Внедрение"]),
        Developer(2, "Разработчик 1", ["Программное обеспечение", "Генерация кода", "Тестирование"]),
        Developer(3, "Разработчик 2", ["Программное обеспечение", "Генерация кода", "Тестирование"]),
    ]

    return developers


def main():
    """Основная функция для запуска MBD симуляции"""
    print("=" * 80)
    print("СИМУЛЯЦИЯ ПРОЕКТА: Model-Based Design (MBD)")
    print("=" * 80)

    models = create_models()
    tasks = create_mbd_tasks()
    developers = create_mbd_developers()

    simulator = ProjectSimulator(
        tasks=tasks,
        developers=developers,
        models=models,
        scheduling_strategy=SchedulingStrategy.MODEL_BASED,
        max_validation_tasks=2,
        has_models=True,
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
    simulator.plot_workload()

    return total_time


if __name__ == "__main__":
    main()
