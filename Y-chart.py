import heapq
import random
import numpy as np
from collections import defaultdict
import matplotlib.pyplot as plt



class Task:
    def __init__(self, task_id, hours, priority, dependencies, category,
                 risk_factor=0.2, risk_impact=0.5, testing_task=False,
                 test_failure_rate=0.0, rework_stages=None):  
        self.id = task_id
        self.planned_hours = hours
        self.actual_hours = hours
        self.remaining_hours = hours
        self.priority = priority
        self.dependencies = dependencies
        self.category = category
        self.started = False
        self.completed = False
        self.start_time = None
        self.end_time = None
        self.risk_factor = risk_factor
        self.risk_impact = risk_impact
        self.testing_task = testing_task
        self.context_switch_penalty = 0
        self.test_failure_rate = test_failure_rate
        self.rework_stages = rework_stages or []  
        self.test_attempts = 0
        self.rework_count = 0
        self.assigned_developer = None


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


    def apply_context_switch(self):
        penalty = self.remaining_hours * 0.15
        self.context_switch_penalty += penalty
        self.remaining_hours += penalty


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
    def __init__(self, tasks, developers, max_testing_tasks=1):  
        self.tasks = tasks
        self.developers = developers
        self.current_time = 0
        self.completed = set()
        self.ready_queue = []
        self.events = []
        self.history = []
        self.dep_count = {}
        self.children = defaultdict(list)
        self.task_details = {task.id: task for task in tasks}
        self.task_developer = {}
        self.max_testing_tasks = max_testing_tasks
        self.current_testing_tasks = 0
        self.testing_start_time = None
        self.rework_queue = []


        
        for task in tasks:
            self.dep_count[task.id] = len(task.dependencies)
            for dep in task.dependencies:
                self.children[dep].append(task.id)


        
        for task in tasks:
            task.apply_stochastic_effect()


        
        for dev in self.developers:
            dev.current_idle_start = 0


    def simulate(self):
        
        for task in self.tasks:
            if self.dep_count[task.id] == 0:
                heapq.heappush(self.ready_queue,
                               (task.priority, task.actual_hours, task.id, task.category))


        
        while self.ready_queue or self.events or self.rework_queue:  
            
            self.process_rework()


            
            self.assign_tasks()


            
            if self.events:
                event_time, event_type, event_data = heapq.heappop(self.events)
                self.current_time = event_time


                if event_type == "finish_task":
                    self.handle_task_completion(event_data)


            
            if self.testing_start_time is None and any(t.completed for t in self.tasks if t.testing_task):
                self.testing_start_time = self.current_time


        
        for dev in self.developers:
            if dev.current_idle_start is not None:
                dev.idle_history.append((dev.current_idle_start, self.current_time))
                dev.current_idle_start = None


        return self.current_time


    def process_rework(self):
        while self.rework_queue:
            task_id = self.rework_queue.pop(0)
            task = self.task_details[task_id]
            task.completed = False
            task.started = False
            task.start_time = None
            task.end_time = None
            task.rework_count += 1
            task.assigned_developer = None
            task.remaining_hours = task.planned_hours * (1 + 0.2 * task.rework_count)


            heapq.heappush(self.ready_queue,
                           (task.priority, task.remaining_hours, task.id, task.category))


            self.history.append((self.current_time, "rework", task.id, task.category, None))


    def assign_tasks(self):
        free_devs = [dev for dev in self.developers if dev.free]
        if not free_devs or (not self.ready_queue and not self.rework_queue):
            return


        temp_tasks = []


        while self.ready_queue and free_devs:
            priority, hours, task_id, category = heapq.heappop(self.ready_queue)
            task = self.task_details[task_id]


            if task.testing_task and self.current_testing_tasks >= self.max_testing_tasks:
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


                if task.testing_task:
                    self.current_testing_tasks += 1


                free_devs.remove(developer)
            else:
                temp_tasks.append((priority, hours, task_id, category))


        for task in temp_tasks:
            heapq.heappush(self.ready_queue, task)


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


        
        if task.testing_task and task.test_failure_rate > 0:
            test_passed = task.run_test()
            if not test_passed:
                self.handle_test_failure(task)
                return


        task.completed = True
        self.completed.add(task_id)


        developer.finish_task(self.current_time)
        task.assigned_developer = None


        if task.testing_task:
            self.current_testing_tasks -= 1


        
        for child_id in self.children[task_id]:
            self.dep_count[child_id] -= 1
            if self.dep_count[child_id] == 0:
                child = self.task_details[child_id]
                heapq.heappush(self.ready_queue,
                               (child.priority, child.actual_hours, child.id, child.category))



    def handle_test_failure(self, task):
        self.history.append((self.current_time, "test_fail", task.id, task.category, None))


        if task.assigned_developer:
            developer_id = task.assigned_developer
            developer = next((dev for dev in self.developers if dev.id == developer_id), None)
            if developer:
                developer.finish_task(self.current_time)
            task.assigned_developer = None


        if task.testing_task:
            self.current_testing_tasks -= 1


        
        for rework_stage in task.rework_stages:
            self.rework_queue.append(rework_stage)
            self.history.append((self.current_time, "return_to_stage", rework_stage, "Rework", None))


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
                'tasks_completed': completed,
            })


        report = f"Общее время разработки: {self.current_time:.2f} часов\n"
        if self.testing_start_time is not None:
            report += f"Тестирование начато в: {self.testing_start_time:.2f} часов\n"
        report += f"Всего возвратов на доработку: {len(rework_tasks)} задач\n\n"


        report += "Статистика по категориям:\n"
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



tasks = [
    
    
    
    {
        "id": "SYS-1",
        "name": "Анализ системных требований",
        "hours": 20,
        "priority": 1,
        "dependencies": [],
        "category": "Архитектура"
    },
    {
        "id": "SYS-2",
        "name": "Проектирование системной архитектуры",
        "hours": 30,
        "priority": 1,
        "dependencies": ["SYS-1"],
        "category": "Архитектура"
    },
    {
        "id": "SYS-3",
        "name": "Определение интерфейсов между компонентами",
        "hours": 25,
        "priority": 1,
        "dependencies": ["SYS-2"],
        "category": "Архитектура"
    },


    
    
    


    
    {
        "id": "DEV-GEN-1",
        "name": "Разработка алгоритма генерации ортогональных лабиринтов",
        "hours": 35,
        "priority": 1,
        "dependencies": ["SYS-3"],
        "category": "Разработка"
    },
    {
        "id": "DEV-GEN-2",
        "name": "Поддержка шестиугольных лабиринтов",
        "hours": 25,
        "priority": 1,
        "dependencies": ["DEV-GEN-1"],
        "category": "Разработка"
    },
    {
        "id": "DEV-GEN-3",
        "name": "Интеграция параметра 'Размер'",
        "hours": 10,
        "priority": 1,
        "dependencies": ["DEV-GEN-1", "DEV-GEN-2"],
        "category": "Разработка"
    },
    {
        "id": "DEV-GEN-4",
        "name": "Реализация параметра 'Сложность'",
        "hours": 15,
        "priority": 1,
        "dependencies": ["DEV-GEN-1", "DEV-GEN-2"],
        "category": "Разработка"
    },
    {
        "id": "DEV-GEN-5",
        "name": "Разработка парсера JSON",
        "hours": 15,
        "priority": 2,
        "dependencies": ["SYS-3"],
        "category": "Разработка"
    },
    {
        "id": "DEV-GEN-6",
        "name": "Разработка парсера CSV",
        "hours": 12,
        "priority": 2,
        "dependencies": ["SYS-3"],
        "category": "Разработка"
    },
    {
        "id": "DEV-GEN-7",
        "name": "Валидация структуры и данных файла",
        "hours": 15,
        "priority": 2,
        "dependencies": ["DEV-GEN-5", "DEV-GEN-6"],
        "category": "Разработка"
    },
    {
        "id": "DEV-GEN-8",
        "name": "Интеграция загрузки в систему",
        "hours": 10,
        "priority": 2,
        "dependencies": ["DEV-GEN-3", "DEV-GEN-4", "DEV-GEN-7"],
        "category": "Разработка"
    },


    
    {
        "id": "DEV-ALG-1",
        "name": "Базовая реализация A* для ортогональной сетки",
        "hours": 20,
        "priority": 1,
        "dependencies": ["SYS-3", "DEV-GEN-1", "DEV-GEN-3"],
        "category": "Разработка"
    },
    {
        "id": "DEV-ALG-2",
        "name": "Адаптация A* под шестиугольную сетку",
        "hours": 15,
        "priority": 1,
        "dependencies": ["SYS-3", "DEV-GEN-2", "DEV-GEN-3"],
        "category": "Разработка"
    },
    {
        "id": "DEV-ALG-3",
        "name": "Разработка модели 'неизвестной карты'",
        "hours": 35,
        "priority": 1,
        "dependencies": ["SYS-3", "DEV-PHY-1", "DEV-PHY-2"],
        "category": "Разработка"
    },
    {
        "id": "DEV-ALG-4",
        "name": "Реализация алгоритма картографирования",
        "hours": 30,
        "priority": 1,
        "dependencies": ["DEV-ALG-3"],
        "category": "Разработка"
    },
    {
        "id": "DEV-ALG-5",
        "name": "Интеграция с моделью робота",
        "hours": 15,
        "priority": 1,
        "dependencies": ["DEV-ALG-1", "DEV-ALG-2", "DEV-ALG-4", "DEV-PHY-1"],
        "category": "Разработка"
    },
    {
        "id": "DEV-ALG-6",
        "name": "Реализация альтернатив A*",
        "hours": 20,
        "priority": 2,
        "dependencies": ["DEV-ALG-1", "DEV-ALG-2"],
        "category": "Разработка"
    },
    {
        "id": "DEV-ALG-7",
        "name": "Реализация альтернатив картографирования",
        "hours": 25,
        "priority": 2,
        "dependencies": ["DEV-ALG-4"],
        "category": "Разработка"
    },


    
    {
        "id": "DEV-SIM-1",
        "name": "Рендерер лабиринта",
        "hours": 30,
        "priority": 1,
        "dependencies": ["SYS-3", "DEV-GEN-1", "DEV-GEN-2", "DEV-GEN-3", "DEV-GEN-8"],
        "category": "Разработка"
    },
    {
        "id": "DEV-SIM-2",
        "name": "Визуализация пути робота",
        "hours": 20,
        "priority": 1,
        "dependencies": ["DEV-ALG-1", "DEV-ALG-2", "DEV-ALG-5", "DEV-SIM-1"],
        "category": "Разработка"
    },
    {
        "id": "DEV-SIM-3",
        "name": "Анимация движения + регулятор скорости",
        "hours": 25,
        "priority": 1,
        "dependencies": ["DEV-SIM-2"],
        "category": "Разработка"
    },
    {
        "id": "DEV-SIM-4",
        "name": "Интеграция управления по шагам",
        "hours": 15,
        "priority": 2,
        "dependencies": ["DEV-SIM-3", "DEV-ALG-1", "DEV-ALG-4"],
        "category": "Разработка"
    },
    {
        "id": "DEV-SIM-5",
        "name": "Визуализация состояния на каждом шаге",
        "hours": 20,
        "priority": 2,
        "dependencies": ["DEV-SIM-4", "DEV-ALG-4", "DEV-ALG-5"],
        "category": "Разработка"
    },


    
    {
        "id": "DEV-UI-1",
        "name": "Каркас приложения",
        "hours": 20,
        "priority": 1,
        "dependencies": ["SYS-3"],
        "category": "Разработка"
    },
    {
        "id": "DEV-UI-2",
        "name": "Панель управления симуляцией",
        "hours": 15,
        "priority": 1,
        "dependencies": ["DEV-SIM-3", "DEV-ALG-1", "DEV-ALG-5"],
        "category": "Разработка"
    },
    {
        "id": "DEV-UI-3",
        "name": "Панель параметров",
        "hours": 20,
        "priority": 1,
        "dependencies": ["DEV-GEN-3", "DEV-GEN-4", "DEV-GEN-8", "DEV-ALG-1", "DEV-ALG-4"],
        "category": "Разработка"
    },
    {
        "id": "DEV-UI-4",
        "name": "Панель информации",
        "hours": 20,
        "priority": 1,
        "dependencies": ["DEV-ALG-5", "DEV-PHY-1", "DEV-PHY-2"],
        "category": "Разработка"
    },
    {
        "id": "DEV-UI-5",
        "name": "Окно карты робота",
        "hours": 25,
        "priority": 1,
        "dependencies": ["DEV-ALG-4", "DEV-ALG-5", "DEV-SIM-1"],
        "category": "Разработка"
    },
    {
        "id": "DEV-UI-6",
        "name": "Реализация светлой/темной темы",
        "hours": 12,
        "priority": 3,
        "dependencies": ["DEV-UI-1", "DEV-UI-2", "DEV-UI-3", "DEV-UI-4", "DEV-UI-5"],
        "category": "Разработка"
    },


    
    {
        "id": "DEV-PHY-1",
        "name": "Моделирование лидара",
        "hours": 30,
        "priority": 1,
        "dependencies": ["SYS-3"],
        "category": "Электроника"
    },
    {
        "id": "DEV-PHY-2",
        "name": "Моделирование омниплатформы",
        "hours": 35,
        "priority": 1,
        "dependencies": ["SYS-3"],
        "category": "Механика"
    },
    {
        "id": "DEV-PHY-3",
        "name": "Проектирование связи GUI-Робот",
        "hours": 25,
        "priority": 1,
        "dependencies": ["DEV-ALG-1", "DEV-ALG-4", "DEV-PHY-1", "DEV-PHY-2"],
        "category": "Разработка"
    },
    {
        "id": "DEV-PHY-4",
        "name": "Оптимизация алгоритмов под целевую платформу",
        "hours": 30,
        "priority": 1,
        "dependencies": ["DEV-PHY-3", "DEV-ALG-1", "DEV-ALG-4"],
        "category": "Разработка"
    },


    
    {
        "id": "DEV-TEST-1",
        "name": "Интеграция с виртуальным роботом",
        "hours": 15,
        "priority": 1,
        "dependencies": ["DEV-SIM-3", "DEV-PHY-1", "DEV-PHY-2"],
        "category": "Разработка"
    },
    {
        "id": "DEV-TEST-2",
        "name": "Разработка API для физического робота",
        "hours": 35,
        "priority": 1,
        "dependencies": ["DEV-PHY-3", "DEV-PHY-4"],
        "category": "Разработка"
    },
    {
        "id": "DEV-TEST-3",
        "name": "Сбор данных",
        "hours": 20,
        "priority": 1,
        "dependencies": ["DEV-ALG-1", "DEV-ALG-5", "DEV-TEST-1", "DEV-TEST-2"],
        "category": "Разработка"
    },
    {
        "id": "DEV-TEST-4",
        "name": "Расчет метрик",
        "hours": 15,
        "priority": 1,
        "dependencies": ["DEV-TEST-3"],
        "category": "Разработка"
    },
    {
        "id": "DEV-TEST-5",
        "name": "Визуализация результатов",
        "hours": 20,
        "priority": 1,
        "dependencies": ["DEV-TEST-4", "DEV-UI-5"],
        "category": "Разработка"
    },
    {
        "id": "DEV-TEST-6",
        "name": "Разработка критериев сравнения",
        "hours": 15,
        "priority": 2,
        "dependencies": ["DEV-TEST-4"],
        "category": "Разработка"
    },
    {
        "id": "DEV-TEST-7",
        "name": "Алгоритм ранжирования",
        "hours": 15,
        "priority": 2,
        "dependencies": ["DEV-TEST-6"],
        "category": "Разработка"
    },


    
    {
        "id": "DEV-NFR-1",
        "name": "Оптимизация генератора",
        "hours": 25,
        "priority": 1,
        "dependencies": ["DEV-GEN-1", "DEV-GEN-2", "DEV-GEN-3"],
        "category": "Разработка"
    },
    {
        "id": "DEV-NFR-2",
        "name": "Обеспечение 30 FPS",
        "hours": 30,
        "priority": 2,
        "dependencies": ["DEV-SIM-3", "DEV-PHY-4"],
        "category": "Разработка"
    },
    {
        "id": "DEV-NFR-3",
        "name": "Обработка ошибок ввода/загрузки",
        "hours": 15,
        "priority": 1,
        "dependencies": ["DEV-GEN-7", "DEV-UI-3"],
        "category": "Разработка"
    },
    {
        "id": "DEV-NFR-4",
        "name": "Поддержка Ubuntu 22.04+",
        "hours": 10,
        "priority": 2,
        "dependencies": ["SYS-3"],
        "category": "Разработка"
    },
    {
        "id": "DEV-NFR-5",
        "name": "Учет физических условий",
        "hours": 5,
        "priority": 1,
        "dependencies": ["DEV-PHY-1", "DEV-PHY-2", "DEV-TEST-2"],
        "category": "Механика"
    },


    
    
    
    {
        "id": "TEST-GEN",
        "name": "Тестирование генератора лабиринтов",
        "hours": 30,
        "priority": 1,
        "dependencies": ["DEV-GEN-3", "DEV-GEN-4"],
        "category": "Тестирование",
        "test_failure_rate": 0.3,
        "rework_stages": ["DEV-GEN-1"]
    },
    {
        "id": "TEST-ALG",
        "name": "Тестирование алгоритмов движения",
        "hours": 35,
        "priority": 1,
        "dependencies": ["DEV-ALG-1", "DEV-ALG-2", "DEV-ALG-4", "DEV-ALG-5"],
        "category": "Тестирование",
        "test_failure_rate": 0.3,
        "rework_stages": ["DEV-ALG-1"]
    },
    {
        "id": "TEST-SIM",
        "name": "Тестирование симуляции и визуализации",
        "hours": 35,
        "priority": 1,
        "dependencies": ["DEV-SIM-1", "DEV-SIM-2", "DEV-SIM-3"],
        "category": "Тестирование",
        "test_failure_rate": 0.3,
        "rework_stages": ["DEV-SIM-1"]
    },
    {
        "id": "TEST-UI",
        "name": "Тестирование пользовательского интерфейса",
        "hours": 25,
        "priority": 1,
        "dependencies": ["DEV-UI-1", "DEV-UI-2", "DEV-UI-3", "DEV-UI-4", "DEV-UI-5"],
        "category": "Тестирование",
        "test_failure_rate": 0.2,
        "rework_stages": ["DEV-UI-1"]
    },
    {
        "id": "TEST-PHY",
        "name": "Тестирование физической реализации",
        "hours": 40,
        "priority": 1,
        "dependencies": ["DEV-PHY-1", "DEV-PHY-2", "DEV-PHY-3", "DEV-PHY-4"],
        "category": "Тестирование",
        "test_failure_rate": 0.4,
        "rework_stages": ["DEV-PHY-1"]
    },
    {
        "id": "TEST-ENV",
        "name": "Тестирование тестовой среды",
        "hours": 30,
        "priority": 1,
        "dependencies": ["DEV-TEST-1", "DEV-TEST-2", "DEV-TEST-3", "DEV-TEST-4", "DEV-TEST-5"],
        "category": "Тестирование",
        "test_failure_rate": 0.3,
        "rework_stages": ["DEV-TEST-1"]
    },
    {
        "id": "TEST-NFR",
        "name": "Тестирование нефункциональных требований",
        "hours": 25,
        "priority": 1,
        "dependencies": ["DEV-NFR-1", "DEV-NFR-2", "DEV-NFR-3", "DEV-NFR-4", "DEV-NFR-5"],
        "category": "Тестирование",
        "test_failure_rate": 0.3,
        "rework_stages": ["DEV-NFR-1"]
    },


    
    
    
    {
        "id": "INT-GEN-ALG",
        "name": "Интеграция генератора и алгоритмов",
        "hours": 25,
        "priority": 1,
        "dependencies": ["TEST-GEN", "TEST-ALG"],
        "category": "Интеграция"
    },
    {
        "id": "TEST-GEN-ALG",
        "name": "Тестирование взаимодействия генератора и алгоритмов",
        "hours": 30,
        "priority": 1,
        "dependencies": ["INT-GEN-ALG"],
        "category": "Тестирование",
        "test_failure_rate": 0.3,
        "rework_stages": ["DEV-GEN-1", "DEV-ALG-1"]
    },


    {
        "id": "INT-ALG-PHY",
        "name": "Интеграция алгоритмов и физической модели",
        "hours": 30,
        "priority": 1,
        "dependencies": ["TEST-ALG", "TEST-PHY"],
        "category": "Интеграция"
    },
    {
        "id": "TEST-ALG-PHY",
        "name": "Тестирование взаимодействия алгоритмов и физической модели",
        "hours": 35,
        "priority": 1,
        "dependencies": ["INT-ALG-PHY"],
        "category": "Тестирование",
        "test_failure_rate": 0.4,
        "rework_stages": ["DEV-ALG-4", "DEV-PHY-1"]
    },


    {
        "id": "INT-SIM-UI",
        "name": "Интеграция симуляции и пользовательского интерфейса",
        "hours": 35,
        "priority": 1,
        "dependencies": ["TEST-SIM", "TEST-UI"],
        "category": "Интеграция"
    },
    {
        "id": "TEST-SIM-UI",
        "name": "Тестирование взаимодействия симуляции и интерфейса",
        "hours": 40,
        "priority": 1,
        "dependencies": ["INT-SIM-UI"],
        "category": "Тестирование",
        "test_failure_rate": 0.3,
        "rework_stages": ["DEV-SIM-1", "DEV-UI-1"]
    },


    {
        "id": "INT-ALL",
        "name": "Полная интеграция системы",
        "hours": 45,
        "priority": 1,
        "dependencies": ["TEST-GEN-ALG", "TEST-ALG-PHY", "TEST-SIM-UI", "TEST-ENV", "TEST-NFR"],
        "category": "Интеграция"
    },
    {
        "id": "TEST-SYS",
        "name": "Системное тестирование",
        "hours": 50,
        "priority": 1,
        "dependencies": ["INT-ALL"],
        "category": "Тестирование",
        "test_failure_rate": 0.4,
        "rework_stages": ["INT-ALL"]
    },


    
    
    
    {
        "id": "TEST-ACCEPTANCE",
        "name": "Приемочные испытания",
        "hours": 50,
        "priority": 1,
        "dependencies": ["TEST-SYS"],
        "category": "Тестирование",
        "test_failure_rate": 0.2,
        "rework_stages": ["INT-ALL"]
    },
    {
        "id": "DEPLOY",
        "name": "Развертывание системы",
        "hours": 20,
        "priority": 1,
        "dependencies": ["TEST-ACCEPTANCE"],
        "category": "Внедрение"
    }
]



developers = [
    Developer(1, "Инженер", ["Электроника", "Механика"]),
    Developer(2, "Разработчик 1", ["Архитектура", "Разработка", "Тестирование", "Документация", "Интеграция", "Внедрение"]),
    Developer(3, "Разработчик 2", ["Архитектура", "Разработка", "Тестирование", "Документация", "Интеграция", "Внедрение"]),
]


task_objects = []
for task in tasks:
    task_obj = Task(
        task_id=task["id"],
        hours=task["hours"],
        priority=task["priority"],
        dependencies=task["dependencies"],
        category=task["category"],
        testing_task=(task["category"] == "Тестирование"),
        test_failure_rate=task.get("test_failure_rate", 0.0),
        rework_stages=task.get("rework_stages", [])
    )
    task_objects.append(task_obj)



simulator = ProjectSimulator(
    tasks=task_objects,
    developers=developers,
    max_testing_tasks=2
)
total_time = simulator.simulate()



print("=" * 80)
print(simulator.get_report())
print("=" * 80)
if simulator.testing_start_time is not None:
    print(f"Тестирование началось через: {simulator.testing_start_time:.2f} часов")
print("=" * 80)



simulator.plot_workload()