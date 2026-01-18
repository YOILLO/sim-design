import heapq
import random
import numpy as np
from collections import defaultdict
import matplotlib.pyplot as plt


class Model:
    def __init__(self, model_id, category, verification_stages):
        self.id = model_id
        self.category = category
        self.verification_stages = verification_stages
        self.current_stage = 0
        self.verified = False
        self.code_generated = False
        self.test_results = []


class Task:
    def __init__(self, task_id, hours, priority, dependencies, category,
                 model_id=None,
                 is_model_task=False,
                 is_verification=False,
                 is_code_gen=False,
                 risk_factor=0.2, risk_impact=0.5,
                 test_failure_rate=0.0, rework_stage=None):
        self.id = task_id
        self.planned_hours = hours
        self.actual_hours = hours
        self.remaining_hours = hours
        self.priority = priority
        self.dependencies = dependencies
        self.category = category
        self.model_id = model_id
        self.is_model_task = is_model_task
        self.is_verification = is_verification
        self.is_code_gen = is_code_gen
        self.started = False
        self.completed = False
        self.start_time = None
        self.end_time = None
        self.risk_factor = risk_factor
        self.risk_impact = risk_impact
        self.context_switch_penalty = 0
        self.test_failure_rate = test_failure_rate
        self.rework_stage = rework_stage
        self.test_attempts = 0
        self.rework_count = 0
        self.assigned_developer = None

    @property
    def is_validation_task(self):
        return self.is_verification or self.category == "Тестирование"

    def apply_stochastic_effect(self):
        variation = np.random.lognormal(mean=0, sigma=0.15)
        self.actual_hours = max(self.planned_hours * 0.7,
                                min(self.planned_hours * 1.5,
                                    self.planned_hours * (1 + variation)))
        self.remaining_hours = self.actual_hours

    def apply_risk_event(self):
        if random.random() < self.risk_factor:
            impact = 1 + random.random() * self.risk_impact
            self.remaining_hours *= impact
            return True
        return False

    def run_test(self):
        self.test_attempts += 1
        if random.random() < self.test_failure_rate:
            return False
        return True


class Developer:
    def __init__(self, dev_id, name, skills):
        self.id = dev_id
        self.name = name
        self.skills = skills
        self.current_task = None
        self.free = True
        self.task_start_time = None
        self.work_history = []
        self.idle_history = []
        self.current_idle_start = 0

    def start_task(self, task, start_time):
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

    def finish_task(self, finish_time):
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
    def __init__(self, tasks, developers, models, max_validation_tasks=1):
        self.tasks = tasks
        self.developers = developers
        self.models = {model.id: model for model in models}
        self.current_time = 0
        self.completed = set()
        self.ready_queue = []
        self.events = []
        self.history = []
        self.dep_count = {}
        self.children = defaultdict(list)
        self.task_details = {task.id: task for task in tasks}
        self.task_developer = {}
        self.max_validation_tasks = max_validation_tasks
        self.current_validation_tasks = 0
        self.rework_queue = []


        for model in models:
            for stage in model.verification_stages:
                if stage in self.task_details:
                    self.task_details[stage].model_id = model.id
                    self.task_details[stage].is_verification = True


        for task in tasks:
            self.dep_count[task.id] = len(task.dependencies)
            for dep in task.dependencies:
                self.children[dep].append(task.id)


        for task in tasks:
            task.apply_stochastic_effect()


        for dev in self.developers:
            dev.current_idle_start = 0

    def simulate(self):
        steps_without_progress = 0
        max_steps_without_progress = 10000


        for task in self.tasks:
            if self.dep_count[task.id] == 0:
                heapq.heappush(self.ready_queue,
                               (task.priority, task.actual_hours, task.id, task.category))


        while (self.ready_queue or self.events or self.rework_queue) and steps_without_progress < max_steps_without_progress:
            progress_made = False


            if self.rework_queue:
                self.process_rework()
                progress_made = True


            if self.assign_tasks():
                progress_made = True


            if self.events:
                event_time, event_type, event_data = heapq.heappop(self.events)
                self.current_time = event_time
                progress_made = True

                if event_type == "finish_task":
                    self.handle_task_completion(event_data)


            self.check_model_verification()


            if not progress_made:
                steps_without_progress += 1
                self.current_time += 1
            else:
                steps_without_progress = 0

        if steps_without_progress >= max_steps_without_progress:
            print("Предупреждение: Симуляция остановлена из-за отсутствия прогресса")


        for dev in self.developers:
            if dev.current_idle_start is not None:
                dev.idle_history.append((dev.current_idle_start, self.current_time))
                dev.current_idle_start = None

        return self.current_time

    def process_rework(self):
        if not self.rework_queue:
            return

        task_id = self.rework_queue.pop(0)
        task = self.task_details[task_id]
        task.completed = False
        task.started = False
        task.start_time = None
        task.end_time = None
        task.rework_count += 1
        task.assigned_developer = None


        task.remaining_hours = task.planned_hours * (1 + 0.2 * task.rework_count)


        for child_id in self.children[task_id]:
            self.dep_count[child_id] += 1


        heapq.heappush(self.ready_queue,
                       (task.priority, task.remaining_hours, task.id, task.category))
        self.history.append((self.current_time, "rework", task.id, task.category, None))

    def assign_tasks(self):
        free_devs = [dev for dev in self.developers if dev.free]
        if not free_devs or (not self.ready_queue and not self.rework_queue):
            return False

        temp_tasks = []
        model_verification_in_progress = defaultdict(bool)
        assigned = False


        for dev in self.developers:
            if not dev.free and dev.current_task and dev.current_task.is_verification:
                model_id = dev.current_task.model_id
                if model_id:
                    model_verification_in_progress[model_id] = True

        while self.ready_queue and free_devs:
            priority, hours, task_id, category = heapq.heappop(self.ready_queue)
            task = self.task_details[task_id]


            if task.is_verification and task.model_id:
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
                self.history.append((self.current_time, "start", task_id, task.category, developer.id))
                self.task_developer[task_id] = developer.id


                finish_time = self.current_time + task.remaining_hours
                heapq.heappush(self.events, (finish_time, "finish_task", task_id))


                if task.is_validation_task:
                    self.current_validation_tasks += 1


                if task.is_verification and task.model_id:
                    model_verification_in_progress[task.model_id] = True

                free_devs.remove(developer)
                assigned = True
            else:
                temp_tasks.append((priority, hours, task_id, category))


        for task in temp_tasks:
            heapq.heappush(self.ready_queue, task)

        return assigned

    def handle_task_completion(self, task_id):
        if task_id not in self.task_details:
            return

        task = self.task_details[task_id]

        if task.assigned_developer is None:
            return

        developer_id = task.assigned_developer
        developer = next((dev for dev in self.developers if dev.id == developer_id), None)

        if not developer or not developer.current_task or developer.current_task.id != task_id:
            return


        if task.is_validation_task and task.test_failure_rate > 0:
            test_passed = task.run_test()
            if not test_passed:
                self.handle_test_failure(task)
                return


        if task.is_verification and task.model_id:
            model = self.models.get(task.model_id)
            if model:
                model.test_results.append(True)

                if len(model.test_results) >= len(model.verification_stages):
                    model.verified = all(model.test_results)
                    if model.verified:
                        self.schedule_code_generation(model.id)

        task.completed = True
        self.completed.add(task_id)


        developer.finish_task(self.current_time)
        task.assigned_developer = None


        if task.is_validation_task:
            self.current_validation_tasks -= 1


        for child_id in self.children[task_id]:
            self.dep_count[child_id] -= 1
            if self.dep_count[child_id] == 0:
                child = self.task_details[child_id]
                heapq.heappush(self.ready_queue,
                               (child.priority, child.actual_hours, child.id, child.category))

    def schedule_code_generation(self, model_id):
        """Планирует задачи генерации кода для верифицированной модели"""
        model = self.models.get(model_id)
        if not model or model.code_generated:
            return


        code_gen_tasks = [t for t in self.tasks if t.model_id == model_id and t.is_code_gen]

        for task in code_gen_tasks:

            if self.dep_count[task.id] == 0:
                heapq.heappush(self.ready_queue,
                               (task.priority, task.actual_hours, task.id, task.category))
                self.history.append((self.current_time, "code_gen_scheduled", task.id, task.category, None))

        model.code_generated = True

    def check_model_verification(self):
        """Проверяет статус верификации моделей и планирует следующие этапы"""
        for model in self.models.values():
            if model.verified and not model.code_generated:
                self.schedule_code_generation(model.id)

    def handle_test_failure(self, task):

        if task.is_verification and task.model_id:
            model = self.models.get(task.model_id)
            if model:
                model.test_results.append(False)

        self.history.append((self.current_time, "test_fail", task.id, task.category, None))

        if task.assigned_developer:
            developer_id = task.assigned_developer
            developer = next((dev for dev in self.developers if dev.id == developer_id), None)
            if developer:
                developer.finish_task(self.current_time)
            task.assigned_developer = None

        if task.is_validation_task:
            self.current_validation_tasks -= 1


        if task.rework_stage:
            self.rework_queue.append(task.rework_stage)
            self.history.append((self.current_time, "return_to_stage", task.rework_stage, "Rework", None))

    def get_report(self):
        completed_tasks = [t for t in self.tasks if t.completed]
        rework_tasks = [t for t in self.tasks if t.rework_count > 0]


        category_stats = defaultdict(lambda: {'count': 0, 'planned': 0, 'actual': 0, 'rework': 0})
        for task in completed_tasks:
            cat = task.category
            category_stats[cat]['count'] += 1
            category_stats[cat]['planned'] += task.planned_hours
            category_stats[cat]['actual'] += task.actual_hours + task.context_switch_penalty
            category_stats[cat]['rework'] += task.rework_count


        model_stats = defaultdict(
            lambda: {'tasks': 0, 'completed': 0, 'verification_passed': False, 'code_generated': False})
        for model in self.models.values():
            model_stats[model.id]['verification_passed'] = model.verified
            model_stats[model.id]['code_generated'] = model.code_generated

        for task in self.tasks:
            if task.model_id:
                model_stats[task.model_id]['tasks'] += 1
                if task.completed:
                    model_stats[task.model_id]['completed'] += 1


        dev_stats = []
        for dev in self.developers:
            idle_time = sum(end - start for start, end in dev.idle_history)
            work_time = self.current_time - idle_time
            efficiency = work_time / self.current_time * 100 if self.current_time > 0 else 0

            completed = [t.id for t in completed_tasks if t.id in [task[1].id for task in dev.work_history]]

            dev_stats.append({
                'name': dev.name,
                'skills': dev.skills,
                'idle_time': idle_time,
                'work_time': work_time,
                'efficiency': efficiency,
                'tasks_completed': completed
            })


        report = f"Общее время разработки: {self.current_time:.2f} часов\n"
        report += f"Всего возвратов на доработку: {len(rework_tasks)} задач\n\n"

        report += "Статус моделей:\n"
        for model_id, stats in model_stats.items():
            status = "Верифицирована" if stats['verification_passed'] else "В процессе"
            code_status = "Код сгенерирован" if stats['code_generated'] else "Код не сгенерирован"
            report += (f"- {model_id}: {status}, {code_status}, "
                       f"Задачи: {stats['completed']}/{stats['tasks']}\n")

        report += "\nСтатистика по категориям:\n"
        for category, stats in category_stats.items():
            delay = stats['actual'] - stats['planned']
            report += (f"- {category}: {stats['count']} задач, "
                       f"Планируемое время: {stats['planned']:.1f}ч, "
                       f"Фактическое время: {stats['actual']:.1f}ч, "
                       f"Задержка: {delay:.1f}ч, "
                       f"Возвратов: {stats['rework']}\n")

        report += "\nСтатистика по разработчикам:\n"
        for stats in dev_stats:
            report += (f"\n{stats['name']} ({', '.join(stats['skills'])}:\n"
                       f"- Эффективность: {stats['efficiency']:.1f}% "
                       f"(работа: {stats['work_time']:.1f}ч, простой: {stats['idle_time']:.1f}ч)\n"
                       f"- Задач завершено: {len(stats['tasks_completed'])}\n")

        report += "\nХронология событий:\n"
        for event in sorted(self.history, key=lambda x: x[0]):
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
                report += (f"[{time:.2f}] Запланирована генерация кода для модели: {task_id}\n")
            else:
                report += (f"[{time:.2f}] {action} задачи {task_id} ({category}, {hours}ч) "
                           f"разработчиком {dev_name}\n")

        return report

    def plot_workload(self):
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
        plt.show()



models = [
    Model("MazeGeneration", "Основные", ["TEST-1.1"]),
    Model("PathPlanning", "Основные", ["TEST-2.1", "TEST-2.2"]),
    Model("Simulation", "Основные", ["TEST-3.1"]),
    Model("UserInterface", "Вспомогательные", ["TEST-4.1"]),
    Model("HardwareIntegration", "Основные", ["TEST-5.1"]),
    Model("SystemIntegration", "Системные", ["TEST-INT", "TEST-SYS"]),
    Model("Performance", "Оптимизация", ["TEST-7.1"]),
]


tasks_data = [

    {
        "id": "REQ-1",
        "name": "Анализ функциональных требований",
        "hours": 20,
        "priority": 1,
        "dependencies": [],
        "category": "Документация",
        "model_id": "SystemDesign"
    },
    {
        "id": "REQ-2",
        "name": "Анализ нефункциональных требований",
        "hours": 15,
        "priority": 1,
        "dependencies": ["REQ-1"],
        "category": "Документация",
        "model_id": "SystemDesign"
    },


    {
        "id": "DES-1",
        "name": "Архитектура системы генерации лабиринтов",
        "hours": 20,
        "priority": 1,
        "dependencies": ["REQ-2"],
        "category": "Документация",
        "model_id": "MazeGeneration",
        "is_model_task": True
    },
    {
        "id": "IMP-1.1.1",
        "name": "Ядро генератора ортогональных лабиринтов",
        "hours": 35,
        "priority": 1,
        "dependencies": ["DES-1"],
        "category": "Программное обеспечение",
        "model_id": "MazeGeneration",
        "is_model_task": True
    },
    {
        "id": "IMP-1.1.2",
        "name": "Поддержка шестиугольных лабиринтов",
        "hours": 25,
        "priority": 1,
        "dependencies": ["IMP-1.1.1"],
        "category": "Программное обеспечение",
        "model_id": "MazeGeneration",
        "is_model_task": True
    },
    {
        "id": "IMP-1.1.3",
        "name": "Интеграция параметра 'Размер'",
        "hours": 10,
        "priority": 1,
        "dependencies": ["IMP-1.1.1", "IMP-1.1.2"],
        "category": "Программное обеспечение",
        "model_id": "MazeGeneration",
        "is_model_task": True
    },
    {
        "id": "IMP-1.1.4",
        "name": "Реализация параметра 'Сложность'",
        "hours": 15,
        "priority": 1,
        "dependencies": ["IMP-1.1.1", "IMP-1.1.2"],
        "category": "Программное обеспечение",
        "model_id": "MazeGeneration",
        "is_model_task": True
    },
    {
        "id": "IMP-1.2.1",
        "name": "Парсер JSON для загрузки лабиринтов",
        "hours": 15,
        "priority": 2,
        "dependencies": ["IMP-1.1.3"],
        "category": "Программное обеспечение",
        "model_id": "MazeGeneration",
        "is_model_task": True
    },
    {
        "id": "IMP-1.2.2",
        "name": "Парсер CSV для загрузки лабиринтов",
        "hours": 12,
        "priority": 2,
        "dependencies": ["IMP-1.1.3"],
        "category": "Программное обеспечение",
        "model_id": "MazeGeneration",
        "is_model_task": True
    },
    {
        "id": "IMP-1.2.3",
        "name": "Валидация загружаемых лабиринтов",
        "hours": 15,
        "priority": 2,
        "dependencies": ["IMP-1.2.1", "IMP-1.2.2"],
        "category": "Программное обеспечение",
        "model_id": "MazeGeneration",
        "is_model_task": True
    },
    {
        "id": "TEST-1.1",
        "name": "Верификация генератора лабиринтов",
        "hours": 30,
        "priority": 1,
        "dependencies": ["IMP-1.1.4", "IMP-1.2.3"],
        "category": "Верификация",
        "test_failure_rate": 0.3,
        "rework_stage": "IMP-1.1.1",
        "model_id": "MazeGeneration",
        "is_verification": True
    },
    {
        "id": "GEN-1",
        "name": "Генерация кода для модели MazeGeneration",
        "hours": 20,
        "priority": 1,
        "dependencies": ["TEST-1.1"],
        "category": "Генерация кода",
        "model_id": "MazeGeneration",
        "is_code_gen": True
    },


    {
        "id": "DES-2",
        "name": "Проектирование алгоритмов движения",
        "hours": 25,
        "priority": 1,
        "dependencies": ["REQ-2"],
        "category": "Документация",
        "model_id": "PathPlanning",
        "is_model_task": True
    },
    {
        "id": "IMP-2.1.1",
        "name": "Алгоритм A* для ортогональных лабиринтов",
        "hours": 20,
        "priority": 1,
        "dependencies": ["DES-2", "IMP-1.1.1", "IMP-1.1.3"],
        "category": "Программное обеспечение",
        "model_id": "PathPlanning",
        "is_model_task": True
    },
    {
        "id": "IMP-2.1.2",
        "name": "Алгоритм A* для шестиугольных лабиринтов",
        "hours": 15,
        "priority": 1,
        "dependencies": ["DES-2", "IMP-1.1.2", "IMP-1.1.3"],
        "category": "Программное обеспечение",
        "model_id": "PathPlanning",
        "is_model_task": True
    },
    {
        "id": "IMP-2.2.1",
        "name": "Модель неизвестной карты для лидара",
        "hours": 35,
        "priority": 1,
        "dependencies": ["DES-2", "IMP-5.1.1"],
        "category": "Программное обеспечение",
        "model_id": "PathPlanning",
        "is_model_task": True
    },
    {
        "id": "IMP-2.2.2",
        "name": "Алгоритм картографирования (Flood Fill)",
        "hours": 30,
        "priority": 1,
        "dependencies": ["IMP-2.2.1"],
        "category": "Программное обеспечение",
        "model_id": "PathPlanning",
        "is_model_task": True
    },
    {
        "id": "IMP-2.2.3",
        "name": "Интеграция с моделью робота",
        "hours": 15,
        "priority": 1,
        "dependencies": ["IMP-2.1.1", "IMP-2.1.2", "IMP-2.2.2", "IMP-5.1.1"],
        "category": "Программное обеспечение",
        "model_id": "PathPlanning",
        "is_model_task": True
    },
    {
        "id": "TEST-2.1",
        "name": "Верификация алгоритмов A*",
        "hours": 25,
        "priority": 1,
        "dependencies": ["IMP-2.1.2", "IMP-2.2.3"],
        "category": "Верификация",
        "test_failure_rate": 0.3,
        "rework_stage": "IMP-2.1.1",
        "model_id": "PathPlanning",
        "is_verification": True
    },
    {
        "id": "TEST-2.2",
        "name": "Верификация алгоритмов картографирования",
        "hours": 30,
        "priority": 1,
        "dependencies": ["IMP-2.2.3", "IMP-6.1.1"],
        "category": "Верификация",
        "test_failure_rate": 0.4,
        "rework_stage": "IMP-2.2.1",
        "model_id": "PathPlanning",
        "is_verification": True
    },
    {
        "id": "GEN-2",
        "name": "Генерация кода для модели PathPlanning",
        "hours": 25,
        "priority": 1,
        "dependencies": ["TEST-2.1", "TEST-2.2"],
        "category": "Генерация кода",
        "model_id": "PathPlanning",
        "is_code_gen": True
    },


    {
        "id": "DES-3",
        "name": "Дизайн системы визуализации",
        "hours": 18,
        "priority": 1,
        "dependencies": ["REQ-2"],
        "category": "Документация",
        "model_id": "Simulation",
        "is_model_task": True
    },
    {
        "id": "IMP-3.1.1",
        "name": "Рендерер лабиринта",
        "hours": 30,
        "priority": 1,
        "dependencies": ["DES-3", "IMP-1.1.1", "IMP-1.1.2", "IMP-1.1.3", "IMP-1.2.3"],
        "category": "Программное обеспечение",
        "model_id": "Simulation",
        "is_model_task": True
    },
    {
        "id": "IMP-3.1.2",
        "name": "Визуализация пути робота",
        "hours": 20,
        "priority": 1,
        "dependencies": ["IMP-2.1.1", "IMP-2.1.2", "IMP-2.2.3", "IMP-3.1.1"],
        "category": "Программное обеспечение",
        "model_id": "Simulation",
        "is_model_task": True
    },
    {
        "id": "IMP-3.1.3",
        "name": "Анимация движения с регулируемой скоростью",
        "hours": 25,
        "priority": 1,
        "dependencies": ["IMP-3.1.2"],
        "category": "Программное обеспечение",
        "model_id": "Simulation",
        "is_model_task": True
    },
    {
        "id": "TEST-3.1",
        "name": "Верификация симуляции и визуализации",
        "hours": 35,
        "priority": 1,
        "dependencies": ["IMP-3.1.3", "IMP-6.1.1"],
        "category": "Верификация",
        "test_failure_rate": 0.3,
        "rework_stage": "IMP-3.1.1",
        "model_id": "Simulation",
        "is_verification": True
    },
    {
        "id": "GEN-3",
        "name": "Генерация кода для модели Simulation",
        "hours": 20,
        "priority": 1,
        "dependencies": ["TEST-3.1"],
        "category": "Генерация кода",
        "model_id": "Simulation",
        "is_code_gen": True
    },


    {
        "id": "DES-4",
        "name": "Проектирование GUI",
        "hours": 15,
        "priority": 1,
        "dependencies": ["REQ-2"],
        "category": "Документация",
        "model_id": "UserInterface",
        "is_model_task": True
    },
    {
        "id": "IMP-4.1.1",
        "name": "Каркас приложения",
        "hours": 20,
        "priority": 1,
        "dependencies": ["DES-4"],
        "category": "Программное обеспечение",
        "model_id": "UserInterface",
        "is_model_task": True
    },
    {
        "id": "IMP-4.1.2",
        "name": "Панель управления симуляцией",
        "hours": 15,
        "priority": 1,
        "dependencies": ["IMP-3.1.3", "IMP-2.1.1", "IMP-2.2.3"],
        "category": "Программное обеспечение",
        "model_id": "UserInterface",
        "is_model_task": True
    },
    {
        "id": "IMP-4.1.3",
        "name": "Панель параметров лабиринта",
        "hours": 20,
        "priority": 1,
        "dependencies": ["IMP-1.1.3", "IMP-1.1.4", "IMP-1.2.3", "IMP-2.1.1", "IMP-2.2.2"],
        "category": "Программное обеспечение",
        "model_id": "UserInterface",
        "is_model_task": True
    },
    {
        "id": "TEST-4.1",
        "name": "Верификация пользовательского интерфейса",
        "hours": 25,
        "priority": 1,
        "dependencies": ["IMP-4.1.3", "IMP-6.1.1"],
        "category": "Верификация",
        "test_failure_rate": 0.2,
        "rework_stage": "IMP-4.1.1",
        "model_id": "UserInterface",
        "is_verification": True
    },
    {
        "id": "GEN-4",
        "name": "Генерация кода для модели UserInterface",
        "hours": 15,
        "priority": 1,
        "dependencies": ["TEST-4.1"],
        "category": "Генерация кода",
        "model_id": "UserInterface",
        "is_code_gen": True
    },


    {
        "id": "DES-5",
        "name": "Аппаратная архитектура робота",
        "hours": 25,
        "priority": 1,
        "dependencies": ["REQ-2"],
        "category": "Документация",
        "model_id": "HardwareIntegration",
        "is_model_task": True
    },
    {
        "id": "IMP-5.1.1",
        "name": "Моделирование лидара",
        "hours": 30,
        "priority": 1,
        "dependencies": ["DES-5"],
        "category": "Электроника",
        "model_id": "HardwareIntegration",
        "is_model_task": True
    },
    {
        "id": "IMP-5.1.2",
        "name": "Моделирование омниплатформы",
        "hours": 35,
        "priority": 1,
        "dependencies": ["DES-5"],
        "category": "Механика",
        "model_id": "HardwareIntegration",
        "is_model_task": True
    },
    {
        "id": "IMP-5.2.1",
        "name": "Связь GUI-робот (WebSockets)",
        "hours": 25,
        "priority": 1,
        "dependencies": ["IMP-2.1.1", "IMP-2.2.2", "IMP-5.1.1", "IMP-5.1.2"],
        "category": "Электроника",
        "model_id": "HardwareIntegration",
        "is_model_task": True
    },
    {
        "id": "TEST-5.1",
        "name": "Верификация физической реализации",
        "hours": 40,
        "priority": 1,
        "dependencies": ["IMP-5.2.1", "IMP-6.1.2"],
        "category": "Верификация",
        "test_failure_rate": 0.4,
        "rework_stage": "IMP-5.1.1",
        "model_id": "HardwareIntegration",
        "is_verification": True
    },
    {
        "id": "GEN-5",
        "name": "Генерация кода для модели HardwareIntegration",
        "hours": 25,
        "priority": 1,
        "dependencies": ["TEST-5.1"],
        "category": "Генерация кода",
        "model_id": "HardwareIntegration",
        "is_code_gen": True
    },


    {
        "id": "IMP-6.1.1",
        "name": "Интеграция с виртуальным роботом",
        "hours": 15,
        "priority": 1,
        "dependencies": ["IMP-3.1.3", "IMP-5.1.1", "IMP-5.1.2"],
        "category": "Тестирование",
        "model_id": "SystemIntegration",
        "is_model_task": True
    },
    {
        "id": "IMP-6.1.2",
        "name": "API для физического робота",
        "hours": 35,
        "priority": 1,
        "dependencies": ["IMP-5.2.1"],
        "category": "Тестирование",
        "model_id": "SystemIntegration",
        "is_model_task": True
    },
    {
        "id": "TEST-INT",
        "name": "Интеграционное тестирование",
        "hours": 50,
        "priority": 1,
        "dependencies": ["GEN-1", "GEN-2", "GEN-3", "GEN-4", "GEN-5"],
        "category": "Тестирование",
        "model_id": "SystemIntegration",
        "is_verification": True
    },
    {
        "id": "TEST-SYS",
        "name": "Системное тестирование",
        "hours": 40,
        "priority": 1,
        "dependencies": ["TEST-INT"],
        "category": "Тестирование",
        "model_id": "SystemIntegration",
        "is_verification": True
    },


    {
        "id": "IMP-7.1.1",
        "name": "Оптимизация генератора лабиринтов",
        "hours": 25,
        "priority": 1,
        "dependencies": ["IMP-1.1.1", "IMP-1.1.2", "IMP-1.1.3"],
        "category": "Программное обеспечение",
        "model_id": "Performance",
        "is_model_task": True
    },
    {
        "id": "IMP-7.1.2",
        "name": "Оптимизация рендеринга (30 FPS)",
        "hours": 30,
        "priority": 1,
        "dependencies": ["IMP-3.1.3", "IMP-5.2.1"],
        "category": "Программное обеспечение",
        "model_id": "Performance",
        "is_model_task": True
    },
    {
        "id": "TEST-7.1",
        "name": "Верификация производительности",
        "hours": 35,
        "priority": 1,
        "dependencies": ["IMP-7.1.1", "IMP-7.1.2"],
        "category": "Верификация",
        "test_failure_rate": 0.3,
        "rework_stage": "IMP-7.1.1",
        "model_id": "Performance",
        "is_verification": True
    },


    {
        "id": "DEPLOY-1",
        "name": "Подготовка финальной документации",
        "hours": 25,
        "priority": 1,
        "dependencies": ["TEST-SYS", "TEST-7.1"],
        "category": "Документация"
    },
    {
        "id": "DEPLOY-2",
        "name": "Развертывание на целевой платформе",
        "hours": 20,
        "priority": 1,
        "dependencies": ["DEPLOY-1"],
        "category": "Внедрение"
    },
    {
        "id": "DEPLOY-3",
        "name": "Приемочные испытания",
        "hours": 15,
        "priority": 1,
        "dependencies": ["DEPLOY-2"],
        "category": "Тестирование"
    }
]


developers = [
    Developer(1, "Инженер", ["Документация", "Механика", "Электроника", "Верификация"]),
    Developer(2, "Разработчик 1", ["Программное обеспечение", "Генерация кода", "Тестирование"]),
    Developer(3, "Разработчик 2", ["Программное обеспечение", "Генерация кода", "Тестирование"])
]


task_objects = []
for task in tasks_data:
    task_obj = Task(
        task_id=task["id"],
        hours=task["hours"],
        priority=task["priority"],
        dependencies=task["dependencies"],
        category=task["category"],
        model_id=task.get("model_id"),
        is_model_task=task.get("is_model_task", False),
        is_verification=task.get("is_verification", False),
        is_code_gen=task.get("is_code_gen", False),
        test_failure_rate=task.get("test_failure_rate", 0.0),
        rework_stage=task.get("rework_stage")
    )
    task_objects.append(task_obj)


simulator = ProjectSimulator(
    tasks=task_objects,
    developers=developers,
    models=models,
    max_validation_tasks=2
)
total_time = simulator.simulate()


print("=" * 80)
print(simulator.get_report())
print("=" * 80)


simulator.plot_workload()