import heapq
import random
import numpy as np
from collections import defaultdict
import matplotlib.pyplot as plt
from typing import List, Dict, Optional, Tuple, Any, Set
from enum import Enum
from dataclasses import dataclass


class TaskType(Enum):
    """Типы задач для разных методологий"""
    REGULAR = "regular"
    MODEL = "model"
    VERIFICATION = "verification"
    CODE_GEN = "code_gen"
    TESTING = "testing"
    INTEGRATION = "integration"
    DEPLOYMENT = "deployment"


class SchedulingStrategy(Enum):
    """Стратегии планирования задач"""
    WATERFALL = "waterfall"  # Последовательное выполнение
    PARALLEL = "parallel"  # Параллельное выполнение
    PLATFORM_BASED = "platform_based"  # По платформам
    MODEL_BASED = "model_based"  # По моделям


@dataclass
class RealData:
    """Класс для хранения реальных данных выполнения задач"""
    task_id: str
    actual_hours: Optional[float] = None
    test_passed: Optional[bool] = None
    risk_occurred: Optional[bool] = None
    risk_impact: Optional[float] = None
    rework_count: Optional[int] = None
    interrupted: Optional[bool] = None

    def has_data(self) -> bool:
        """Проверяет, есть ли реальные данные"""
        return any([
            self.actual_hours is not None,
            self.test_passed is not None,
            self.risk_occurred is not None,
            self.risk_impact is not None,
            self.rework_count is not None,
            self.interrupted is not None
        ])


class Task:
    """Универсальный класс задачи для всех методологий"""

    def __init__(self,
                 task_id: str,
                 name: str,
                 hours: float,
                 priority: int,
                 dependencies: List[str],
                 category: str,
                 task_type: TaskType = TaskType.REGULAR,
                 model_id: Optional[str] = None,
                 platform: Optional[str] = None,
                 # Динамические метрики (будут корректироваться)
                 risk_factor: float = 0.2,  # Изначально 20%, по данным [7,12] ~54%
                 risk_impact: float = 0.5,  # Изначально 50%, по данным [7,12] ~44%
                 test_failure_rate: float = 0.0,  # Будет корректироваться по реальным данным
                 rework_targets: List[str] = None,
                 # Статические метрики (из исследований)
                 context_switch_penalty: float = 0.15,  # 15% из исходного кода
                 interrupt_probability: float = 0.02,  # 2% для waterfall, 1% для V/Y-chart
                 stochastic_variation_sigma: float = 0.15,  # 15% из исходного кода
                 rework_time_multiplier: float = 1.20):  # 20% из исходного кода

        self.id = task_id
        self.name = name
        self.planned_hours = hours
        self.actual_hours = hours
        self.remaining_hours = hours
        self.priority = priority
        self.dependencies = dependencies
        self.category = category
        self.task_type = task_type
        self.model_id = model_id
        self.platform = platform or category
        self.started = False
        self.completed = False
        self.start_time = None
        self.end_time = None

        # Динамические метрики (будут корректироваться)
        self.risk_factor = risk_factor
        self.risk_impact = risk_impact
        self.test_failure_rate = test_failure_rate
        self.rework_targets = rework_targets or []

        # Статические метрики (изначальные значения)
        self.context_switch_penalty = context_switch_penalty
        self.interrupt_probability = interrupt_probability
        self.stochastic_variation_sigma = stochastic_variation_sigma
        self.rework_time_multiplier = rework_time_multiplier

        # Данные выполнения
        self.test_attempts = 0
        self.rework_count = 0
        self.assigned_developer = None
        self.interrupted = False
        self.real_data = None  # Ссылка на реальные данные

        # Для вычисления отклонений
        self.variance_accumulator = 0.0
        self.execution_samples = 0

        # Автоматическое определение типа задачи
        if self.task_type == TaskType.REGULAR:
            if self.id.startswith("TEST") or "тестирование" in self.name.lower():
                self.task_type = TaskType.TESTING
            elif self.id.startswith("INT") or "интеграция" in self.name.lower():
                self.task_type = TaskType.INTEGRATION
            elif self.id.startswith("DEPLOY") or "развертывание" in self.name.lower():
                self.task_type = TaskType.DEPLOYMENT
            elif "верификация" in self.name.lower():
                self.task_type = TaskType.VERIFICATION

    @property
    def is_validation_task(self) -> bool:
        return (self.task_type in [TaskType.VERIFICATION, TaskType.TESTING] or
                self.category == "Тестирование" or
                self.category == "Верификация")

    @property
    def is_testing_task(self) -> bool:
        return self.task_type == TaskType.TESTING

    @property
    def is_model_task(self) -> bool:
        return self.model_id is not None or self.task_type == TaskType.MODEL

    def apply_real_data(self, real_data: RealData):
        """Применяет реальные данные к задаче"""
        self.real_data = real_data

        if real_data.actual_hours is not None:
            self.actual_hours = real_data.actual_hours
            self.remaining_hours = real_data.actual_hours

        if real_data.rework_count is not None:
            self.rework_count = real_data.rework_count

        if real_data.interrupted is not None:
            self.interrupted = real_data.interrupted

    def apply_stochastic_effect(self):
        """Применяет стохастическую вариацию с корректировкой на основе реальных данных"""
        if self.real_data and self.real_data.actual_hours is not None:
            # Используем реальное время выполнения
            variation = (self.real_data.actual_hours - self.planned_hours) / self.planned_hours
        else:
            # Используем логнормальное распределение с корректировкой сигмы
            variation = np.random.lognormal(mean=0, sigma=self.stochastic_variation_sigma)

        self.actual_hours = max(
            self.planned_hours * 0.7,
            min(self.planned_hours * 1.5, self.planned_hours * (1 + variation))
        )
        self.remaining_hours = self.actual_hours

    def apply_risk_event(self, simulator) -> bool:
        """Применяет риск с корректировкой на основе реальных данных"""
        if self.real_data and self.real_data.risk_occurred is not None:
            # Используем реальные данные о риске
            if self.real_data.risk_occurred:
                impact = 1 + (self.real_data.risk_impact or self.risk_impact)
                self.remaining_hours *= impact
                return True
            return False
        else:
            # Используем динамическую оценку риска
            if random.random() < self.risk_factor:
                impact = 1 + random.random() * self.risk_impact
                self.remaining_hours *= impact
                return True
        return False

    def apply_context_switch(self):
        """Применяет штраф за переключение контекста"""
        penalty = self.remaining_hours * self.context_switch_penalty
        self.remaining_hours += penalty
        self.interrupted = True

    def run_test(self, simulator) -> bool:
        """Выполняет тест с корректировкой на основе реальных данных"""
        self.test_attempts += 1

        if self.real_data and self.real_data.test_passed is not None:
            # Используем реальный результат теста
            test_passed = self.real_data.test_passed
        else:
            # Используем динамическую вероятность неудачи
            test_passed = random.random() >= self.test_failure_rate

        # Обновляем статистику для корректировки метрики
        if not self.real_data or self.real_data.test_passed is None:
            simulator.update_test_statistics(self.id, test_passed)

        return test_passed

    def reset_for_rework(self):
        """Сброс задачи для доработки"""
        self.completed = False
        self.started = False
        self.start_time = None
        self.end_time = None
        self.rework_count += 1
        self.assigned_developer = None
        self.remaining_hours = self.planned_hours * (self.rework_time_multiplier ** self.rework_count)

    def update_metrics_from_experience(self, actual_hours: float, risk_occurred: bool = None,
                                       risk_impact: float = None, test_passed: bool = None):
        """Обновляет метрики на основе реального опыта выполнения"""
        self.execution_samples += 1

        # Обновляем оценку стохастической вариации
        deviation = abs(actual_hours - self.planned_hours) / self.planned_hours
        self.variance_accumulator += deviation

        # Если достаточно данных, корректируем сигму
        if self.execution_samples >= 5:
            self.stochastic_variation_sigma = self.variance_accumulator / self.execution_samples * 0.8


class Model:
    """Класс модели для MBD методологии"""

    def __init__(self,
                 model_id: str,
                 category: str,
                 verification_stages: List[str]):
        self.id = model_id
        self.category = category
        self.verification_stages = verification_stages
        self.current_stage = 0
        self.verified = False
        self.code_generated = False
        self.test_results = []


class Developer:
    """Класс разработчика"""

    def __init__(self,
                 dev_id: int,
                 name: str,
                 skills: List[str]):
        self.id = dev_id
        self.name = name
        self.skills = skills
        self.current_task = None
        self.free = True
        self.task_start_time = None
        self.work_history = []
        self.idle_history = []
        self.current_idle_start = 0
        self.interruptions = 0
        self.tasks_completed = 0

    def start_task(self, task: Task, start_time: float):
        self.current_task = task
        self.free = False
        self.task_start_time = start_time
        task.started = True
        task.start_time = start_time
        task.assigned_developer = self.id

        if self.current_idle_start is not None:
            self.idle_history.append((self.current_idle_start, start_time))
            self.current_idle_start = None

        self.work_history.append((start_time, task))

    def interrupt(self, current_time: float, interrupt_probability: float) -> Optional[Task]:
        """Прерывает задачу с вероятностью interrupt_probability"""
        if not self.current_task:
            return None

        # Проверяем прерывание
        if random.random() < interrupt_probability:
            worked_time = current_time - self.task_start_time
            self.current_task.remaining_hours -= worked_time
            self.current_task.apply_context_switch()

            interrupted_task = self.current_task
            self.current_task = None
            self.free = True
            self.current_idle_start = current_time
            self.interruptions += 1

            return interrupted_task

        return None

    def finish_task(self, finish_time: float) -> Optional[Task]:
        if not self.current_task:
            return None

        task = self.current_task
        task.end_time = finish_time
        task.completed = True
        task.remaining_hours = 0
        self.tasks_completed += 1

        self.current_task = None
        self.free = True
        self.current_idle_start = finish_time

        return task


class ProjectSimulator:
    """Универсальный симулятор проекта с корректировкой метрик"""

    def __init__(self,
                 tasks: List[Task],
                 developers: List[Developer],
                 real_data: Dict[str, RealData] = None,  # Словарь реальных данных по task_id
                 models: Optional[List[Model]] = None,
                 scheduling_strategy: SchedulingStrategy = SchedulingStrategy.PARALLEL,
                 max_validation_tasks: int = 1,
                 max_testing_tasks: int = 1,
                 has_models: bool = False,
                 has_platforms: bool = False,
                 interrupt_probability: float = None,  # Будет корректироваться
                 testing_phase_only: bool = False,
                 # Метрики для корректировки
                 enable_dynamic_metrics: bool = True,
                 # Параметры корректировки из отчета
                 apply_research_corrections: bool = True):

        self.tasks = tasks
        self.developers = developers
        self.real_data = real_data or {}
        self.models = {model.id: model for model in models} if models else {}
        self.scheduling_strategy = scheduling_strategy
        self.max_validation_tasks = max_validation_tasks
        self.max_testing_tasks = max_testing_tasks
        self.has_models = has_models
        self.has_platforms = has_platforms
        self.testing_phase_only = testing_phase_only
        self.enable_dynamic_metrics = enable_dynamic_metrics
        self.apply_research_corrections = apply_research_corrections

        # Корректировка interrupt_probability в зависимости от методологии
        if interrupt_probability is None:
            if scheduling_strategy == SchedulingStrategy.WATERFALL:
                self.interrupt_probability = 0.02  # 2% для waterfall
            elif scheduling_strategy in [SchedulingStrategy.PARALLEL,
                                         SchedulingStrategy.PLATFORM_BASED,
                                         SchedulingStrategy.MODEL_BASED]:
                self.interrupt_probability = 0.01  # 1% для других методологий
            else:
                self.interrupt_probability = 0.02  # По умолчанию
        else:
            self.interrupt_probability = interrupt_probability

        # Статистика для корректировки динамических метрик
        self.test_statistics = {'total': 0, 'failed': 0}
        self.risk_statistics = {'total': 0, 'occurred': 0, 'impact_sum': 0.0}

        # Корректировка метрик на основе исследований из отчета
        if self.apply_research_corrections:
            self._apply_research_based_corrections()

        # Применяем реальные данные к задачам
        self._apply_real_data_to_tasks()

        # Инициализация симуляции
        self.current_time = 0
        self.completed = set()
        self.ready_queue = []
        self.events = []
        self.history = []
        self.dep_count = {}
        self.children = defaultdict(list)
        self.task_details = {task.id: task for task in tasks}
        self.task_developer = {}
        self.current_validation_tasks = 0
        self.current_testing_tasks = 0
        self.rework_queue = []
        self.testing_start_time = None
        self.testing_completed = False
        self.all_tasks_completed = False
        self.deadlock_detected = False

        self.platform_queues = defaultdict(list)
        self.platform_progress = defaultdict(lambda: {'completed': 0, 'total': 0})

        self._initialize_simulation()

    def _apply_research_based_corrections(self):
        """Применяет корректировки метрик на основе исследований из отчета"""
        # Корректировка статических метрик на основе исследований
        for task in self.tasks:
            # Собираем статистику по метрикам
            original_context_switch = task.context_switch_penalty
            original_stochastic = task.stochastic_variation_sigma
            original_rework = task.rework_time_multiplier
            original_risk_factor = task.risk_factor
            original_risk_impact = task.risk_impact

            # Применяем корректировки из исследований:
            # context_switch_penalty: 15% -> 17% (из исследований [8,10,14])
            task.context_switch_penalty = 0.17

            # stochastic_variation_sigma: 15% -> 36% (среднее из исследования [11])
            task.stochastic_variation_sigma = 0.36

            # rework_time_multiplier: 20% -> 10.72% до релиза (из исследований [3,4])
            task.rework_time_multiplier = 1.1072

            # risk_factor и risk_impact из исследований [7,12]
            # risk_factor: 20% -> 54% (усредненное из исследований)
            # risk_impact: 50% -> 44% (усредненное из исследований)
            if original_risk_factor == 0.2:  # Если значение по умолчанию
                task.risk_factor = 0.54
                task.risk_impact = 0.44

            # interrupt_probability уже настроена в конструкторе в зависимости от методологии

            # Для тестовых задач корректируем test_failure_rate на основе исследований [5,6]
            if task.is_testing_task and task.test_failure_rate in [0.0, 0.2, 0.3, 0.4]:
                # Устанавливаем средние значения из исследований
                if "генератор" in task.name.lower() or "лабиринт" in task.name.lower():
                    task.test_failure_rate = 0.3  # Среднее для сложных алгоритмов
                elif "интеграци" in task.name.lower() or "систем" in task.name.lower():
                    task.test_failure_rate = 0.4  # Выше для интеграционных тестов
                elif "пользователь" in task.name.lower() or "интерфейс" in task.name.lower():
                    task.test_failure_rate = 0.2  # Ниже для UI тестов
                else:
                    task.test_failure_rate = 0.3  # Значение по умолчанию из исследований

    def _apply_real_data_to_tasks(self):
        """Применяет реальные данные к соответствующим задачам"""
        for task in self.tasks:
            if task.id in self.real_data:
                task.apply_real_data(self.real_data[task.id])

                # Если есть реальные данные о тесте и он провален, добавляем rework_targets в очередь
                real_data = self.real_data[task.id]
                if (real_data.test_passed is not None and
                        not real_data.test_passed and
                        task.rework_targets):
                    self.rework_queue.extend(task.rework_targets)

    def update_test_statistics(self, task_id: str, test_passed: bool):
        """Обновляет статистику тестов для корректировки test_failure_rate"""
        if not self.enable_dynamic_metrics:
            return

        self.test_statistics['total'] += 1
        if not test_passed:
            self.test_statistics['failed'] += 1

        # Корректируем test_failure_rate для всех тестовых задач
        if self.test_statistics['total'] > 0 and self.enable_dynamic_metrics:
            new_failure_rate = self.test_statistics['failed'] / self.test_statistics['total']

            # Применяем сглаживание (экспоненциальное скользящее среднее)
            for task in self.tasks:
                if task.is_testing_task:
                    # Сглаживаем обновление: 70% старое значение, 30% новое
                    task.test_failure_rate = 0.7 * task.test_failure_rate + 0.3 * new_failure_rate

    def update_risk_statistics(self, task_id: str, risk_occurred: bool, risk_impact: float = None):
        """Обновляет статистику рисков для корректировки risk_factor и risk_impact"""
        if not self.enable_dynamic_metrics:
            return

        self.risk_statistics['total'] += 1
        if risk_occurred:
            self.risk_statistics['occurred'] += 1
            if risk_impact is not None:
                self.risk_statistics['impact_sum'] += risk_impact

        # Корректируем метрики рисков
        if self.risk_statistics['total'] > 0 and self.enable_dynamic_metrics:
            new_risk_factor = self.risk_statistics['occurred'] / self.risk_statistics['total']

            new_risk_impact = 0.5  # Значение по умолчанию
            if self.risk_statistics['occurred'] > 0:
                new_risk_impact = self.risk_statistics['impact_sum'] / self.risk_statistics['occurred']

            # Применяем сглаживание
            for task in self.tasks:
                task.risk_factor = 0.8 * task.risk_factor + 0.2 * new_risk_factor
                task.risk_impact = 0.8 * task.risk_impact + 0.2 * new_risk_impact

    def _initialize_simulation(self):
        for task in self.tasks:
            self.dep_count[task.id] = len(task.dependencies)
            for dep in task.dependencies:
                self.children[dep].append(task.id)

            if self.has_platforms:
                self.platform_progress[task.platform]['total'] += 1

        # Применяем стохастические эффекты с учетом реальных данных
        for task in self.tasks:
            task.apply_stochastic_effect()

        for dev in self.developers:
            dev.current_idle_start = 0

        self._initialize_queues()

    def _initialize_queues(self):
        if self.scheduling_strategy == SchedulingStrategy.PLATFORM_BASED:
            for task in self.tasks:
                if self.dep_count[task.id] == 0:
                    heapq.heappush(
                        self.platform_queues[task.platform],
                        (task.priority, task.actual_hours, task.id)
                    )
        else:
            for task in self.tasks:
                if self.dep_count[task.id] == 0:
                    heapq.heappush(
                        self.ready_queue,
                        (task.priority, task.actual_hours, task.id, task.category)
                    )

    def _check_all_tasks_completed(self) -> bool:
        """Проверяет, все ли задачи выполнены"""
        return all(task.completed for task in self.tasks)

    def _check_deadlock_situation(self) -> bool:
        """Проверяет наличие deadlock ситуации"""
        incomplete_tasks = [t for t in self.tasks if not t.completed]
        if not incomplete_tasks:
            return False

        has_tasks_in_queues = (bool(self.ready_queue) or
                               bool(self.rework_queue) or
                               any(bool(q) for q in self.platform_queues.values()))

        has_active_tasks = any(not dev.free for dev in self.developers)

        has_future_events = any(event_time > self.current_time for event_time, _, _ in self.events)

        if incomplete_tasks and not has_tasks_in_queues and not has_active_tasks and not has_future_events:
            return True

        return False

    def simulate(self) -> float:
        steps_without_progress = 0
        max_steps_without_progress = 10000
        consecutive_deadlock_checks = 0
        max_consecutive_deadlock = 10

        while ((self.ready_queue or self.events or self.rework_queue or
                any(q for q in self.platform_queues.values()) or
                any(not dev.free for dev in self.developers)) and
               steps_without_progress < max_steps_without_progress and
               not (self.testing_phase_only and self.testing_completed) and
               not self.deadlock_detected):

            if self._check_all_tasks_completed():
                for dev in self.developers:
                    if not dev.free and dev.current_task:
                        dev.finish_task(self.current_time)
                self.all_tasks_completed = True
                break

            progress_made = False

            if self._check_deadlock_situation():
                consecutive_deadlock_checks += 1
                if consecutive_deadlock_checks >= max_consecutive_deadlock:
                    self.deadlock_detected = True
                    print(f"Обнаружен deadlock! Завершаем симуляцию.")
                    break
            else:
                consecutive_deadlock_checks = 0

            if self.rework_queue:
                self._process_rework()
                progress_made = True

            if self._assign_tasks():
                progress_made = True

            if self.events:
                event_time, event_type, event_data = heapq.heappop(self.events)
                self.current_time = event_time
                progress_made = True

                if event_type == "finish_task":
                    self._handle_task_completion(event_data)
                elif event_type == "check_interrupts":
                    if not self._check_all_tasks_completed():
                        self._handle_interrupt_check()

            if self.testing_phase_only and self._check_testing_completed():
                self.testing_completed = True

            if not progress_made:
                steps_without_progress += 1

                if steps_without_progress % 1000 == 0:
                    print(f"Шагов без прогресса: {steps_without_progress}, Время: {self.current_time}")
                    print(f"  Очередь готовых задач: {len(self.ready_queue)}")
                    print(f"  Событий в очереди: {len(self.events)}")
                    print(f"  Задач на доработку: {len(self.rework_queue)}")
                    print(
                        f"  Свободных разработчиков: {sum(1 for d in self.developers if d.free)}/{len(self.developers)}")

                    if self.ready_queue:
                        print("  Первые 3 задачи в очереди:")
                        for i, (priority, hours, task_id, category) in enumerate(list(self.ready_queue)[:3]):
                            task = self.task_details.get(task_id)
                            if task:
                                print(
                                    f"    {task_id} ({task.name}): приоритет {priority}, часов {hours}, категория {category}")

                if self.events:
                    next_event_time = self.events[0][0]
                    if next_event_time > self.current_time:
                        self.current_time = next_event_time
                    else:
                        self.current_time += 0.1
                else:
                    self.current_time += 0.1
            else:
                steps_without_progress = 0

        for dev in self.developers:
            if dev.current_idle_start is not None:
                dev.idle_history.append((dev.current_idle_start, self.current_time))
                dev.current_idle_start = None

        if not self.all_tasks_completed:
            self.all_tasks_completed = self._check_all_tasks_completed()

        return self.current_time

    def _process_rework(self):
        if not self.rework_queue:
            return

        task_id = self.rework_queue.pop(0)
        task = self.task_details[task_id]
        task.reset_for_rework()

        for child_id in self.children[task_id]:
            self.dep_count[child_id] += 1

        if self.scheduling_strategy == SchedulingStrategy.PLATFORM_BASED:
            heapq.heappush(
                self.platform_queues[task.platform],
                (task.priority, task.remaining_hours, task.id)
            )
        else:
            heapq.heappush(
                self.ready_queue,
                (task.priority, task.remaining_hours, task.id, task.category)
            )

        self.history.append((self.current_time, "rework", task.id, task.category, None))

    def _assign_tasks(self) -> bool:
        free_devs = [dev for dev in self.developers if dev.free]

        if not free_devs:
            return False

        if self.scheduling_strategy == SchedulingStrategy.PLATFORM_BASED:
            return self._assign_tasks_by_platform(free_devs)
        elif self.scheduling_strategy == SchedulingStrategy.MODEL_BASED:
            return self._assign_tasks_by_model(free_devs)
        else:
            return self._assign_tasks_general(free_devs)

    def _assign_tasks_general(self, free_devs: List[Developer]) -> bool:
        if not self.ready_queue:
            return False

        temp_tasks = []
        assigned = False

        while self.ready_queue and free_devs:
            priority, hours, task_id, category = heapq.heappop(self.ready_queue)
            task = self.task_details[task_id]

            if task.is_validation_task and self.current_validation_tasks >= self.max_validation_tasks:
                temp_tasks.append((priority, hours, task_id, category))
                continue

            if task.is_testing_task and self.current_testing_tasks >= self.max_testing_tasks:
                temp_tasks.append((priority, hours, task_id, category))
                continue

            suitable_devs = [dev for dev in free_devs if category in dev.skills]

            if suitable_devs:
                developer = random.choice(suitable_devs)
                developer.start_task(task, self.current_time)
                self.history.append((self.current_time, "start", task.id, task.category, developer.id))
                self.task_developer[task.id] = developer.id

                # Проверяем наличие реальных данных о времени выполнения
                if task.real_data and task.real_data.actual_hours is not None:
                    finish_time = self.current_time + task.real_data.actual_hours
                else:
                    finish_time = self.current_time + task.remaining_hours

                heapq.heappush(self.events, (finish_time, "finish_task", task.id))

                if task.is_validation_task:
                    self.current_validation_tasks += 1
                if task.is_testing_task:
                    self.current_testing_tasks += 1

                free_devs.remove(developer)
                assigned = True
            else:
                temp_tasks.append((priority, hours, task_id, category))

        for task_data in temp_tasks:
            heapq.heappush(self.ready_queue, task_data)

        return assigned

    def _assign_tasks_by_platform(self, free_devs: List[Developer]) -> bool:
        assigned = False
        platform_order = list(self.platform_queues.keys())

        platform_order.sort(key=lambda p: len(self.platform_queues[p]))

        for platform in platform_order:
            if not free_devs:
                break

            queue = self.platform_queues[platform]
            temp_tasks = []

            while queue and free_devs:
                priority, hours, task_id = heapq.heappop(queue)
                task = self.task_details[task_id]

                if task.is_testing_task and self.current_testing_tasks >= self.max_testing_tasks:
                    temp_tasks.append((priority, hours, task_id))
                    continue

                suitable_devs = [dev for dev in free_devs if platform in dev.skills]

                if suitable_devs:
                    developer = random.choice(suitable_devs)
                    developer.start_task(task, self.current_time)
                    self.history.append((self.current_time, "start", task.id, task.category, developer.id))
                    self.task_developer[task.id] = developer.id

                    if task.real_data and task.real_data.actual_hours is not None:
                        finish_time = self.current_time + task.real_data.actual_hours
                    else:
                        finish_time = self.current_time + task.remaining_hours

                    heapq.heappush(self.events, (finish_time, "finish_task", task.id))

                    if task.is_testing_task:
                        self.current_testing_tasks += 1

                    free_devs.remove(developer)
                    assigned = True
                else:
                    temp_tasks.append((priority, hours, task_id))

            for task_data in temp_tasks:
                heapq.heappush(queue, task_data)

        return assigned

    def _assign_tasks_by_model(self, free_devs: List[Developer]) -> bool:
        if not self.ready_queue:
            return False

        temp_tasks = []
        model_verification_in_progress = defaultdict(bool)
        assigned = False

        for dev in self.developers:
            if not dev.free and dev.current_task and dev.current_task.task_type == TaskType.VERIFICATION:
                model_id = dev.current_task.model_id
                if model_id:
                    model_verification_in_progress[model_id] = True

        while self.ready_queue and free_devs:
            priority, hours, task_id, category = heapq.heappop(self.ready_queue)
            task = self.task_details[task_id]

            if task.task_type == TaskType.VERIFICATION and task.model_id:
                model = self.models.get(task.model_id)
                if model and not model.verified:
                    if model_verification_in_progress.get(task.model_id, False):
                        temp_tasks.append((priority, hours, task_id, category))
                        continue

            if task.is_validation_task and self.current_validation_tasks >= self.max_validation_tasks:
                temp_tasks.append((priority, hours, task_id, category))
                continue

            suitable_devs = [dev for dev in free_devs if category in dev.skills]

            if suitable_devs:
                developer = random.choice(suitable_devs)
                developer.start_task(task, self.current_time)
                self.history.append((self.current_time, "start", task.id, task.category, developer.id))
                self.task_developer[task.id] = developer.id

                if task.real_data and task.real_data.actual_hours is not None:
                    finish_time = self.current_time + task.real_data.actual_hours
                else:
                    finish_time = self.current_time + task.remaining_hours

                heapq.heappush(self.events, (finish_time, "finish_task", task.id))

                if task.is_validation_task:
                    self.current_validation_tasks += 1

                if task.task_type == TaskType.VERIFICATION and task.model_id:
                    model_verification_in_progress[task.model_id] = True

                free_devs.remove(developer)
                assigned = True
            else:
                temp_tasks.append((priority, hours, task_id, category))

        for task_data in temp_tasks:
            heapq.heappush(self.ready_queue, task_data)

        return assigned

    def _handle_task_completion(self, task_id: str):
        if task_id not in self.task_details:
            return

        task = self.task_details[task_id]

        if task.assigned_developer is None:
            return

        developer_id = task.assigned_developer
        developer = next((dev for dev in self.developers if dev.id == developer_id), None)

        if not developer or not developer.current_task or developer.current_task.id != task_id:
            return

        # Проверяем наличие реальных данных
        has_real_data = task.real_data is not None

        # Обработка тестовых задач
        if task.is_testing_task and task.test_failure_rate > 0:
            if has_real_data and task.real_data.test_passed is not None:
                # Используем реальный результат теста
                test_passed = task.real_data.test_passed
                self.update_test_statistics(task_id, test_passed)
            else:
                # Выполняем тест с динамической корректировкой
                test_passed = task.run_test(self)

            if not test_passed:
                self._handle_test_failure(task)
                return

        # Обработка рисков
        if not has_real_data or task.real_data.risk_occurred is None:
            risk_occurred = task.apply_risk_event(self)
            if risk_occurred:
                risk_impact = (task.remaining_hours - task.planned_hours) / task.planned_hours
                self.update_risk_statistics(task_id, True, risk_impact)
        else:
            # Используем реальные данные о риске
            if task.real_data.risk_occurred:
                self.update_risk_statistics(task_id, True, task.real_data.risk_impact)

        # Обработка верификационных задач для моделей
        if task.task_type == TaskType.VERIFICATION and task.model_id:
            model = self.models.get(task.model_id)
            if model:
                model.test_results.append(True)
                if len(model.test_results) >= len(model.verification_stages):
                    model.verified = all(model.test_results)
                    if model.verified:
                        self._schedule_code_generation(model.id)

        # Помечаем задачу как выполненную
        task.completed = True
        self.completed.add(task_id)

        if self.has_platforms:
            self.platform_progress[task.platform]['completed'] += 1

        # Освобождаем разработчика
        developer.finish_task(self.current_time)
        task.assigned_developer = None

        # Уменьшаем счетчики ограничений
        if task.is_validation_task:
            self.current_validation_tasks -= 1
        if task.is_testing_task:
            self.current_testing_tasks -= 1

        # Отмечаем время начала тестирования
        if task.is_testing_task and self.testing_start_time is None:
            self.testing_start_time = self.current_time

        # Разблокируем зависимые задачи
        for child_id in self.children[task_id]:
            self.dep_count[child_id] -= 1
            if self.dep_count[child_id] == 0:
                child = self.task_details[child_id]
                if self.scheduling_strategy == SchedulingStrategy.PLATFORM_BASED:
                    heapq.heappush(
                        self.platform_queues[child.platform],
                        (child.priority, child.actual_hours, child.id)
                    )
                else:
                    heapq.heappush(
                        self.ready_queue,
                        (child.priority, child.actual_hours, child.id, child.category)
                    )

        # Добавляем следующее событие проверки прерываний
        if any(not dev.free for dev in self.developers):
            next_check = self.current_time + 1
            heapq.heappush(self.events, (next_check, "check_interrupts", None))

    def _handle_test_failure(self, task: Task):
        self.history.append((self.current_time, "test_fail", task.id, task.category, None))

        if task.task_type == TaskType.VERIFICATION and task.model_id:
            model = self.models.get(task.model_id)
            if model:
                model.test_results.append(False)

        if task.assigned_developer:
            developer_id = task.assigned_developer
            developer = next((dev for dev in self.developers if dev.id == developer_id), None)
            if developer:
                developer.finish_task(self.current_time)
            task.assigned_developer = None

        if task.is_validation_task:
            self.current_validation_tasks -= 1
        if task.is_testing_task:
            self.current_testing_tasks -= 1

        # Добавляем задачи для доработки
        if task.rework_targets:
            for rework_target in task.rework_targets:
                self.rework_queue.append(rework_target)
                self.history.append((self.current_time, "return_to_stage", rework_target, "Rework", None))

    def _handle_interrupt_check(self):
        active_developers = [dev for dev in self.developers if not dev.free]
        if not active_developers:
            return

        interrupted_any = False
        for developer in active_developers:
            # Используем interrupt_probability задачи или общее значение
            task = developer.current_task
            interrupt_prob = task.interrupt_probability if task else self.interrupt_probability

            interrupted_task = developer.interrupt(self.current_time, interrupt_prob)
            if interrupted_task:
                self.history.append(
                    (self.current_time, "interrupt", interrupted_task.id, interrupted_task.category, developer.id))

                if self.scheduling_strategy == SchedulingStrategy.PLATFORM_BASED:
                    heapq.heappush(
                        self.platform_queues[interrupted_task.platform],
                        (interrupted_task.priority, interrupted_task.remaining_hours, interrupted_task.id)
                    )
                else:
                    heapq.heappush(
                        self.ready_queue,
                        (interrupted_task.priority, interrupted_task.remaining_hours, interrupted_task.id,
                         interrupted_task.category)
                    )

                if interrupted_task.is_testing_task:
                    self.current_testing_tasks -= 1

                interrupted_task.assigned_developer = None
                interrupted_any = True

        if interrupted_any and any(not dev.free for dev in self.developers):
            next_check = self.current_time + 1
            heapq.heappush(self.events, (next_check, "check_interrupts", None))

    def _schedule_code_generation(self, model_id: str):
        model = self.models.get(model_id)
        if not model or model.code_generated:
            return

        code_gen_tasks = [t for t in self.tasks if t.model_id == model_id and t.task_type == TaskType.CODE_GEN]

        for task in code_gen_tasks:
            if self.dep_count[task.id] == 0:
                if self.scheduling_strategy == SchedulingStrategy.PLATFORM_BASED:
                    heapq.heappush(
                        self.platform_queues[task.platform],
                        (task.priority, task.actual_hours, task.id)
                    )
                else:
                    heapq.heappush(
                        self.ready_queue,
                        (task.priority, task.actual_hours, task.id, task.category)
                    )
                self.history.append((self.current_time, "code_gen_scheduled", task.id, task.category, None))

        model.code_generated = True

    def _check_testing_completed(self) -> bool:
        testing_tasks = [t for t in self.tasks if t.is_testing_task]
        return all(t.completed for t in testing_tasks)

    def get_metrics_report(self) -> str:
        """Возвращает отчет о текущих метриках после корректировки"""
        report = "=" * 80 + "\n"
        report += "ОТЧЕТ О МЕТРИКАХ ПОСЛЕ КОРРЕКТИРОВКИ\n"
        report += "=" * 80 + "\n\n"

        # Сводка по корректировкам
        report += "КОРРЕКТИРОВКИ МЕТРИК (исходные → текущие):\n"

        # Получаем первую задачу для примера
        if self.tasks:
            sample_task = self.tasks[0]
            report += f"  context_switch_penalty: 0.15 → {sample_task.context_switch_penalty:.3f}\n"
            report += f"  stochastic_variation_sigma: 0.15 → {sample_task.stochastic_variation_sigma:.3f}\n"
            report += f"  rework_time_multiplier: 1.20 → {sample_task.rework_time_multiplier:.3f}\n"
            report += f"  risk_factor: 0.20 → {sample_task.risk_factor:.3f}\n"
            report += f"  risk_impact: 0.50 → {sample_task.risk_impact:.3f}\n"

            # Находим тестовую задачу для примера
            test_task = next((t for t in self.tasks if t.is_testing_task), None)
            if test_task:
                report += f"  test_failure_rate (пример): {test_task.test_failure_rate:.3f}\n"

            report += f"  interrupt_probability (общая): {self.interrupt_probability:.3f}\n"

        # Статистика по тестам
        report += "\nСТАТИСТИКА ТЕСТИРОВАНИЯ:\n"
        report += f"  Всего тестов выполнено: {self.test_statistics['total']}\n"
        report += f"  Провалено тестов: {self.test_statistics['failed']}\n"
        if self.test_statistics['total'] > 0:
            actual_failure_rate = self.test_statistics['failed'] / self.test_statistics['total']
            report += f"  Фактический test_failure_rate: {actual_failure_rate:.3f}\n"

        # Статистика по рискам
        report += "\nСТАТИСТИКА РИСКОВ:\n"
        report += f"  Всего задач с учетом риска: {self.risk_statistics['total']}\n"
        report += f"  Рисков произошло: {self.risk_statistics['occurred']}\n"
        if self.risk_statistics['total'] > 0:
            actual_risk_factor = self.risk_statistics['occurred'] / self.risk_statistics['total']
            report += f"  Фактический risk_factor: {actual_risk_factor:.3f}\n"
        if self.risk_statistics['occurred'] > 0:
            actual_risk_impact = self.risk_statistics['impact_sum'] / self.risk_statistics['occurred']
            report += f"  Фактический risk_impact: {actual_risk_impact:.3f}\n"

        report += "\n" + "=" * 80 + "\n"
        return report

    def get_report(self) -> str:
        completed_tasks = [t for t in self.tasks if t.completed]
        rework_tasks = [t for t in self.tasks if t.rework_count > 0]
        incomplete_tasks = [t for t in self.tasks if not t.completed]

        category_stats = defaultdict(lambda: {'count': 0, 'planned': 0, 'actual': 0, 'rework': 0, 'interruptions': 0})
        for task in completed_tasks:
            cat = task.category
            category_stats[cat]['count'] += 1
            category_stats[cat]['planned'] += task.planned_hours
            category_stats[cat]['actual'] += task.actual_hours + (
                task.context_switch_penalty * task.rework_count if hasattr(task, 'context_switch_penalty') else 0)
            category_stats[cat]['rework'] += task.rework_count
            category_stats[cat]['interruptions'] += 1 if task.interrupted else 0

        model_stats = {}
        if self.has_models:
            for model_id, model in self.models.items():
                model_stats[model_id] = {
                    'verified': model.verified,
                    'code_generated': model.code_generated,
                    'tasks': len([t for t in self.tasks if t.model_id == model_id]),
                    'completed': len([t for t in completed_tasks if t.model_id == model_id])
                }

        dev_stats = []
        for dev in self.developers:
            idle_time = sum(end - start for start, end in dev.idle_history)
            work_time = self.current_time - idle_time
            efficiency = work_time / self.current_time * 100 if self.current_time > 0 else 0

            completed = [t.id for t in completed_tasks
                         if t.id in [task[1].id for task in dev.work_history]]

            dev_stats.append({
                'name': dev.name,
                'skills': dev.skills,
                'idle_time': idle_time,
                'work_time': work_time,
                'efficiency': efficiency,
                'tasks_completed': completed,
                'interruptions': dev.interruptions
            })

        report = f"{'=' * 80}\n"
        report += f"ОТЧЕТ ПО СИМУЛЯЦИИ ПРОЕКТА\n"
        report += f"{'=' * 80}\n\n"

        report += f"Методология: {self.scheduling_strategy.value}\n"
        report += f"Общее время разработки: {self.current_time:.2f} часов\n"

        if self.testing_start_time is not None:
            report += f"Тестирование начато в: {self.testing_start_time:.2f} часов\n"

        if self.testing_phase_only and self.testing_completed:
            report += f"Тестирование завершено в: {self.current_time:.2f} часов\n"

        report += f"Все задачи выполнены: {'Да' if self.all_tasks_completed else 'Нет'}\n"
        report += f"Deadlock обнаружен: {'Да' if self.deadlock_detected else 'Нет'}\n"
        report += f"Всего возвратов на доработку: {len(rework_tasks)} задач\n"
        report += f"Выполнено задач: {len(completed_tasks)}/{len(self.tasks)}\n\n"

        if incomplete_tasks:
            report += "Невыполненные задачи:\n"
            for task in incomplete_tasks[:20]:
                deps_status = []
                for dep_id in task.dependencies:
                    dep_task = self.task_details.get(dep_id)
                    if dep_task:
                        status = "выполнена" if dep_task.completed else "не выполнена"
                        deps_status.append(f"{dep_id}({status})")
                    else:
                        deps_status.append(f"{dep_id}(не найден)")

                waiting_for = f"ожидает: {', '.join(deps_status)}" if deps_status else "нет зависимостей"
                report += f"- {task.id}: {task.name} [{waiting_for}]\n"

            if len(incomplete_tasks) > 20:
                report += f"... и еще {len(incomplete_tasks) - 20} задач\n"
            report += "\n"

        if self.has_models and model_stats:
            report += "Статус моделей:\n"
            for model_id, stats in model_stats.items():
                status = "Верифицирована" if stats['verified'] else "В процессе"
                code_status = "Код сгенерирован" if stats['code_generated'] else "Код не сгенерирован"
                report += (f"- {model_id}: {status}, {code_status}, "
                           f"Задачи: {stats['completed']}/{stats['tasks']}\n")
            report += "\n"

        if self.has_platforms and self.platform_progress:
            report += "Прогресс по платформам:\n"
            for platform, stats in self.platform_progress.items():
                completed = stats['completed']
                total = stats['total']
                progress = completed / total * 100 if total > 0 else 0
                report += f"- {platform}: {completed}/{total} задач ({progress:.1f}%)\n"
            report += "\n"

        report += "Статистика по категориям:\n"
        for category, stats in category_stats.items():
            delay = stats['actual'] - stats['planned']
            report += (f"- {category}: {stats['count']} задач, "
                       f"Планируемое время: {stats['planned']:.1f}ч, "
                       f"Фактическое время: {stats['actual']:.1f}ч, "
                       f"Задержка: {delay:+.1f}ч, "
                       f"Прерывания: {stats['interruptions']}, "
                       f"Возвратов: {stats['rework']}\n")
        report += "\n"

        report += "Статистика по разработчикам:\n"
        for stats in dev_stats:
            report += (f"\n{stats['name']} ({', '.join(stats['skills'])}):\n"
                       f"- Эффективность: {stats['efficiency']:.1f}% "
                       f"(работа: {stats['work_time']:.1f}ч, простой: {stats['idle_time']:.1f}ч)\n"
                       f"- Прерываний: {stats['interruptions']}\n"
                       f"- Задач завершено: {len(stats['tasks_completed'])}\n")
        report += "\n"

        report += "Хронология событий (первые 50):\n"
        for event in sorted(self.history, key=lambda x: x[0])[:50]:
            time, action, task_id, category, dev_id = event
            task = self.task_details.get(task_id, None)
            hours = task.planned_hours if task else "N/A"

            if dev_id:
                dev = next((dev for dev in self.developers if dev.id == dev_id), None)
                dev_name = dev.name if dev else "Unknown"
            else:
                dev_name = "System"

            if action == "rework":
                report += (f"[{time:.2f}] Возврат на доработку: {task_id} ({category})\n")
            elif action == "test_fail":
                report += (f"[{time:.2f}] Тест провален: {task_id} ({category})\n")
            elif action == "return_to_stage":
                report += (f"[{time:.2f}] Возврат на этап: {task_id}\n")
            elif action == "code_gen_scheduled":
                report += (f"[{time:.2f}] Запланирована генерация кода: {task_id}\n")
            elif action == "interrupt":
                report += (f"[{time:.2f}] Прерывание задачи {task_id} ({category}) "
                           f"разработчиком {dev_name}\n")
            else:
                report += (f"[{time:.2f}] {action} задачи {task_id} ({category}, {hours}ч) "
                           f"разработчиком {dev_name}\n")

        metrics_report = self.get_metrics_report()
        full_report = metrics_report + "\n" + report

        return full_report

    def plot_workload(self, show_platforms: bool = False):
        if show_platforms and self.has_platforms:
            self._plot_platform_progress()
        else:
            self._plot_developer_workload()

    def _plot_developer_workload(self):
        plt.figure(figsize=(12, 8))

        for i, dev in enumerate(self.developers):
            work_periods = []
            for start, task in dev.work_history:
                if task.end_time:
                    work_periods.append((start, task.end_time - start))

            if work_periods:
                plt.broken_barh(work_periods, (i - 0.4, 0.8), facecolors='tab:blue')

            idle_periods = [(start, end - start) for start, end in dev.idle_history if end > start]
            if idle_periods:
                plt.broken_barh(idle_periods, (i - 0.4, 0.8), facecolors='tab:red', alpha=0.3)

        plt.yticks(range(len(self.developers)), [dev.name for dev in self.developers])
        plt.xlabel('Время (часы)')
        plt.ylabel('Разработчики')
        plt.title('Загрузка разработчиков')
        plt.grid(True)
        plt.tight_layout()
        plt.show()

    def _plot_platform_progress(self):
        plt.figure(figsize=(14, 10))

        platforms = list(self.platform_progress.keys())

        for i, platform in enumerate(platforms):
            platform_tasks = [t for t in self.tasks if t.platform == platform]
            task_periods = []

            for task in platform_tasks:
                if task.start_time and task.end_time:
                    task_periods.append((task.start_time, task.end_time - task.start_time))

            if task_periods:
                plt.broken_barh(task_periods, (i - 0.4, 0.8), label=platform)

        plt.yticks(range(len(platforms)), platforms)
        plt.xlabel('Время (часы)')
        plt.ylabel('Платформы')
        plt.title('Прогресс разработки по платформам')
        plt.legend()
        plt.grid(True)
        plt.tight_layout()
        plt.show()
