#!/usr/bin/env python3
"""
Основной файл для методологии Y-chart
Использует универсальный симулятор из sim.py
"""

import sys
import os

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from sim import Task, Developer, ProjectSimulator, SchedulingStrategy, TaskType


def create_ychart_tasks():
    """Создает задачи для Y-chart методологии"""
    tasks = [
        # Системная архитектура
        Task("SYS-1", "Анализ системных требований", 20, 1, [], "Архитектура"),
        Task("SYS-2", "Проектирование системной архитектуры", 30, 1, ["SYS-1"], "Архитектура"),
        Task("SYS-3", "Определение интерфейсов между компонентами", 25, 1, ["SYS-2"], "Архитектура"),

        # Разработка - Генератор лабиринтов
        Task("DEV-GEN-1", "Разработка алгоритма генерации ортогональных лабиринтов", 35, 1, ["SYS-3"], "Разработка"),
        Task("DEV-GEN-2", "Поддержка шестиугольных лабиринтов", 25, 1, ["DEV-GEN-1"], "Разработка"),
        Task("DEV-GEN-3", "Интеграция параметра 'Размер'", 10, 1, ["DEV-GEN-1", "DEV-GEN-2"], "Разработка"),
        Task("DEV-GEN-4", "Реализация параметра 'Сложность'", 15, 1, ["DEV-GEN-1", "DEV-GEN-2"], "Разработка"),
        Task("DEV-GEN-5", "Разработка парсера JSON", 15, 2, ["SYS-3"], "Разработка"),
        Task("DEV-GEN-6", "Разработка парсера CSV", 12, 2, ["SYS-3"], "Разработка"),
        Task("DEV-GEN-7", "Валидация структуры и данных файла", 15, 2, ["DEV-GEN-5", "DEV-GEN-6"], "Разработка"),
        Task("DEV-GEN-8", "Интеграция загрузки в систему", 10, 2, ["DEV-GEN-3", "DEV-GEN-4", "DEV-GEN-7"],
             "Разработка"),

        # Разработка - Алгоритмы
        Task("DEV-ALG-1", "Базовая реализация A* для ортогональной сетки", 20, 1, ["SYS-3", "DEV-GEN-1", "DEV-GEN-3"],
             "Разработка"),
        Task("DEV-ALG-2", "Адаптация A* под шестиугольную сетку", 15, 1, ["SYS-3", "DEV-GEN-2", "DEV-GEN-3"],
             "Разработка"),
        Task("DEV-ALG-3", "Разработка модели 'неизвестной карты'", 35, 1, ["SYS-3", "DEV-PHY-1", "DEV-PHY-2"],
             "Разработка"),
        Task("DEV-ALG-4", "Реализация алгоритма картографирования", 30, 1, ["DEV-ALG-3"], "Разработка"),
        Task("DEV-ALG-5", "Интеграция с моделью робота", 15, 1, ["DEV-ALG-1", "DEV-ALG-2", "DEV-ALG-4", "DEV-PHY-1"],
             "Разработка"),

        # Разработка - Симуляция
        Task("DEV-SIM-1", "Рендерер лабиринта", 30, 1, ["SYS-3", "DEV-GEN-1", "DEV-GEN-2", "DEV-GEN-3", "DEV-GEN-8"],
             "Разработка"),
        Task("DEV-SIM-2", "Визуализация пути робота", 20, 1, ["DEV-ALG-1", "DEV-ALG-2", "DEV-ALG-5", "DEV-SIM-1"],
             "Разработка"),
        Task("DEV-SIM-3", "Анимация движения + регулятор скорости", 25, 1, ["DEV-SIM-2"], "Разработка"),

        # Разработка - Пользовательский интерфейс
        Task("DEV-UI-1", "Каркас приложения", 20, 1, ["SYS-3"], "Разработка"),
        Task("DEV-UI-2", "Панель управления симуляцией", 15, 1, ["DEV-SIM-3", "DEV-ALG-1", "DEV-ALG-5"], "Разработка"),
        Task("DEV-UI-3", "Панель параметров", 20, 1, ["DEV-GEN-3", "DEV-GEN-4", "DEV-GEN-8", "DEV-ALG-1", "DEV-ALG-4"],
             "Разработка"),
        Task("DEV-UI-4", "Панель информации", 20, 1, ["DEV-ALG-5", "DEV-PHY-1", "DEV-PHY-2"], "Разработка"),
        Task("DEV-UI-5", "Окно карты робота", 25, 1, ["DEV-ALG-4", "DEV-ALG-5", "DEV-SIM-1"], "Разработка"),

        # Разработка - Физическая реализация
        Task("DEV-PHY-1", "Моделирование лидара", 30, 1, ["SYS-3"], "Электроника"),
        Task("DEV-PHY-2", "Моделирование омниплатформы", 35, 1, ["SYS-3"], "Механика"),
        Task("DEV-PHY-3", "Проектирование связи GUI-Робот", 25, 1, ["DEV-ALG-1", "DEV-ALG-4", "DEV-PHY-1", "DEV-PHY-2"],
             "Разработка"),

        # Разработка - Тестовая среда
        Task("DEV-TEST-1", "Интеграция с виртуальным роботом", 15, 1, ["DEV-SIM-3", "DEV-PHY-1", "DEV-PHY-2"],
             "Разработка"),
        Task("DEV-TEST-2", "Разработка API для физического робота", 35, 1, ["DEV-PHY-3"], "Разработка"),
        Task("DEV-TEST-3", "Сбор данных", 20, 1, ["DEV-ALG-1", "DEV-ALG-5", "DEV-TEST-1", "DEV-TEST-2"], "Разработка"),
        Task("DEV-TEST-4", "Расчет метрик", 15, 1, ["DEV-TEST-3"], "Разработка"),
        Task("DEV-TEST-5", "Визуализация результатов", 20, 1, ["DEV-TEST-4", "DEV-UI-5"], "Разработка"),

        # Разработка - Нефункциональные требования
        Task("DEV-NFR-1", "Оптимизация генератора", 25, 1, ["DEV-GEN-1", "DEV-GEN-2", "DEV-GEN-3"], "Разработка"),
        Task("DEV-NFR-2", "Обеспечение 30 FPS", 30, 2, ["DEV-SIM-3", "DEV-PHY-3"], "Разработка"),
        Task("DEV-NFR-3", "Обработка ошибок ввода/загрузки", 15, 1, ["DEV-GEN-7", "DEV-UI-3"], "Разработка"),

        # Тестирование компонентов
        Task("TEST-GEN", "Тестирование генератора лабиринтов", 30, 1, ["DEV-GEN-3", "DEV-GEN-4"],
             "Тестирование", task_type=TaskType.TESTING, test_failure_rate=0.3, rework_targets=["DEV-GEN-1"]),
        Task("TEST-ALG", "Тестирование алгоритмов движения", 35, 1,
             ["DEV-ALG-1", "DEV-ALG-2", "DEV-ALG-4", "DEV-ALG-5"],
             "Тестирование", task_type=TaskType.TESTING, test_failure_rate=0.3, rework_targets=["DEV-ALG-1"]),
        Task("TEST-SIM", "Тестирование симуляции и визуализации", 35, 1, ["DEV-SIM-1", "DEV-SIM-2", "DEV-SIM-3"],
             "Тестирование", task_type=TaskType.TESTING, test_failure_rate=0.3, rework_targets=["DEV-SIM-1"]),
        Task("TEST-UI", "Тестирование пользовательского интерфейса", 25, 1,
             ["DEV-UI-1", "DEV-UI-2", "DEV-UI-3", "DEV-UI-4", "DEV-UI-5"],
             "Тестирование", task_type=TaskType.TESTING, test_failure_rate=0.2, rework_targets=["DEV-UI-1"]),
        Task("TEST-PHY", "Тестирование физической реализации", 40, 1, ["DEV-PHY-1", "DEV-PHY-2", "DEV-PHY-3"],
             "Тестирование", task_type=TaskType.TESTING, test_failure_rate=0.4, rework_targets=["DEV-PHY-1"]),
        Task("TEST-NFR", "Тестирование нефункциональных требований", 25, 1, ["DEV-NFR-1", "DEV-NFR-2", "DEV-NFR-3"],
             "Тестирование", task_type=TaskType.TESTING, test_failure_rate=0.3, rework_targets=["DEV-NFR-1"]),

        # Интеграционное тестирование
        Task("INT-GEN-ALG", "Интеграция генератора и алгоритмов", 25, 1, ["TEST-GEN", "TEST-ALG"], "Интеграция"),
        Task("TEST-GEN-ALG", "Тестирование взаимодействия генератора и алгоритмов", 30, 1, ["INT-GEN-ALG"],
             "Тестирование", task_type=TaskType.TESTING, test_failure_rate=0.3,
             rework_targets=["DEV-GEN-1", "DEV-ALG-1"]),

        Task("INT-ALL", "Полная интеграция системы", 45, 1,
             ["TEST-GEN-ALG", "TEST-SIM", "TEST-UI", "TEST-PHY", "TEST-NFR"], "Интеграция"),

        # Системное тестирование и внедрение
        Task("TEST-SYS", "Системное тестирование", 50, 1, ["INT-ALL"],
             "Тестирование", task_type=TaskType.TESTING, test_failure_rate=0.4, rework_targets=["INT-ALL"]),

        Task("TEST-ACCEPTANCE", "Приемочные испытания", 50, 1, ["TEST-SYS"],
             "Тестирование", task_type=TaskType.TESTING, test_failure_rate=0.2, rework_targets=["INT-ALL"]),

        Task("DEPLOY", "Развертывание системы", 20, 1, ["TEST-ACCEPTANCE"], "Внедрение"),
    ]

    return tasks


def create_ychart_developers():
    """Создает разработчиков для Y-chart методологии"""
    developers = [
        Developer(1, "Инженер", ["Электроника", "Механика"]),
        Developer(2, "Разработчик 1",
                  ["Архитектура", "Разработка", "Тестирование", "Документация", "Интеграция", "Внедрение"]),
        Developer(3, "Разработчик 2",
                  ["Архитектура", "Разработка", "Тестирование", "Документация", "Интеграция", "Внедрение"]),
    ]

    return developers


def main():
    """Основная функция для запуска Y-chart симуляции"""
    print("=" * 80)
    print("СИМУЛЯЦИЯ ПРОЕКТА: Y-chart методология")
    print("=" * 80)

    tasks = create_ychart_tasks()
    developers = create_ychart_developers()

    simulator = ProjectSimulator(
        tasks=tasks,
        developers=developers,
        scheduling_strategy=SchedulingStrategy.PARALLEL,
        max_testing_tasks=2,
        interrupt_probability=0.01,  # 1% для Y-chart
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
