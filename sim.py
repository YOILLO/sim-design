import heapq
import random
import numpy as np
from collections import defaultdict
import matplotlib.pyplot as plt
from typing import List, Dict, Optional, Tuple, Any, Set
from enum import Enum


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
                 risk_factor: float = 0.2,
                 risk_impact: float = 0.5,
                 test_failure_rate: float = 0.0,
                 rework_targets: List[str] = None,
                 context_switch_penalty: float = 0.15):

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
        self.risk_factor = risk_factor
        self.risk_impact = risk_impact
        self.test_failure_rate = test_failure_rate
        self.rework_targets = rework_targets or []
        self.context_switch_penalty = context_switch_penalty
        self.test_attempts = 0
        self.rework_count = 0
        self.assigned_developer = None
        self.interrupted = False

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

    def apply_stochastic_effect(self):
        variation = np.random.lognormal(mean=0, sigma=0.15)
        self.actual_hours = max(
            self.planned_hours * 0.7,
            min(self.planned_hours * 1.5, self.planned_hours * (1 + variation))
        )
        self.remaining_hours = self.actual_hours

    def apply_risk_event(self) -> bool:
        if random.random() < self.risk_factor:
            impact = 1 + random.random() * self.risk_impact
            self.remaining_hours *= impact
            return True
        return False

    def apply_context_switch(self):
        penalty = self.remaining_hours * self.context_switch_penalty
        self.remaining_hours += penalty
        self.interrupted = True

    def run_test(self) -> bool:
        self.test_attempts += 1
        if random.random() < self.test_failure_rate:
            return False
        return True

    def reset_for_rework(self):
        self.completed = False
        self.started = False
        self.start_time = None
        self.end_time = None
        self.rework_count += 1
        self.assigned_developer = None
        self.remaining_hours = self.planned_hours * (1 + 0.2 * self.rework_count)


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

    def interrupt(self, current_time: float) -> Optional[Task]:
        if not self.current_task:
            return None

        worked_time = current_time - self.task_start_time
        self.current_task.remaining_hours -= worked_time
        self.current_task.apply_context_switch()

        interrupted_task = self.current_task
        self.current_task = None
        self.free = True
        self.current_idle_start = current_time
        self.interruptions += 1

        return interrupted_task

    def finish_task(self, finish_time: float) -> Optional[Task]:
        if not self.current_task:
            return None

        task = self.current_task
        task.end_time = finish_time
        task.completed = True
        task.remaining_hours = 0

        self.current_task = None
        self.free = True
        self.current_idle_start = finish_time

        return task


class ProjectSimulator:
    """Универсальный симулятор проекта"""

    def __init__(self,
                 tasks: List[Task],
                 developers: List[Developer],
                 models: Optional[List[Model]] = None,
                 scheduling_strategy: SchedulingStrategy = SchedulingStrategy.PARALLEL,
                 max_validation_tasks: int = 1,
                 max_testing_tasks: int = 1,
                 has_models: bool = False,
                 has_platforms: bool = False,
                 interrupt_probability: float = 0.02,
                 testing_phase_only: bool = False):

        self.tasks = tasks
        self.developers = developers
        self.models = {model.id: model for model in models} if models else {}
        self.scheduling_strategy = scheduling_strategy
        self.max_validation_tasks = max_validation_tasks
        self.max_testing_tasks = max_testing_tasks
        self.has_models = has_models
        self.has_platforms = has_platforms
        self.interrupt_probability = interrupt_probability
        self.testing_phase_only = testing_phase_only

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

    def _initialize_simulation(self):
        for task in self.tasks:
            self.dep_count[task.id] = len(task.dependencies)
            for dep in task.dependencies:
                self.children[dep].append(task.id)

            if self.has_platforms:
                self.platform_progress[task.platform]['total'] += 1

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
        # Проверяем, есть ли незавершенные задачи
        incomplete_tasks = [t for t in self.tasks if not t.completed]
        if not incomplete_tasks:
            return False

        # Проверяем, есть ли задачи в очередях
        has_tasks_in_queues = (bool(self.ready_queue) or
                               bool(self.rework_queue) or
                               any(bool(q) for q in self.platform_queues.values()))

        # Проверяем, есть ли активные задачи
        has_active_tasks = any(not dev.free for dev in self.developers)

        # Проверяем, есть ли события в будущем
        has_future_events = any(event_time > self.current_time for event_time, _, _ in self.events)

        # Deadlock, если:
        # 1. Есть незавершенные задачи
        # 2. Нет задач в очередях (ничего нельзя назначить)
        # 3. Нет активных задач (ничего не выполняется)
        # 4. Нет событий в будущем (ничего не запланировано)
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

            # Проверяем, все ли задачи выполнены
            if self._check_all_tasks_completed():
                # Завершаем выполнение всех разработчиков
                for dev in self.developers:
                    if not dev.free and dev.current_task:
                        dev.finish_task(self.current_time)
                self.all_tasks_completed = True
                break

            progress_made = False

            # Проверяем deadlock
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
                    # Не добавляем новые события check_interrupts, если все задачи выполнены
                    if not self._check_all_tasks_completed():
                        self._handle_interrupt_check()

            if self.testing_phase_only and self._check_testing_completed():
                self.testing_completed = True

            # Улучшенная логика продвижения времени при отсутствии прогресса
            if not progress_made:
                steps_without_progress += 1

                # Пытаемся найти причину отсутствия прогресса
                if steps_without_progress % 1000 == 0:
                    print(f"Шагов без прогресса: {steps_without_progress}, Время: {self.current_time}")
                    print(f"  Очередь готовых задач: {len(self.ready_queue)}")
                    print(f"  Событий в очереди: {len(self.events)}")
                    print(f"  Задач на доработку: {len(self.rework_queue)}")
                    print(
                        f"  Свободных разработчиков: {sum(1 for d in self.developers if d.free)}/{len(self.developers)}")

                    # Показываем несколько первых задач в очереди
                    if self.ready_queue:
                        print("  Первые 3 задачи в очереди:")
                        for i, (priority, hours, task_id, category) in enumerate(list(self.ready_queue)[:3]):
                            task = self.task_details.get(task_id)
                            if task:
                                print(
                                    f"    {task_id} ({task.name}): приоритет {priority}, часов {hours}, категория {category}")

                # Если есть события в будущем, переходим к ближайшему
                if self.events:
                    next_event_time = self.events[0][0]
                    if next_event_time > self.current_time:
                        self.current_time = next_event_time
                    else:
                        self.current_time += 0.1  # Меньший шаг для точности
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

            # Проверяем ограничения
            if task.is_validation_task and self.current_validation_tasks >= self.max_validation_tasks:
                temp_tasks.append((priority, hours, task_id, category))
                continue

            if task.is_testing_task and self.current_testing_tasks >= self.max_testing_tasks:
                temp_tasks.append((priority, hours, task_id, category))
                continue

            # Ищем подходящего разработчика
            suitable_devs = [dev for dev in free_devs if category in dev.skills]

            if suitable_devs:
                developer = random.choice(suitable_devs)
                developer.start_task(task, self.current_time)
                self.history.append((self.current_time, "start", task.id, task.category, developer.id))
                self.task_developer[task.id] = developer.id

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

        # Возвращаем не назначенные задачи обратно в очередь
        for task_data in temp_tasks:
            heapq.heappush(self.ready_queue, task_data)

        return assigned

    def _assign_tasks_by_platform(self, free_devs: List[Developer]) -> bool:
        assigned = False
        platform_order = list(self.platform_queues.keys())

        # Сортируем платформы по количеству доступных задач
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

                    finish_time = self.current_time + task.remaining_hours
                    heapq.heappush(self.events, (finish_time, "finish_task", task.id))

                    if task.is_testing_task:
                        self.current_testing_tasks += 1

                    free_devs.remove(developer)
                    assigned = True
                else:
                    temp_tasks.append((priority, hours, task_id))

            # Возвращаем задачи обратно в очередь платформы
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

        # Возвращаем задачи обратно в очередь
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

        # Проверяем тестовые задачи на неудачу
        if task.is_testing_task and task.test_failure_rate > 0:
            test_passed = task.run_test()
            if not test_passed:
                self._handle_test_failure(task)
                return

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

        # Добавляем следующее событие проверки прерываний, только если есть активные задачи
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
        # Проверяем только активных разработчиков
        active_developers = [dev for dev in self.developers if not dev.free]
        if not active_developers:
            return

        interrupted_any = False
        for developer in active_developers:
            if random.random() < self.interrupt_probability:
                task = developer.interrupt(self.current_time)
                if task:
                    self.history.append((self.current_time, "interrupt", task.id, task.category, developer.id))

                    # Возвращаем задачу в соответствующую очередь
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

                    if task.is_testing_task:
                        self.current_testing_tasks -= 1

                    task.assigned_developer = None
                    interrupted_any = True

        # Добавляем следующее событие проверки прерываний, только если были прерывания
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
            for task in incomplete_tasks[:20]:  # Показываем первые 20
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

        return report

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